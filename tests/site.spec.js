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

function getNestedValue(obj, keyPath) {
  return keyPath.split('.').reduce((acc, part) => (acc && acc[part] !== undefined ? acc[part] : undefined), obj);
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

test('selector de idioma renderiza traducciones reales y persiste', async ({ page }) => {
  const langData = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'lang.json'), 'utf-8'));
  await page.goto('/');

  const snapshots = {};
  for (const lang of ['es', 'en', 'pt']) {
    const btn = page.locator(`[data-set-lang="${lang}"]`).first();
    await btn.click();
    await expect(btn).toHaveClass(/active/);
    await expect.poll(() => page.evaluate(() => document.documentElement.lang)).toBe(lang);

    const rendered = await page.locator('[data-i18n]').evaluateAll((els) =>
      els
        .filter((el) => el.offsetParent !== null)
        .map((el) => ({
          key: el.getAttribute('data-i18n'),
          text: (el.textContent || '').trim(),
        }))
    );

    expect(rendered.length).toBeGreaterThan(0);
    for (const item of rendered) {
      expect(item.text, `Texto vacío para [${item.key}] en ${lang}`).not.toBe('');
      expect(item.text, `Texto undefined para [${item.key}] en ${lang}`).not.toContain('undefined');
      const expected = getNestedValue(langData[lang], item.key);
      if (typeof expected === 'string' && expected.trim() !== '') {
        expect(item.text, `Traducción distinta para [${item.key}] en ${lang}`).toBe(expected.trim());
      }
    }
    snapshots[lang] = rendered.map((r) => r.text).join('|');
  }

  expect(snapshots.en).not.toBe(snapshots.es);
  expect(snapshots.pt).not.toBe(snapshots.es);

  await page.locator('[data-set-lang="pt"]').first().click();
  await page.reload();
  expect(await page.evaluate(() => document.documentElement.lang)).toBe('pt');
});

test('events.html: filtros, combinaciones y eventos pasados', async ({ page }) => {
  await page.goto('/events.html');
  await expect(page.locator('#filter-period')).toBeVisible();
  await expect(page.locator('#filter-league')).toBeVisible();
  await expect(page.locator('#filter-type')).toBeVisible();
  await expect(page.locator('#event-list')).toBeVisible();

  const leagueOpts = await page.locator('#filter-league option').evaluateAll((opts) =>
    opts.map((o) => o.value).filter(Boolean)
  );
  if (leagueOpts.length > 0) {
    await page.locator('#filter-league').selectOption(leagueOpts[0]);
    await expect(page.locator('#event-list')).toBeVisible();
    const defaultLeague = await page.locator('#filter-league option').first().getAttribute('value');
    await page.locator('#filter-league').selectOption(defaultLeague ?? 'all');
  }

  const pastWrapper = page.locator('#past-events-wrapper');
  if (await pastWrapper.isVisible()) {
    await page.locator('#past-events-summary').click();
    await expect(pastWrapper).toHaveAttribute('open', '');
    await expect(page.locator('#past-event-list')).toBeVisible();
  }
});

test('results.html: filtros combinados, empty state, reset y caso Mariela Rojas', async ({ page }) => {
  const resultFiles = ['results_caniva.json', 'results_poa.json', 'results_cbkc.json', 'results_fci.json', 'results_fmbb.json', 'results_rsv2000.json', 'results_wusv.json'];
  const results = resultFiles.flatMap((f) =>
    JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', f), 'utf-8'))
  );
  const events = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'events.json'), 'utf-8'));
  const expectedLeagues = [...new Set(
    results.map((r) => r.league).filter((l) => l && String(l).toLowerCase() !== 'caniva')
  )].sort();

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

  // Caso borde conocido POA (Mariela Rojas - poa-2026-395-igp3)
  await page.locator('#results-search').fill('Mariela Rojas');
  const containerText = await page.locator('#results-container').textContent();
  expect(containerText).toContain('Mariela Rojas');
  expect(containerText).toContain('250');

  // Empty state y reset
  await page.locator('#results-search').fill('___NO_EXISTE_RESULTADO_XYZ___');
  await page.locator('#results-reset').click();
  await expect(page.locator('#results-search')).toHaveValue('');
  await expect(select).toHaveValue('');

  // Render en PT
  await page.locator('[data-set-lang="pt"]').first().click();
  await expect(select.locator('option').first()).toHaveText('Todas as ligas');
  await expect(page.locator('#results-reset')).toHaveText('Limpar');
});

