import { test, expect } from '@playwright/test';

test('multi-currency transaction form has currency selector and hints', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('text=Budget App', { timeout: 10000 });
  await page.getByRole('button', { name: 'Transactions' }).click();
  await page.getByRole('button', { name: 'Nouvelle transaction' }).click();
  await expect(page.locator('input[placeholder*="Montant de la dépense"]')).toBeVisible();
  const currencySelect = page.getByTitle('Devise de la transaction, le montant sera converti en XOF pour le reporting');
  await expect(currencySelect).toBeVisible();
  await expect(currencySelect).toContainText('USD');
  await expect(currencySelect).toContainText('EUR');
});

test('project creation shows subproject parent selector', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('text=Budget App', { timeout: 10000 });
  // Le bouton « Nouveau projet » n'existe que dans l'onglet Projets.
  await page.getByRole('button', { name: 'Projets' }).click();
  await page.getByRole('button', { name: 'Nouveau projet' }).click();
  await expect(page.locator('input[placeholder*="Nom du projet"]')).toBeVisible();
  const parentSelect = page.locator('select').last();
  await expect(parentSelect).toBeVisible();
  await expect(parentSelect.locator('option').first()).toHaveText(/Projet parent/);
});
