import { test, expect } from '@playwright/test';

test('dashboard loads', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('h1', {timeout:10000});
  await expect(page.locator('h1')).toContainText('Budget App');
  await expect(page.locator('text=Dashboard')).toBeVisible();
});