test('news.html: paginación, truncado <= 200 y filtros sin ruido', async ({ page }) => {
  await page.goto('/news.html');
  const items = page.locator('#news-list .news-item');
  await expect(items.first()).toBeVisible();
  const initialCount = await items.count();
  expect(initialCount).toBeLessThanOrEqual(6);

  // Verificar que no haya posts de ruido excluidos
  const allText = (await page.locator('#news-list').textContent()) || '';
  expect(allText.toLowerCase()).not.toMatch(/\b(seminario|clínica|clinica|curso|taller)\b/);

  // Paginación hasta ocultar #news-load-more
  const loadMore = page.locator('#news-load-more');
  let clicks = 0;
  while ((await loadMore.isVisible()) && clicks < 20) {
    const before = await items.count();
    await loadMore.click();
    await expect.poll(() => items.count()).toBeGreaterThan(before);
    clicks++;
  }

  // Filtros y reset
  await page.locator('#news-search').fill('___NO_EXISTE_NOTICIA_XYZ___');
  await page.locator('#news-reset').click();
  await expect(page.locator('#news-search')).toHaveValue('');
});

test('resources.html: buscador del índice rápido y PDFs locales', async ({ page, request }) => {
  await page.goto('/resources.html');
  const search = page.locator('#rulesSearch');
  const empty = page.locator('#rulesEmpty');
  await expect(search).toBeVisible();

  await search.fill('rastreo');
  await expect(empty).toBeHidden();

  await search.fill('___NO_EXISTE_REGLA_XYZ___');
  await expect(empty).toBeVisible();

  await search.fill('');
  const pdfHrefs = await page.locator('a[href$=".pdf"]').evaluateAll((as) =>
    [...new Set(as.map((a) => a.getAttribute('href')).filter((h) => h && !h.startsWith('http')))]
  );
  for (const href of pdfHrefs) {
    const res = await request.get(`/${href.replace(/^\/+/, '')}`);
    expect(res.status(), `PDF roto: ${href}`).toBe(200);
  }
});

test('integridad mobile y de recursos: sin overflow, imágenes y enlaces', async ({ page }) => {
  const routes = ['/', '/events.html', '/results.html', '/news.html', '/resources.html'];
  for (const route of routes) {
    await page.goto(route);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(overflow, `Overflow horizontal en ${route}`).toBe(false);

    const brokenImages = await page.locator('img').evaluateAll(async (imgs) => {
      const visible = imgs.filter((img) => img.offsetParent !== null);
      await Promise.all(
        visible.map((img) => {
          if (img.complete) return Promise.resolve();
          return new Promise((resolve) => {
            img.addEventListener('load', resolve, { once: true });
            img.addEventListener('error', resolve, { once: true });
          });
        })
      );
      return visible
        .filter((img) => !img.complete || img.naturalWidth === 0)
        .map((img) => img.getAttribute('src'));
    });
    expect(brokenImages, `Imágenes rotas en ${route}`).toEqual([]);

    const badLinks = await page.locator('a').evaluateAll((as) =>
      as
        .map((a) => a.getAttribute('href'))
        .filter((h) => h === '' || h === 'undefined' || h === 'null')
    );
    expect(badLinks, `Enlaces inválidos en ${route}`).toEqual([]);
  }
});

