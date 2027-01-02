import { test, expect } from '@playwright/test';

test('dashboard loads', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('text=Budget App', { timeout: 10000 });
  await expect(page.locator('text=Budget App')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Vue d’ensemble' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Vue d’ensemble' })).toBeVisible();
});
