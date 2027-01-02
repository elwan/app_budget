import { test, expect } from '@playwright/test';

test('overview shows global budget usage', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('text=Budget App', { timeout: 10000 });
  await expect(page.getByRole('heading', { name: 'Utilisation du budget' })).toBeVisible();
  await expect(page.getByRole('progressbar')).toBeVisible();
});