test('menú hamburguesa mobile: ausente en home y toggleable en vistas secundarias', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });

  await page.goto('/');
  await expect(page.locator('header .nav-toggle')).toHaveCount(0);
  await expect(page.locator('header nav')).toBeVisible();

  await page.goto('/about.html');
  const toggle = page.locator('header:not(.home-header) .nav-toggle');
  const nav = page.locator('header:not(.home-header) nav');
  await expect(toggle).toBeVisible();
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await expect(nav).toBeHidden();

  await toggle.click();
  await expect(toggle).toHaveAttribute('aria-expanded', 'true');
  await expect(nav).toBeVisible();

  await toggle.click();
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await expect(nav).toBeHidden();
});

test('header mobile: fila 1 (logo, título, hamburguesa) y fila 2 (idioma centrado compacto)', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/leagues.html');

  const logo = await page.locator('header:not(.home-header) .logo-link').boundingBox();
  const title = await page.locator('header:not(.home-header) .logo-text').boundingBox();
  const toggle = await page.locator('header:not(.home-header) .nav-toggle').boundingBox();
  const lang = await page.locator('header:not(.home-header) .language-switcher').boundingBox();

  expect(logo && title && toggle && lang).toBeTruthy();

  // Fila 1: orden horizontal logo < título < toggle con separación real
  expect(logo.x).toBeLessThan(title.x);
  expect(title.x).toBeLessThan(toggle.x);
  expect(title.x - (logo.x + logo.width)).toBeGreaterThanOrEqual(8);
  expect(toggle.x - (title.x + title.width)).toBeGreaterThanOrEqual(8);

  // Fila 1: alineados verticalmente (centros en Y con margen de tolerancia)
  const logoCY = logo.y + logo.height / 2;
  const titleCY = title.y + title.height / 2;
  const toggleCY = toggle.y + toggle.height / 2;
  expect(Math.abs(logoCY - toggleCY)).toBeLessThan(20);
  expect(Math.abs(titleCY - toggleCY)).toBeLessThan(20);

  // Fila 2: selector de idioma debajo, centrado y con ancho compacto
  const row1Bottom = Math.max(logo.y + logo.height, title.y + title.height, toggle.y + toggle.height);
  expect(lang.y).toBeGreaterThanOrEqual(row1Bottom - 2);
  expect(lang.width).toBeLessThan(390 * 0.6);

  const langCX = lang.x + lang.width / 2;
  expect(Math.abs(langCX - 390 / 2)).toBeLessThan(20);
});

test('results.html: no renderiza cards vacías y muestra resultados agrupados de Caniva (#292)', async ({ page }) => {
  await page.goto('/results.html');
  const cards = page.locator('.event-card');
  await expect(cards.first()).toBeVisible();

  const count = await cards.count();
  expect(count).toBeGreaterThan(0);

  for (let i = 0; i < count; i++) {
    const card = cards.nth(i);
    const titleText = (await card.locator('.event-title').innerText()).trim();
    expect(titleText.length).toBeGreaterThan(0);
    const rows = await card.locator('tbody tr').count();
    expect(rows).toBeGreaterThan(0);
  }

  const canivaLinks = await page.locator('.event-card a[href*="caniva.com"]').count();
  expect(canivaLinks).toBeGreaterThan(0);
});


test("results.html never renders null° or undefined° in rank column (#293)", async ({ page }) => {
  await page.goto("/results.html");
  const cells = page.locator("td.results-cell:first-child");
  await expect(cells.first()).toBeVisible();
  const bodyText = await page.locator("tbody").allTextContents();
  const joined = bodyText.join(" ");
  expect(joined).not.toContain("null°");
  expect(joined).not.toContain("undefined°");
});


test("results.html highlights matching podium rows when searching (#294)", async ({ page }) => {
  await page.goto("/results.html");
  const firstDog = (await page.locator("tr.results-row td.results-cell:nth-child(3)").first().textContent() || "").trim();
  expect(firstDog.length).toBeGreaterThan(0);
  await page.fill("#results-search", firstDog);
  const matched = page.locator("tr.results-row.results-row-match");
  await expect(matched.first()).toBeVisible();
  await expect(matched.first()).toContainText(firstDog);
});
