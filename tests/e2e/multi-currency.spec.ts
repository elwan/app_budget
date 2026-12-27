import { test, expect } from '@playwright/test';

test('multi-currency transaction form has currency selector and hints', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('text=Budget App', {timeout:10000});
  await page.getByRole('button', { name: 'Transactions' }).click();
  await page.getByRole('button', { name: 'Nouvelle transaction' }).click();
  await expect(page.locator('input[placeholder*="Montant de la dépense"]')).toBeVisible();
  const currencySelect = page.locator('select').nth(1);
  await expect(currencySelect).toBeVisible();
});

test('project creation shows subproject parent selector', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('text=Budget App', {timeout:10000});
  await page.getByRole('button', { name: 'Nouveau projet' }).click();
  await expect(page.locator('input[placeholder="Nom du projet"]')).toBeVisible();
  const parentSelect = page.locator('select').last();
  await expect(parentSelect).toBeVisible();
  await expect(parentSelect.locator('option').first()).toHaveText(/Projet parent/);
});
