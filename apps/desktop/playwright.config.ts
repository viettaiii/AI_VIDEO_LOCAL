import { mkdtempSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig } from "@playwright/test";

// One temp dir per run; env is inherited by workers so every process agrees on it.
if (!process.env.LACS_E2E_DIR) process.env.LACS_E2E_DIR = mkdtempSync(join(tmpdir(), "lacs-e2e-"));
const E2E_DIR = process.env.LACS_E2E_DIR;
const BACKEND_PORT = 8799;
const WEB_PORT = 1431;
const API = `http://127.0.0.1:${BACKEND_PORT}`;
const WEB = `http://127.0.0.1:${WEB_PORT}`;
process.env.LACS_E2E_API = API;

export default defineConfig({
  testDir: "./e2e",
  globalSetup: "./e2e/global-setup.ts",
  timeout: 180_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: WEB, channel: "chrome", trace: "retain-on-failure", screenshot: "only-on-failure" },
  webServer: [
    {
      command: "uv run python -m app.main",
      cwd: "../backend",
      url: `${API}/api/health`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        PATH: `${homedir()}/Library/Python/3.9/bin:${homedir()}/.local/bin:${process.env.PATH ?? ""}`,
        LACS_WORKSPACE_ROOT: join(E2E_DIR, "workspace"),
        LACS_PORT: String(BACKEND_PORT),
        LACS_CORS_ORIGINS: JSON.stringify([WEB, `http://localhost:${WEB_PORT}`]),
      },
    },
    {
      command: `npx vite --port ${WEB_PORT} --strictPort --bypass-lock`,
      url: WEB,
      reuseExistingServer: false,
      timeout: 60_000,
      env: { VITE_API_URL: API },
    },
  ],
});
