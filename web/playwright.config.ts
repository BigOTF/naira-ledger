import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 60000,
  use: {
    baseURL: "http://localhost:3100",
    channel: process.env.BROWSER_CHANNEL || "msedge",
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: "uv run python -m tests.browser_server",
      cwd: "../api",
      url: "http://127.0.0.1:8100/health",
      timeout: 120000,
    },
    {
      command: "npm run start -- --hostname localhost --port 3100",
      url: "http://localhost:3100",
      timeout: 120000,
    },
  ],
});
