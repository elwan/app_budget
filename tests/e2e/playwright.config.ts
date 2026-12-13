import { defineConfig } from '@playwright/test';

export default defineConfig({
  use: {
    baseURL: 'http://frontend:5173',
  },
  projects: [
    { name: 'chromium', use: { browserName: 'chromium' } }
  ]
});
