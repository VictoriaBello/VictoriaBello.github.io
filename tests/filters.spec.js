const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');

const BASE_URL = process.env.BASE_URL || 'http://localhost:8000';
const DATA_DIR = path.join(__dirname, '..', 'data');

function readJson(file) {
  const full = path.join(DATA_DIR, file);
  return fs.existsSync(full) ? JSON.parse(fs.readFileSync(full, 'utf-8')) : [];
}

function parseSortDate(d) {
  if (!d) return 0;
  const head = String(d).split(' / ')[0].trim();
  const iso = /^(\d{4})-(\d{2})-(\d{2})/.exec(head);
  if (iso) return Date.UTC(+iso[1], +iso[2] - 1, +iso[3]);
  const dmy = /^(\d{1,2})\/(\d{1,2})\/(\d{4})/.exec(head);
  if (dmy) return Date.UTC(+dmy[3], +dmy[2] - 1, +dmy[1]);
  const ts = Date.parse(head);
  return Number.isNaN(ts) ? 0 : ts;
}

const RESULT_FILES = [
  'results_caniva.json',
  'results_poa.json',
  'results_cbkc.json',
  'results_fci.json',
  'results_fmbb.json',
  'results_rsv2000.json',
  'results_wusv.json',
];

test.describe('Events filters (data-driven)', () => {
  test('validates counts, empty states, content, league attr, and past-events visibility', async ({ page }) => {
    const errors = [];
    page.on('pageerror', (err) => errors.push(`pageerror: ${err.message}`));
    page.on('console', (msg) => {
      if (msg.type() === 'error' && !msg.text().includes('goatcounter')) errors.push(`console.error: ${msg.text()}`); console.log(`CONSOLE_ERROR: ${msg.text()}`);
    });

    const events = readJson('events.json');
    const leagues = [...new Set(events.map((e) => e.league).filter((l) => l && l.toLowerCase() !== 'caniva'))].sort();

    await page.goto(`/events.html`, { waitUntil: 'networkidle' });
    await page.waitForSelector('#filter-league option:nth-child(2)', { state: 'attached' });

    const periodFilter = page.locator('#filter-period');
    const leagueFilter = page.locator('#filter-league');
    const typeFilter = page.locator('#filter-type');
    const list = page.locator('#event-list');
    const cards = page.locator('#event-list .event-card');
    const pastWrapper = page.locator('#past-events-wrapper');

    const PAGE_SIZE = 18;
    const pagination = page.locator('#events-pagination');
    const pageInfo = page.locator('#events-page-info');
    const checkState = async (expectedCount, label, extraAssert) => {
      const expectedOnPage = Math.min(expectedCount, PAGE_SIZE);
      await expect(cards, `Count mismatch for ${label}`).toHaveCount(expectedOnPage);
      if (expectedCount > PAGE_SIZE) {
        await expect(pagination).toBeVisible();
        await expect(pageInfo).toContainText(`(${expectedCount} `);
      } else {
        await expect(pagination).toBeHidden();
      }
      if (expectedCount === 0) {
        const text = (await list.innerText()).trim();
        expect(text, `Missing empty-state message for ${label}`).toMatch(/no encontramos eventos|no events match|não encontramos eventos/i);
        await expect(list.locator('a[href="suggestions.html"]')).toBeVisible();
      } else if (extraAssert) {
        await extraAssert();
      }
    };

    await periodFilter.selectOption('all');
    const withDate = events.filter((ev) => ev.startDate || ev.date);
    await checkState(withDate.length, 'period=all');
    await expect(pastWrapper).toBeHidden();

    // Next 30 days filter
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    const end30 = new Date(today);
    end30.setDate(end30.getDate() + 30);
    end30.setHours(23, 59, 59, 999);
    const expectedNext30 = withDate.filter((ev) => {
      const end = new Date((ev.endDate || ev.date || ev.startDate) + 'T23:59:59');
      const start = new Date((ev.startDate || ev.date) + 'T00:00:00');
      return end >= today && start <= end30;
    });
    await periodFilter.selectOption('next30');
    await checkState(expectedNext30.length, 'period=next30');

    for (const year of ['2026', '2027']) {
      const expected = events.filter((ev) =>
        String(ev.startDate || ev.date || '').startsWith(year) ||
        String(ev.endDate || ev.date || ev.startDate || '').startsWith(year)
      );
      await periodFilter.selectOption(year);
      await checkState(expected.length, `period=${year}`, async () => {
        const texts = await cards.allInnerTexts();
        for (const t of texts) {
          expect(t, `Card missing year ${year}: ${t}`).toContain(year);
        }
      });
      await expect(pastWrapper).toBeHidden();
    }

    await periodFilter.selectOption('all');
    for (const league of leagues) {
      const expected = withDate.filter((ev) => ev.league === league);
      await leagueFilter.selectOption(league);
      await checkState(expected.length, `league=${league}`, async () => {
        const mismatched = await page.locator(`#event-list .event-card:not([data-league="${league}"])`).count();
        expect(mismatched, `Found cards without data-league="${league}"`).toBe(0);
      });
    }
    await leagueFilter.selectOption('all');

    for (const type of ['international', 'national']) {
      const expected = withDate.filter((ev) => ev.type === type);
      expect(expected.length, `Expected non-empty events for type=${type}`).toBeGreaterThan(0);
      await typeFilter.selectOption(type);
      await checkState(expected.length, `type=${type}`, async () => {
        const mismatched = await page.locator(`#event-list .event-card:not(.${type})`).count();
        expect(mismatched, `Found cards without class .${type}`).toBe(0);
      });
    }

    for (const league of leagues) {
      for (const type of ['international', 'national']) {
        const expected = withDate.filter((ev) => ev.league === league && ev.type === type);
        await leagueFilter.selectOption(league);
        await typeFilter.selectOption(type);
        await checkState(expected.length, `league=${league} & type=${type}`, async () => {
          const badLeague = await page.locator(`#event-list .event-card:not([data-league="${league}"])`).count();
          const badType = await page.locator(`#event-list .event-card:not(.${type})`).count();
          expect(badLeague).toBe(0);
          expect(badType).toBe(0);
        });
      }
    }

    expect(errors).toEqual([]);
  });
});

