import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './tests', testMatch: '**/browser.spec.mjs',
  workers: 1,
  use: { baseURL: 'http://127.0.0.1:4173', channel: 'chrome', headless: true },
  webServer: {
    command: 'npm run build && python3 -m http.server 4173 --bind 127.0.0.1 --directory .build/browser-site',
    url: 'http://127.0.0.1:4173', reuseExistingServer: false,
    env: { SUPABASE_URL: 'https://printie-test.supabase.co', SUPABASE_PUBLISHABLE_KEY: 'sb_publishable_TEST_ONLY', PRINTIE_BUILD_DIR: '.build/browser-site' },
  },
});
