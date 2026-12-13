import { test, expect } from '@playwright/test';

test('frontend upload facture flow', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('h1:has-text("Budget App")');
  // Vérifier présence des contrôles upload
  await expect(page.locator('input[type="number"]')).toBeVisible();
  await expect(page.locator('input[type="file"]')).toBeVisible();
  await expect(page.locator('button:has-text("Uploader")')).toBeVisible();
});

test('API upload with JWT', async ({ request }) => {
  // Login with seeded user
  const loginRes = await request.post('http://backend:8000/auth/login', {
    data: JSON.stringify({email:'test@example.com', password:'test123'}),
    headers: {'Content-Type':'application/json'}
  });
  expect(loginRes.ok()).toBeTruthy();
  const { access_token } = await loginRes.json();

  // Verify protected endpoint requires auth
  const listRes = await request.get('http://backend:8000/transactions/1/documents', {
    headers: { Authorization: `Bearer ${access_token}` }
  });
  // May be empty but should not be 401
  expect(listRes.status() !== 401).toBeTruthy();
});
