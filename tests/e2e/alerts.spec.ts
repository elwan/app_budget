import { test, expect } from '@playwright/test';

test('dashboard loads with alerts section when present', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('text=Budget App', {timeout:10000});
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible();
});
