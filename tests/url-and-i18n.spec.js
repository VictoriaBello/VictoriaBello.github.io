const { test, expect } = require('@playwright/test');

test('events.html: persiste filtros en URL y los restaura al recargar', async ({ page }) => {
  await page.goto('/events.html', { waitUntil: 'networkidle' });
  await page.waitForSelector('#filter-league option:nth-child(2)', { state: 'attached' });

  const firstLeague = await page.locator('#filter-league option:nth-child(2)').getAttribute('value');
  await page.selectOption('#filter-league', firstLeague);
  await expect(page).toHaveURL(new RegExp(`league=${encodeURIComponent(firstLeague)}`));

  await page.reload({ waitUntil: 'networkidle' });
  await page.waitForSelector('#filter-league option:nth-child(2)', { state: 'attached' });
  await expect(page.locator('#filter-league')).toHaveValue(firstLeague);
});

test('results.html: paginación y filtros persisten en URL y al recargar', async ({ page }) => {
  await page.goto('/results.html', { waitUntil: 'networkidle' });
  await page.waitForSelector('#results-container .event-card');

  await page.fill('#results-search', 'Mariela');
  await expect(page).toHaveURL(/q=Mariela/);

  await page.reload({ waitUntil: 'networkidle' });
  await page.waitForSelector('#results-container .event-card');
  await expect(page.locator('#results-search')).toHaveValue('Mariela');

  await page.goto('/results.html?page=2', { waitUntil: 'networkidle' });
  await page.waitForSelector('#results-container .event-card');
  await expect(page).toHaveURL(/page=2/);
});

test('window.getUiLabel usa fallback e interpolación cuando la clave no existe', async ({ page }) => {
  await page.goto('/results.html', { waitUntil: 'networkidle' });

  const result = await page.evaluate(() => {
    if (typeof window.getUiLabel !== 'function') return null;
    return {
      missing: window.getUiLabel('__clave_inexistente__', 'Fallback {name}', { name: 'IGP' }),
    };
  });

  expect(result).not.toBeNull();
  expect(result.missing).toBe('Fallback IGP');
});
