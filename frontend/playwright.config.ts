import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "tests",
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:5174",
    channel: process.env.CHROME_CHANNEL,
  },
  webServer: {
    command: "node node_modules/vite/bin/vite.js --port 5174",
    url: "http://127.0.0.1:5174",
    env: { API_ORIGIN: "http://127.0.0.1:18872" },
    reuseExistingServer: false,
  },
});
