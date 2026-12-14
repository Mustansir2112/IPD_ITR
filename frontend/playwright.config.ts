import { defineConfig } from "@playwright/test";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const directory = mkdtempSync(join(tmpdir(), "itr-demo-"));
const python = process.platform === "win32" ? ".venv\\Scripts\\python.exe" : ".venv/bin/python";

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:5179",
    channel: process.env.ITR_BROWSER_CHANNEL,
    screenshot: "on",
  },
  projects: [
    { name: "desktop", use: { viewport: { width: 1366, height: 900 } } },
    { name: "mobile", use: { viewport: { width: 390, height: 844 } } },
  ],
  webServer: [
    {
      command: python + " -m uvicorn main:app --port 8019", cwd: "..",
      url: "http://127.0.0.1:8019/health", timeout: 45000,
      env: { APP_MODE: "demo", ENV: "development", UPLOAD_DIR: join(directory, "uploads"),
             OUTPUT_DIR: join(directory, "outputs"), GROQ_API_KEY: "", GOOGLE_API_KEY: "" },
    },
    {
      command: "npm run dev -- --mode e2e --host 127.0.0.1 --port 5179 --strictPort",
      url: "http://127.0.0.1:5179", env: { ITR_API_TARGET: "http://127.0.0.1:8019" },
    },
  ],
});
