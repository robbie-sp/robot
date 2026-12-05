import { defineConfig } from "@playwright/test";
import { label } from "./e2e/label";

// The visual record: screenshots and a trace per run, kept under visual-record/<label>/ (see README).
export default defineConfig({
  testDir: "e2e",
  testMatch: "*.spec.ts",
  outputDir: `visual-record/${label()}/trace`,
  workers: 1,
  reporter: "list",
  use: { baseURL: "http://localhost:4173", viewport: { width: 1280, height: 800 }, trace: "on" },
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
  webServer: {
    command: "npm run dev -- --port 4173 --strictPort",
    url: "http://localhost:4173",
    reuseExistingServer: true,
  },
});
