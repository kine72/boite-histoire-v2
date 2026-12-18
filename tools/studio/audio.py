"""Outils audio communs : décodage, écriture, export MP3 au format Lunii (ffmpeg)."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import numpy as np

SR = 44100
SEUIL_SILENCE = "-50dB"


def _ffmpeg(*args: str, entree: bytes | None = None) -> bytes:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", *args],
                       input=entree, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg a échoué : {r.stderr.decode(errors='replace')[-800:]}")
    return r.stdout


def decoder(chemin: str | Path) -> np.ndarray:
    """N'importe quel fichier audio -> float32 mono 44,1 kHz."""
    brut = _ffmpeg("-i", str(chemin), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-")
    return np.frombuffer(brut, dtype=np.float32).copy()


def ecrire_wav(chemin: str | Path, pcm: np.ndarray) -> None:
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    _ffmpeg("-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "pcm_s16le", "-y", str(chemin),
            entree=np.ascontiguousarray(pcm, dtype=np.float32).tobytes())


def nettoyer_voix(source: str | Path, dest: str | Path) -> float:
    """Coupe les blancs au début et à la fin, convertit en WAV mono 44,1 kHz. Renvoie la durée."""
    filtre = (f"silenceremove=start_periods=1:start_threshold={SEUIL_SILENCE},areverse,"
              f"silenceremove=start_periods=1:start_threshold={SEUIL_SILENCE},areverse,"
              "afade=t=in:d=0.01,areverse,afade=t=in:d=0.02,areverse")
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    _ffmpeg("-i", str(source), "-af", filtre, "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", "-y", str(dest))
    return duree(dest)


def duree(chemin: str | Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(chemin)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def exporter_mp3_lunii(pcm: np.ndarray, dest: str | Path, lufs: float = -16.0, tp: float = -1.5) -> dict:
    """MP3 mono 44,1 kHz 128 kbit/s, sans tags, loudnorm en deux passes. Renvoie la mesure finale."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp.wav")
    ecrire_wav(tmp, pcm)
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(tmp), "-af",
                            f"loudnorm=I={lufs}:TP={tp}:LRA=11:print_format=json", "-f", "null", "-"],
                           capture_output=True, text=True)
        mesure = json.loads(re.findall(r"\{[^{}]*\}", r.stderr)[-1])
        filtre = (f"loudnorm=I={lufs}:TP={tp}:LRA=11:measured_I={mesure['input_i']}:"
                  f"measured_TP={mesure['input_tp']}:measured_LRA={mesure['input_lra']}:"
                  f"measured_thresh={mesure['input_thresh']}:offset={mesure['target_offset']}:linear=true")
        _ffmpeg("-i", str(tmp), "-af", filtre, "-ac", "1", "-ar", str(SR), "-c:a", "libmp3lame", "-b:a", "128k",
                "-map_metadata", "-1", "-id3v2_version", "0", "-write_id3v1", "0",
                "-y", str(dest))
    finally:
        tmp.unlink(missing_ok=True)
    return mesure
