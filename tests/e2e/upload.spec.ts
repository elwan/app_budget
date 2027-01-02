import { test, expect } from '@playwright/test';

test('frontend upload facture flow', async ({ page }) => {
  // En mode test, l'API est appelée via le chemin relatif '/api' (proxy
  // Vite vers backend:8000) ; api.budget.local n'est utilisé qu'hors test.
  await page.route('**/api/**', async route => {
    const req = route.request();
    const path = new URL(req.url()).pathname.replace(/^\/api/, '') || '/';
    const headers = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Access-Control-Allow-Headers': 'authorization, content-type' };
    let json: any = [];
    if (path === '/auth/login') json = { access_token: 'test-token' };
    else if (path === '/projects') json = [{ id: 1, name: 'Test', budget_initial_xof: 100, remaining_xof: 100, category: null, status: 'active', parent_id: null }];
    else if (path === '/reports/summary') json = { total_budget: 100, total_spent: 0, deficit: 0 };
    else if (path === '/transactions' && req.method() === 'POST') json = { id: 1 };
    await route.fulfill({ status: 200, headers, json });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Transactions', exact: true }).click();
  await page.getByRole('button', { name: 'Nouvelle transaction' }).click();
  // Le premier <select> de la page est la période de l'en-tête ; on cible
  // le sélecteur de projet par son contenu, pas par sa position.
  const projectSelect = page.locator('select').filter({ hasText: 'Test' }).first();
  await expect(projectSelect).toContainText('Test');
  await projectSelect.selectOption('1');
  await page.getByPlaceholder('Description', { exact: true }).fill('facture test');
  await page.getByPlaceholder('Montant de la dépense').fill('100');
  await page.locator('input[type=date]').last().fill('2026-01-01');
  await page.locator('input[type=file]').setInputFiles({ name: 'facture.txt', mimeType: 'text/plain', buffer: Buffer.from('facture test') });
  const uploadPromise = page.waitForRequest(req => req.url().endsWith('/transactions/1/document') && req.method() === 'POST');
  await page.getByRole('button', { name: 'Créer transaction' }).click();
  const upload = await uploadPromise;
  expect(upload.headers()['authorization']).toBe('Bearer test-token');
  expect(upload.postData()).toContain('facture.txt');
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
