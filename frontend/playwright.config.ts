import { defineConfig, devices } from '@playwright/test'

// Primary-journey browser test. It starts two servers:
//  - backend/scripts/e2e/e2e_app.py: real API + local PostgreSQL, MOCKED auth/models (guarded)
//  - the Vite dev server pointed at that API and at a fake Supabase host intercepted by the test
// Requires DATABASE_URL for a migrated LOCAL database. Set E2E_PYTHON to the backend's Python.
const python = process.env.E2E_PYTHON ?? 'python'
const apiPort = 8100
const webPort = 5174

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.e2e.ts',
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  reporter: [['list']],
  use: {
    baseURL: `http://127.0.0.1:${webPort}`,
    trace: 'retain-on-failure',
    video: process.env.E2E_VIDEO ? 'on' : 'off',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], launchOptions: { executablePath: process.env.E2E_CHROMIUM || undefined } } }],
  webServer: [
    {
      command: `${python} -m uvicorn e2e_app:app --app-dir scripts/e2e --host 127.0.0.1 --port ${apiPort}`,
      cwd: '../backend',
      url: `http://127.0.0.1:${apiPort}/api/v1/health/ready`,
      env: { ROUNDZERO_E2E_MODE: '1', PYTHONPATH: '.', CORS_ORIGINS: `http://127.0.0.1:${webPort}` },
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: `npx vite --host 127.0.0.1 --port ${webPort} --strictPort`,
      url: `http://127.0.0.1:${webPort}`,
      env: {
        VITE_API_BASE_URL: `http://127.0.0.1:${apiPort}`,
        VITE_SUPABASE_URL: 'http://supabase.e2e.test',
        VITE_SUPABASE_ANON_KEY: 'e2e-public-anon-key',
      },
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
})
