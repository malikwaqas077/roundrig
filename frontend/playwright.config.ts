import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: 'e2e',
  timeout: 60_000,
  use: {
    ...(process.env.PW_CHROME ? { launchOptions: { executablePath: process.env.PW_CHROME } } : {}),
    baseURL: process.env.ROUNDRIG_URL ?? 'http://127.0.0.1:8518/roundrig/',
    viewport: { width: 1440, height: 900 },
  },
  reporter: 'list',
})
