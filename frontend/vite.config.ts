import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // scripts/dev.sh sets API_URL when port 8000 is taken.
  server: { proxy: { "/api": process.env.API_URL ?? "http://localhost:8000" } },
});
