import {defineConfig} from "@playwright/test";

export default defineConfig({
  testDir:"./live",
  workers:1,
  timeout:210000,
  expect:{timeout:45000},
  use:{
    baseURL:"https://naira-ledger-i3cj.onrender.com",
    channel:process.env.BROWSER_CHANNEL || "msedge",
    navigationTimeout:120000,
    actionTimeout:30000,
    screenshot:"only-on-failure"
  },
});
