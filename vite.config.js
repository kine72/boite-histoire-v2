import { defineConfig } from "vite";
export default defineConfig({
  base: "/boite-histoire-v2/",
  define: { __BUILD_DATE__: JSON.stringify(new Date().toLocaleDateString("fr-FR", { timeZone: "Europe/Paris" })) },
});
