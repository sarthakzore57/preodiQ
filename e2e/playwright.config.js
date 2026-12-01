import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './',
  timeout: 120000,
  expect: { timeout: 15000 },
  fullyParallel: false,
  retries: 0,
  use: {
    baseURL: 'http://127.0.0.1:5173',
    headless: true,
    acceptDownloads: true,
    trace: 'on-first-retry',
  },
});
