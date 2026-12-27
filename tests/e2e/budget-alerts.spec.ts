import { test, expect } from '@playwright/test';

test('dashboard shows global budget progress', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('text=Budget App', {timeout:10000});
  await expect(page.getByText('Progression globale budget')).toBeVisible();
});
