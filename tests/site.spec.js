const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');

function collectKeys(obj, prefix = '') {
  return Object.keys(obj).flatMap((k) => {
    const val = obj[k];
    const key = prefix ? `${prefix}.${k}` : k;
    return val && typeof val === 'object' && !Array.isArray(val)
      ? collectKeys(val, key)
      : [key];
  }).sort();
}

test('data/lang.json tiene las mismas claves en es, en y pt', () => {
  const langPath = path.join(__dirname, '..', 'data', 'lang.json');
  const data = JSON.parse(fs.readFileSync(langPath, 'utf-8'));
  const esKeys = collectKeys(data.es || {});
  const enKeys = collectKeys(data.en || {});
  const ptKeys = collectKeys(data.pt || {});
  expect(enKeys).toEqual(esKeys);
  expect(ptKeys).toEqual(esKeys);
});

test('carga principal sin console.error ni 404', async ({ page }) => {
  const consoleErrors = [];
  const failedRequests = [];

  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });
  page.on('response', (res) => {
    if (res.status() >= 400 && res.url().includes('127.0.0.1:4173')) {
      failedRequests.push(`${res.status()} ${res.url()}`);
    }
  });

  const res = await page.goto('/');
  expect(res.status()).toBe(200);
  await expect(page.locator('nav')).toBeVisible();
  expect(failedRequests).toEqual([]);
  expect(consoleErrors).toEqual([]);
});

test('navegación principal carga todas las vistas', async ({ page }) => {
  await page.goto('/');
  const navLinks = page.locator('nav a[href$=".html"]');
  const count = await navLinks.count();
  const hrefs = [];
  for (let i = 0; i < count; i++) {
    const href = await navLinks.nth(i).getAttribute('href');
    if (href && !href.startsWith('http') && !hrefs.includes(href)) {
      hrefs.push(href);
    }
  }
  expect(hrefs.length).toBeGreaterThan(0);

  for (const href of hrefs) {
    const res = await page.goto(`/${href}`);
    expect(res.status(), `Status fallido en ${href}`).toBe(200);
  }
});

test('selector de idioma cambia es/en/pt y persiste al recargar', async ({ page }) => {
  await page.goto('/');
  for (const lang of ['en', 'pt', 'es']) {
    const btn = page.locator(`[data-set-lang="${lang}"]`).first();
    await btn.click();
    await expect(btn).toHaveClass(/active/);
    const htmlLang = await page.evaluate(() => document.documentElement.lang);
    expect(htmlLang).toBe(lang);
    const saved = await page.evaluate(() => localStorage.getItem('lang'));
    expect(saved).toBe(lang);
  }

  await page.locator('[data-set-lang="pt"]').first().click();
  await page.reload();
  expect(await page.evaluate(() => document.documentElement.lang)).toBe('pt');
});

test('filtros de resultados incluyen ligas de results.json y events.json', async ({ page }) => {
  const results = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'results.json'), 'utf-8'));
  const events = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'events.json'), 'utf-8'));
  const expectedLeagues = [...new Set([
    ...results.map((r) => r.league),
    ...events.map((e) => e.league),
  ].filter(Boolean))].sort();

  await page.goto('/results.html');
  const select = page.locator('#results-league');
  await expect(select).toBeVisible();
  await page.waitForFunction(
    (expected) => {
      const el = document.getElementById('results-league');
      if (!el) return false;
      const vals = [...el.options].map((o) => o.value).filter(Boolean);
      return vals.length >= expected.length;
    },
    expectedLeagues
  );

  const optionValues = await select.locator('option').evaluateAll((opts) =>
    opts.map((o) => o.value).filter(Boolean).sort()
  );
  expect(optionValues).toEqual(expectedLeagues);

  await page.locator('#results-reset').click();
  await expect(select).toHaveValue('');
});

test('noticias paginan de a 6 y muestran botón Ver más', async ({ page }) => {
  await page.goto('/news.html');
  const items = page.locator('#news-list .news-item');
  await expect(items.first()).toBeVisible();
  const initialCount = await items.count();
  expect(initialCount).toBeLessThanOrEqual(6);

  const loadMore = page.locator('#news-load-more');
  if (await loadMore.isVisible()) {
    await loadMore.click();
    const afterCount = await items.count();
    expect(afterCount).toBeGreaterThan(initialCount);
  }
});
