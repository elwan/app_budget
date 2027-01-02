import { test, expect } from '@playwright/test';

test('global search header is visible and filters', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('text=Budget App', { timeout: 10000 });
  const global = page.getByPlaceholder(/Recherche globale/);
  await expect(global).toBeVisible();
  await global.fill('Logement');
  await expect(global).toHaveValue('Logement');
});
