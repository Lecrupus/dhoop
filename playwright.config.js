// Runs against the deployed URL: DHOOP_URL=https://... npx playwright test
const { defineConfig, devices } = require("@playwright/test");
module.exports = defineConfig({
  testDir: "tests/e2e",
  timeout: 90_000,
  retries: 1,
  reporter: [["list"]],
  use: { baseURL: process.env.DHOOP_URL || "https://pe4hmrwgg7.execute-api.ap-southeast-2.amazonaws.com", trace: "retain-on-failure" },
  projects: [
    { name: "phone-360", use: { ...devices["Pixel 5"], viewport: { width: 360, height: 780 } } },
    { name: "laptop-1280", use: { viewport: { width: 1280, height: 800 } } },
  ],
});
