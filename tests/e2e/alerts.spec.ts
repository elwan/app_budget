import { test, expect } from '@playwright/test';

test('overview loads with budget usage section', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('text=Budget App', { timeout: 10000 });
  await expect(page.getByRole('heading', { name: 'Vue d’ensemble' })).toBeVisible();
  // La section d'utilisation du budget est toujours rendue ; les alertes
  // ne s'affichent que si la synthèse en contient (alerts.length > 0).
  await expect(page.getByRole('heading', { name: 'Utilisation du budget' })).toBeVisible();
});
