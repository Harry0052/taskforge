import { expect, test } from '@playwright/test';

test('loads cleanly, self-contained, with a build stamp and provenance', async ({ page, baseURL }) => {
  const errors: string[] = [];
  const foreign: string[] = [];
  const origin = new URL(baseURL ?? '').origin;
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text());
  });
  page.on('pageerror', (error) => errors.push(String(error)));
  page.on('requestfailed', (request) => errors.push(`request failed: ${request.url()}`));
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (url.protocol.startsWith('http') && url.origin !== origin) foreign.push(request.url());
  });

  await page.goto('./');
  await expect(page.locator('h1')).toBeVisible();
  await expect(page.locator('footer')).toContainText(/commit [0-9a-f]{7}/);
  await expect(page.locator('footer')).toContainText('License');

  const version = await (await page.request.get('./version.json')).json();
  expect(version.commit).toMatch(/^[0-9a-f]{40}$/);

  await expect(page.locator('body')).not.toContainText('TODO');
  expect(errors, 'console errors and failed requests').toEqual([]);
  expect(foreign, 'requests to other origins').toEqual([]);
});

test('core feature works on the real data', async ({ page }) => {
  await page.goto('./');
  const results = await (await page.request.get('./data/results.json')).json();
  const mini = results.models.find((m: { id: string }) => m.id === 'gpt-4o-mini');
  const python = (review: string): number =>
    mini.cost.pythonCrossovers.find((c: { review: string }) => c.review === review).firstStrictSaving;

  // The recorded profile: exact crossover computed by the Python engine, shown by the TypeScript calculator.
  expect(python('0.50000000')).toBe(3548);
  await expect(page.getByTestId('breakeven')).toHaveText('3,548');
  await expect(page.getByTestId('gate')).toContainText('passed');
  await expect(page.getByTestId('f1-specialist')).toContainText('0.907');
  await expect(page.getByTestId('f1-general')).toContainText('0.704');
  await expect(page.getByTestId('items').locator('tbody tr')).toHaveCount(71);
  const recall = page.getByTestId('recall').locator('tbody tr');
  await expect(recall).toHaveCount(4);
  await expect(recall.filter({ hasText: 'get physical card' })).toContainText('19');
  await expect(recall.filter({ hasText: 'get physical card' })).toContainText('0.0%');

  // Changing the review price moves the crossover to the value the Python engine computed; quality stays put.
  for (const [price, label] of [['0.25', '0.25000000'], ['1', '1.00000000'], ['2', '2.00000000']] as const) {
    await page.locator('#review').fill(price);
    await expect(page.getByTestId('breakeven')).toHaveText(python(label).toLocaleString('en-US'));
    await expect(page.getByTestId('f1-specialist')).toContainText('0.907');
  }

  // Another recorded model has its own crossover.
  await page.locator('#model').selectOption('gpt-4o');
  await page.getByRole('button', { name: 'Reset to recorded profile' }).click();
  const big = results.models.find((m: { id: string }) => m.id === 'gpt-4o');
  const first = big.cost.pythonCrossovers.find((c: { review: string }) => c.review === '0.50000000').firstStrictSaving;
  await expect(page.getByTestId('breakeven')).toHaveText(first.toLocaleString('en-US'));
  await expect(page.getByTestId('f1-general')).toContainText('0.720');

  // A free specialist build: cheaper from the first request.
  await page.locator('#build').fill('0');
  await expect(page.getByTestId('breakeven')).toHaveText('1');

  // Drill down filter.
  await page.locator('#filter').selectOption('spec-wrong');
  const shown = await page.getByTestId('items').locator('tbody tr').count();
  expect(shown).toBeGreaterThan(0);
  expect(shown).toBeLessThan(71);
});

test('usable at phone width', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('./');
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow, 'horizontal overflow in px').toBeLessThanOrEqual(1);
});

test('still renders when the browser blocks storage', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, 'localStorage', {
      get() {
        throw new DOMException('Access is denied for this document.', 'SecurityError');
      },
    });
  });
  await page.goto('./');
  await expect(page.locator('h1')).toBeVisible();
  await page.getByRole('button', { name: /theme/i }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', /^(light|dark)$/);
});
