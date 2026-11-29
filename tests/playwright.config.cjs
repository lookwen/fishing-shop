const { existsSync } = require('node:fs');
const path = require('node:path');
const { defineConfig, chromium } = require('@playwright/test');

// Prefer Playwright's browser; reuse an installed Windows browser when it is missing.
let browserChannel = process.env.PLAYWRIGHT_CHANNEL;
if (!browserChannel && process.platform === 'win32' && !existsSync(chromium.executablePath())) {
  const locations = [process.env.PROGRAMFILES, process.env['PROGRAMFILES(X86)'], process.env.LOCALAPPDATA]
    .filter(Boolean);
  const browsers = [
    ['chrome', 'Google/Chrome/Application/chrome.exe'],
    ['msedge', 'Microsoft/Edge/Application/msedge.exe'],
  ];
  browserChannel = browsers.find(([, executable]) =>
    locations.some(location => existsSync(path.join(location, executable)))
  )?.[0];
}

const shopURL = new URL(process.env.SHOP_URL || 'https://localhost:8443/');
if (!shopURL.pathname.endsWith('/')) shopURL.pathname += '/';

module.exports = defineConfig({
  testDir: '.',
  workers: 1,
  timeout: 180_000,
  globalTimeout: 270_000,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: shopURL.href,
    channel: browserChannel,
    headless: true,
    ignoreHTTPSErrors: true,
    actionTimeout: 10_000,
    screenshot: 'only-on-failure',
    viewport: { width: 1440, height: 900 },
  },
});