test.describe('Results filters (data-driven)', () => {
  test('validates counts, empty states, content, sort order, search, reset, and lang switch', async ({ page }) => {
    const errors = [];
    page.on('pageerror', (err) => errors.push(`pageerror: ${err.message}`));
    page.on('console', (msg) => {
      if (msg.type() === 'error' && !msg.text().includes('goatcounter')) errors.push(`console.error: ${msg.text()}`); console.log(`CONSOLE_ERROR: ${msg.text()}`);
    });

    const results = RESULT_FILES.flatMap(readJson);
    const leagues = [...new Set(results.map((r) => r.league).filter((l) => l && l.toLowerCase() !== 'caniva'))].sort();
    const categories = [...new Set(results.map((r) => r.category).filter(Boolean))].sort();

    await page.goto(`/results.html`, { waitUntil: 'networkidle' });
    await page.waitForSelector('#results-container .event-card');

    const container = page.locator('#results-container');
    const cards = page.locator('#results-container .event-card');
    const leagueSelect = page.locator('#results-league');
    const categorySelect = page.locator('#results-category');
    const sortSelect = page.locator('#results-sort');
    const searchInput = page.locator('#results-search');
    const resetBtn = page.locator('#results-reset');

    const checkNoUndefinedLabels = async () => {
      for (const sel of [leagueSelect, categorySelect, sortSelect]) {
        const texts = await sel.locator('option').allInnerTexts();
        for (const t of texts) {
          expect(t).not.toContain('undefined');
        }
      }
    };
    await checkNoUndefinedLabels();

    const PAGE_SIZE = 20;
    const countEl = page.locator("#results-count");
    const checkState = async (expectedCount, label, extraAssert) => {
      const expectedVisible = Math.min(expectedCount, PAGE_SIZE);
      const actualCount = await cards.count();
      expect(actualCount, `Visible card count mismatch for ${label}`).toBe(expectedVisible);
      if (expectedCount > 0) {
        const countText = (await countEl.innerText()).trim();
        expect(countText, `Counter missing total ${expectedCount} for ${label}`).toContain(String(expectedCount));
      }
      if (expectedCount === 0) {
        const text = (await container.innerText()).trim();
        expect(text, `Missing empty-state message for ${label}`).toMatch(/no hay resultados|no results|nenhum resultado/i);
      } else if (extraAssert) {
        await extraAssert();
      }
    };

    const matchesScope = (r, scope) => {
      if (scope === 'all') return true;
      if (scope === 'international') return r.scope === 'international' || r.scope === 'latam';
      return r.scope === scope;
    };

    for (const scope of ['all', 'national', 'latam', 'international']) {
      const expected = results.filter((r) => matchesScope(r, scope));
      expect(expected.length, `Expected non-empty results for scope=${scope}`).toBeGreaterThan(0);
      await page.locator(`#results-filters .filter-btn[data-scope="${scope}"]`).click();
      await checkState(expected.length, `scope=${scope}`, async () => {
        if (scope === 'national' || scope === 'international') {
          const mismatched = await page.locator(`#results-container .event-card:not(.${scope})`).count();
          expect(mismatched).toBe(0);
        }
      });
    }
    await page.locator('#results-filters .filter-btn[data-scope="all"]').click();

    for (const league of leagues) {
      const expected = results.filter((r) => r.league === league);
      expect(expected.length, `Expected non-empty results for league=${league}`).toBeGreaterThan(0);
      await leagueSelect.selectOption(league);
      await checkState(expected.length, `league=${league}`, async () => {
        const icons = await page.locator('#results-container .event-card .event-icon').allInnerTexts();
        for (const ic of icons) {
          expect(ic.trim()).toBe(league);
        }
      });
    }
    await leagueSelect.selectOption('');

    for (const cat of categories) {
      const expected = results.filter((r) => r.category === cat);
      await categorySelect.selectOption(cat);
      await checkState(expected.length, `category=${cat}`, async () => {
        const texts = await cards.allInnerTexts();
        for (const t of texts) {
          expect(t).toContain(cat);
        }
      });
    }
    await categorySelect.selectOption('');

    for (const scope of ['national', 'latam', 'international']) {
      await page.locator(`#results-filters .filter-btn[data-scope="${scope}"]`).click();
      for (const league of leagues) {
        const expected = results.filter((r) => matchesScope(r, scope) && r.league === league);
        await leagueSelect.selectOption(league);
        await checkState(expected.length, `scope=${scope} & league=${league}`);
      }
    }
    await resetBtn.click();

    for (const league of leagues) {
      await leagueSelect.selectOption(league);
      for (const cat of categories) {
        const expected = results.filter((r) => r.league === league && r.category === cat);
        await categorySelect.selectOption(cat);
        await checkState(expected.length, `league=${league} & category=${cat}`);
      }
    }
    await resetBtn.click();

    await sortSelect.selectOption('date-desc');
    const descDates = (await cards.evaluateAll((els) => els.map((e) => e.dataset.date || ''))).map(parseSortDate);
    for (let i = 1; i < descDates.length; i++) {
      expect(descDates[i]).toBeLessThanOrEqual(descDates[i - 1]);
    }

    await sortSelect.selectOption('date-asc');
    const ascDates = (await cards.evaluateAll((els) => els.map((e) => e.dataset.date || ''))).map(parseSortDate);
    for (let i = 1; i < ascDates.length; i++) {
      expect(ascDates[i]).toBeGreaterThanOrEqual(ascDates[i - 1]);
    }

    await sortSelect.selectOption('league-asc');
    const sortedLeagues = (await page.locator('#results-container .event-card .event-icon').allInnerTexts()).map((s) => s.trim());
    for (let i = 1; i < sortedLeagues.length; i++) {
      expect(sortedLeagues[i].localeCompare(sortedLeagues[i - 1], undefined, { sensitivity: 'base' }), `Out of order at ${i}: ${sortedLeagues[i - 1]} -> ${sortedLeagues[i]}`).toBeGreaterThanOrEqual(0);
    }

    await resetBtn.click();

    const sampleLeague = leagues[0];
    const expectedSearch = results.filter((r) => (r.league || '').toLowerCase() === sampleLeague.toLowerCase());
    await searchInput.fill(`  ${sampleLeague.toLowerCase()}  `);
    const searchCount = await cards.count();
    expect(searchCount).toBe(Math.min(expectedSearch.length, PAGE_SIZE));
    expect(await countEl.innerText()).toContain(String(expectedSearch.length));

    await searchInput.fill('zzzz_nonexistent_query_12345');
    await checkState(0, 'search=nonexistent');
    await resetBtn.click();
    await checkState(results.length, 'reset');
    await expect(searchInput).toHaveValue('');
    await expect(leagueSelect).toHaveValue('');
    await expect(categorySelect).toHaveValue('');
    await expect(sortSelect).toHaveValue('date-desc');

    for (const lang of ['en', 'pt', 'es']) {
      await page.evaluate((l) => {
        document.dispatchEvent(new CustomEvent('langChanged', { detail: { lang: l } }));
      }, lang);
      await checkNoUndefinedLabels();
    }

    expect(errors).toEqual([]);
  });
});


test("events filter dropdowns show proper default labels (#299)", async ({ page }) => {
  await page.goto("/events.html");
  await expect(page.locator("#filter-league option[value='all']")).toHaveText("Todas las ligas");
  await expect(page.locator("#filter-type option[value='all']")).toHaveText("Todos los tipos");
  await expect(page.locator("#filter-country option[value='all']")).toHaveText("Todos los países");
});

test("results scope filter buttons show active state (#299)", async ({ page }) => {
  await page.goto("/results.html");
  const allBtn = page.locator("#results-filters .filter-btn[data-scope='all']");
  const natBtn = page.locator("#results-filters .filter-btn[data-scope='national']");
  await expect(allBtn).toHaveClass(/active/);
  await natBtn.click();
  await expect(natBtn).toHaveClass(/active/);
  await expect(allBtn).not.toHaveClass(/active/);
});


test("CBKC Olimpíadas 2027 appears under Internacional filter (#307)", async ({ page }) => {
  await page.goto("/events.html");
  await page.selectOption("#filter-league", "CBKC");
  await page.selectOption("#filter-type", "international");
  const list = page.locator("#event-list");
  await expect(list).toContainText("Olimpíadas CBKC 2027");
  await expect(list).not.toContainText("🇦🇷");
});
