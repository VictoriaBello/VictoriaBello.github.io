document.addEventListener('DOMContentLoaded', () => {
  const container = document.getElementById('results-container');
  const filterBtns = document.querySelectorAll('#results-filters .filter-btn');
  const searchInput = document.getElementById('results-search');
  const leagueSelect = document.getElementById('results-league');
  const categorySelect = document.getElementById('results-category');
  const resetBtn = document.getElementById('results-reset');
  const countEl = document.getElementById('results-count');
  const paginationEl = document.getElementById('results-pagination');
  if (!container) return;

  let results = [];
  let eventLeagues = [];
  let activeScope = 'all';
  let activeQuery = '';
  let activeLeague = '';
  let activeSort = 'date-desc';
  const sortSelect = document.getElementById('results-sort');
  let activeCategory = '';
  const PAGE_SIZE = 20;
  let currentPage = 1;
  let activeLang = localStorage.getItem('lang') || document.documentElement.lang || 'es';


  function readResultParams() {
    const params = new URLSearchParams(window.location.search);
    if (params.get('scope')) activeScope = params.get('scope');
    if (params.get('q')) activeQuery = params.get('q');
    if (params.get('league')) activeLeague = params.get('league');
    if (params.get('category')) activeCategory = params.get('category');
    if (params.get('sort')) activeSort = params.get('sort');
    const p = parseInt(params.get('page'), 10);
    if (!Number.isNaN(p) && p >= 1) currentPage = p;

    if (searchInput) searchInput.value = activeQuery;
        leagueSelect.value = activeLeague;
    if (categorySelect) categorySelect.value = activeCategory;
    if (sortSelect) sortSelect.value = activeSort;
    if (filterBtns && filterBtns.length) {
      filterBtns.forEach(btn => btn.classList.toggle('active', btn.dataset.scope === activeScope));
    }
  }

  function syncResultParams() {
    const params = new URLSearchParams(window.location.search);
    if (activeScope && activeScope !== 'all') params.set('scope', activeScope);
    else params.delete('scope');
    if (activeQuery) params.set('q', activeQuery);
    else params.delete('q');
    if (activeLeague) params.set('league', activeLeague);
    else params.delete('league');
    if (activeCategory) params.set('category', activeCategory);
    else params.delete('category');
    if (activeSort && activeSort !== 'date-desc') params.set('sort', activeSort);
    else params.delete('sort');
    if (currentPage > 1) params.set('page', String(currentPage));
    else params.delete('page');
    const qs = params.toString();
    const newUrl = qs ? `${window.location.pathname}?${qs}` : window.location.pathname;
    window.history.replaceState(null, '', newUrl);
  }

  const fallbackLabels = {
    es: {
      all: 'Todos',
      national: 'Nacional',
      international: 'Internacional',
      searchPlaceholder: 'Buscar perro, guía, título, país...',
      allLeagues: 'Todas las ligas',
      sortDateDesc: 'Fecha (recientes)',
      sortDateAsc: 'Fecha (antiguos)',
      sortLeagueAsc: 'Liga (A-Z)',
      allCategories: 'Todos los niveles',
      reset: 'Limpiar',
      noResults: 'No hay resultados para este filtro.',
      showing: (from, to, total) => `Mostrando ${from}–${to} de ${total}`,
      prevPage: '← Anterior',
      nextPage: 'Siguiente →',
      pageInfo: (page, totalPages) => `Página ${page} de ${totalPages}`
    },
    en: {
      all: 'All',
      national: 'National',
      international: 'International',
      searchPlaceholder: 'Search dog, handler, title, country...',
      allLeagues: 'All leagues',
      sortDateDesc: 'Date (newest)',
      sortDateAsc: 'Date (oldest)',
      sortLeagueAsc: 'League (A-Z)',
      allCategories: 'All levels',
      reset: 'Clear',
      noResults: 'No results for this filter.',
      showing: (from, to, total) => `Showing ${from}–${to} of ${total}`,
      prevPage: '← Previous',
      nextPage: 'Next →',
      pageInfo: (page, totalPages) => `Page ${page} of ${totalPages}`
    },
    pt: {
      all: 'Todos',
      national: 'Nacional',
      international: 'Internacional',
      searchPlaceholder: 'Buscar cão, condutor, título, país...',
      allLeagues: 'Todas as ligas',
      sortDateDesc: 'Data (recentes)',
      sortDateAsc: 'Data (antigos)',
      sortLeagueAsc: 'Liga (A-Z)',
      allCategories: 'Todos os níveis',
      reset: 'Limpar',
      noResults: 'Nenhum resultado para este filtro.',
      showing: (from, to, total) => `Mostrando ${from}–${to} de ${total}`,
      prevPage: '← Anterior',
      nextPage: 'Próxima →',
      pageInfo: (page, totalPages) => `Página ${page} de ${totalPages}`
    }
  };

  function updateFilterLabels() {
    const lang = ['en', 'pt'].includes(activeLang) ? activeLang : 'es';
    const t = Object.assign({}, fallbackLabels[lang], {
      all: window.getUiLabel ? window.getUiLabel('all', fallbackLabels[lang].all) : fallbackLabels[lang].all,
      national: window.getUiLabel ? window.getUiLabel('national', fallbackLabels[lang].national) : fallbackLabels[lang].national,
      international: window.getUiLabel ? window.getUiLabel('international', fallbackLabels[lang].international) : fallbackLabels[lang].international,
      searchPlaceholder: window.getUiLabel ? window.getUiLabel('searchPlaceholder', fallbackLabels[lang].searchPlaceholder) : fallbackLabels[lang].searchPlaceholder,
      allLeagues: window.getUiLabel ? window.getUiLabel('allLeagues', fallbackLabels[lang].allLeagues) : fallbackLabels[lang].allLeagues,
      sortDateDesc: window.getUiLabel ? window.getUiLabel('sortDateDesc', fallbackLabels[lang].sortDateDesc) : fallbackLabels[lang].sortDateDesc,
      sortDateAsc: window.getUiLabel ? window.getUiLabel('sortDateAsc', fallbackLabels[lang].sortDateAsc) : fallbackLabels[lang].sortDateAsc,
      sortLeagueAsc: window.getUiLabel ? window.getUiLabel('sortLeagueAsc', fallbackLabels[lang].sortLeagueAsc) : fallbackLabels[lang].sortLeagueAsc,
      allCategories: window.getUiLabel ? window.getUiLabel('allCategories', fallbackLabels[lang].allCategories) : fallbackLabels[lang].allCategories,
      reset: window.getUiLabel ? window.getUiLabel('reset', fallbackLabels[lang].reset) : fallbackLabels[lang].reset,
      noResults: window.getUiLabel ? window.getUiLabel('noResults', fallbackLabels[lang].noResults) : fallbackLabels[lang].noResults,
      prevPage: window.getUiLabel ? window.getUiLabel('prevPage', fallbackLabels[lang].prevPage) : fallbackLabels[lang].prevPage,
      nextPage: window.getUiLabel ? window.getUiLabel('nextPage', fallbackLabels[lang].nextPage) : fallbackLabels[lang].nextPage,
      showing: (from, to, total) => window.getUiLabel ? window.getUiLabel('showing', fallbackLabels[lang].showing(from, to, total), { from, to, total }) : fallbackLabels[lang].showing(from, to, total),
      pageInfo: (page, totalPages) => window.getUiLabel ? window.getUiLabel('pageInfo', fallbackLabels[lang].pageInfo(page, totalPages), { page, totalPages }) : fallbackLabels[lang].pageInfo(page, totalPages)
    });
    filterBtns.forEach(btn => {
      const scope = btn.dataset.scope;
      if (t[scope]) btn.textContent = t[scope];
    });
    if (searchInput) searchInput.placeholder = t.searchPlaceholder;
    if (leagueSelect && leagueSelect.options.length > 0) leagueSelect.options[0].textContent = t.allLeagues;
    if (sortSelect && sortSelect.options.length >= 3) {
      sortSelect.options[0].textContent = t.sortDateDesc;
      sortSelect.options[1].textContent = t.sortDateAsc;
      sortSelect.options[2].textContent = t.sortLeagueAsc;
    }
    if (categorySelect && categorySelect.options.length > 0) categorySelect.options[0].textContent = t.allCategories;
    if (resetBtn) resetBtn.textContent = t.reset;
  }

  function populateSelects() {
    const lang = ['en', 'pt'].includes(activeLang) ? activeLang : 'es';
    const t = Object.assign({}, fallbackLabels[lang], {
      all: window.getUiLabel ? window.getUiLabel('all', fallbackLabels[lang].all) : fallbackLabels[lang].all,
      national: window.getUiLabel ? window.getUiLabel('national', fallbackLabels[lang].national) : fallbackLabels[lang].national,
      international: window.getUiLabel ? window.getUiLabel('international', fallbackLabels[lang].international) : fallbackLabels[lang].international,
      searchPlaceholder: window.getUiLabel ? window.getUiLabel('searchPlaceholder', fallbackLabels[lang].searchPlaceholder) : fallbackLabels[lang].searchPlaceholder,
      allLeagues: window.getUiLabel ? window.getUiLabel('allLeagues', fallbackLabels[lang].allLeagues) : fallbackLabels[lang].allLeagues,
      sortDateDesc: window.getUiLabel ? window.getUiLabel('sortDateDesc', fallbackLabels[lang].sortDateDesc) : fallbackLabels[lang].sortDateDesc,
      sortDateAsc: window.getUiLabel ? window.getUiLabel('sortDateAsc', fallbackLabels[lang].sortDateAsc) : fallbackLabels[lang].sortDateAsc,
      sortLeagueAsc: window.getUiLabel ? window.getUiLabel('sortLeagueAsc', fallbackLabels[lang].sortLeagueAsc) : fallbackLabels[lang].sortLeagueAsc,
      allCategories: window.getUiLabel ? window.getUiLabel('allCategories', fallbackLabels[lang].allCategories) : fallbackLabels[lang].allCategories,
      reset: window.getUiLabel ? window.getUiLabel('reset', fallbackLabels[lang].reset) : fallbackLabels[lang].reset,
      noResults: window.getUiLabel ? window.getUiLabel('noResults', fallbackLabels[lang].noResults) : fallbackLabels[lang].noResults,
      prevPage: window.getUiLabel ? window.getUiLabel('prevPage', fallbackLabels[lang].prevPage) : fallbackLabels[lang].prevPage,
      nextPage: window.getUiLabel ? window.getUiLabel('nextPage', fallbackLabels[lang].nextPage) : fallbackLabels[lang].nextPage,
      showing: (from, to, total) => window.getUiLabel ? window.getUiLabel('showing', fallbackLabels[lang].showing(from, to, total), { from, to, total }) : fallbackLabels[lang].showing(from, to, total),
      pageInfo: (page, totalPages) => window.getUiLabel ? window.getUiLabel('pageInfo', fallbackLabels[lang].pageInfo(page, totalPages), { page, totalPages }) : fallbackLabels[lang].pageInfo(page, totalPages)
    });
    const leagues = [...new Set(results.map(r => r.league).filter(l => l && l.toLowerCase() !== 'caniva'))].sort();
    const categories = [...new Set(results.map(r => r.category).filter(Boolean))].sort();

    if (leagueSelect) {
      leagueSelect.innerHTML = `<option value="">${t.allLeagues}</option>` +
        leagues.map(l => `<option value="${l}">${l}</option>`).join('');
      leagueSelect.value = activeLeague;
    }

    if (categorySelect) {
      categorySelect.innerHTML = `<option value="">${t.allCategories}</option>` +
        categories.map(c => `<option value="${c}">${c}</option>`).join('');
      categorySelect.value = activeCategory;
    }
  }

  function matchesQuery(item, q) {
    if (!q) return true;
    const norm = q.toLowerCase();
    const titleStr = typeof item.title === 'object' ? `${item.title.es || ''} ${item.title.en || ''}` : (item.title || '');
    const locStr = typeof item.location === 'object' ? `${item.location.es || ''} ${item.location.en || ''}` : (item.location || '');
    const baseText = `${titleStr} ${locStr} ${item.league || ''} ${item.category || ''} ${item.source || ''} ${item.judge || ''}`.toLowerCase();
    if (baseText.includes(norm)) return true;

    if (Array.isArray(item.podium)) {
      return item.podium.some(p =>
        `${p.dog || ''} ${p.handler || ''} ${p.country || ''} ${p.breed || ''} ${p.rating || ''}`.toLowerCase().includes(norm)
      );
    }
    return false;
  }

  async function loadResults() {
    try {
      const RESULT_FILES = [
    'data/results_caniva.json',
    'data/results_poa.json',
    'data/results_cbkc.json',
    'data/results_fci.json',
    'data/results_fmbb.json',
    'data/results_rsv2000.json',
    'data/results_wusv.json',
  ];
      const [chunks, evRes] = await Promise.all([
        Promise.all(RESULT_FILES.map((url) => fetch(url).then((r) => (r.ok ? r.json() : [])).catch(() => []))),
        fetch('data/events.json').catch(() => null)
      ]);
      results = chunks.flat();
      const events = evRes && evRes.ok ? await evRes.json() : [];
      eventLeagues = Array.isArray(events) ? events.map(e => e.league).filter(Boolean) : [];
      populateSelects();
      readResultParams();
      updateFilterLabels();
      renderResults();
    } catch (err) {
      console.error('Error cargando results_*.json:', err);
    }
  }

  function renderResults() {
    const lang = ['en', 'pt'].includes(activeLang) ? activeLang : 'es';
    container.innerHTML = '';

    const parseSortDate = (d) => {
      if (!d) return 0;
      const head = String(d).split(' / ')[0].trim();
      const iso = /^(\d{4})-(\d{2})-(\d{2})/.exec(head);
      if (iso) return Date.UTC(+iso[1], +iso[2] - 1, +iso[3]);
      const dmy = /^(\d{1,2})\/(\d{1,2})\/(\d{4})/.exec(head);
      if (dmy) return Date.UTC(+dmy[3], +dmy[2] - 1, +dmy[1]);
      const ts = Date.parse(head);
      return Number.isNaN(ts) ? 0 : ts;
    };

    const filtered = results
      .filter(item => {
        if (activeScope === 'national' && item.scope !== 'national') return false;
        if (activeScope === 'latam' && item.scope !== 'latam') return false;
        if (activeScope === 'international' && item.scope !== 'international' && item.scope !== 'latam') return false;
        if (activeLeague && item.league !== activeLeague) return false;
        if (activeCategory && item.category !== activeCategory) return false;
        if (!matchesQuery(item, activeQuery)) return false;
        return true;
      })
      .sort((a, b) => {
        if (activeSort === 'league-asc') {
          const cmp = String(a.league || '').localeCompare(String(b.league || ''));
          if (cmp !== 0) return cmp;
          return parseSortDate(b.date) - parseSortDate(a.date);
        }
        const diff = parseSortDate(a.date) - parseSortDate(b.date);
        return activeSort === 'date-asc' ? diff : -diff;
      });

    if (filtered.length === 0) {
      if (countEl) countEl.textContent = '';
      if (paginationEl) {
        paginationEl.style.display = 'none';
        paginationEl.innerHTML = '';
      }
      container.innerHTML = `<p class="results-empty">${(window.getUiLabel ? window.getUiLabel('noResults', fallbackLabels[lang].noResults) : fallbackLabels[lang].noResults)}</p>`;
      return;
    }

    const totalPages = Math.ceil(filtered.length / PAGE_SIZE);
    syncResultParams();
    if (currentPage > totalPages) currentPage = totalPages;
    if (currentPage < 1) currentPage = 1;
    const startIdx = (currentPage - 1) * PAGE_SIZE;
    const endIdx = Math.min(startIdx + PAGE_SIZE, filtered.length);
    const pageItems = filtered.slice(startIdx, endIdx);

    if (countEl) {
      countEl.textContent = (window.getUiLabel ? window.getUiLabel('showing', fallbackLabels[lang].showing(startIdx + 1, endIdx, filtered.length), { from: startIdx + 1, to: endIdx, total: filtered.length }) : fallbackLabels[lang].showing(startIdx + 1, endIdx, filtered.length));
    }

    if (paginationEl) {
      if (totalPages <= 1) {
        paginationEl.style.display = 'none';
        paginationEl.innerHTML = '';
      } else {
        paginationEl.style.display = 'flex';
        paginationEl.innerHTML = `
          <button type="button" id="results-prev" ${currentPage <= 1 ? 'disabled' : ''} class="results-page-btn">${(window.getUiLabel ? window.getUiLabel('prevPage', fallbackLabels[lang].prevPage) : fallbackLabels[lang].prevPage)}</button>
          <span id="results-page-info" class="results-page-info">${(window.getUiLabel ? window.getUiLabel('pageInfo', fallbackLabels[lang].pageInfo(currentPage, totalPages), { page: currentPage, totalPages }) : fallbackLabels[lang].pageInfo(currentPage, totalPages))}</span>
          <button type="button" id="results-next" ${currentPage >= totalPages ? 'disabled' : ''} class="results-page-btn">${(window.getUiLabel ? window.getUiLabel('nextPage', fallbackLabels[lang].nextPage) : fallbackLabels[lang].nextPage)}</button>
        `;
        const prevBtn = document.getElementById('results-prev');
        const nextBtn = document.getElementById('results-next');
        if (prevBtn) {
          prevBtn.addEventListener('click', () => {
            if (currentPage > 1) {
              currentPage -= 1;
              renderResults();
              container.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }
          });
        }
        if (nextBtn) {
          nextBtn.addEventListener('click', () => {
            if (currentPage < totalPages) {
              currentPage += 1;
              renderResults();
              container.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }
          });
        }
      }
    }

    pageItems.forEach(item => {
      const card = document.createElement('div');
      const scopeClass = item.scope === 'national' ? 'national' : 'international';
      card.className = `event-card ${scopeClass}`;
      card.dataset.date = item.date || '';
      card.dataset.league = item.league || '';
      const title = typeof item.title === 'string' ? item.title : (item.title?.[lang] || item.title?.es || item.name || '');
      const loc = typeof item.location === 'string' ? item.location : (item.location?.[lang] || item.location?.es || '');
      const noteText = typeof item.note === 'string' ? item.note : (item.note?.[lang] || item.note?.es || '');
      const note = noteText ? `<p class="results-note"><em>${noteText}</em></p>` : '';
      const catBadge = item.category ? `<span class="results-cat-badge">${item.category}</span>` : '';

      let rows = '';
      if (item.podium && item.podium.length > 0) {
        rows = `
          <div class="results-table-wrap">
            <div class="table-scroll"><table class="results-table">
              <thead>
                <tr class="results-head-row">
                  <th class="results-cell">#</th>
                  <th class="results-cell">${lang === 'en' ? 'Handler' : (lang === 'pt' ? 'Condutor' : 'Guía')}</th>
                  <th class="results-cell">${lang === 'en' ? 'Dog' : (lang === 'pt' ? 'Cão' : 'Perro')}</th>
                  <th class="results-cell">A / B / C</th>
                  <th class="results-cell">Total</th>
                </tr>
              </thead>
              <tbody>
                ${item.podium.map(p => {
                  const q = activeQuery ? activeQuery.toLowerCase() : '';
                  const isMatch = q && [p.handler, p.dog, p.country].some(v => String(v || '').toLowerCase().includes(q));
                  return `
                  <tr class="results-row${isMatch ? ' results-row-match' : ''}">
                    <td class="results-cell"><strong>${p.place != null && p.place !== '' ? `${p.place}°` : '-'}</strong></td>
                    <td class="results-cell">${p.handler} (${p.country})</td>
                    <td class="results-cell">${p.dog}</td>
                    <td class="results-cell">${p.a ?? '-'} / ${p.b ?? '-'} / ${p.c ?? '-'}</td>
                    <td class="results-cell"><strong>${p.total ?? '-'}</strong> ${p.rating || ''}${p.scoreWarning ? ` <span title="${p.scoreWarning}" class="results-score-warn">⚠ ${p.computedTotal} calc.</span>` : ''}${p.scoreWarning && item.link ? ` <a href="${item.link}" target="_blank" rel="noopener noreferrer" class="results-source-warn-link">fuente oficial</a>` : ''}</td>
                  </tr>
                `;
                }).join('')}
              </tbody>
            </table></div>
          </div>
        `;
      }

      card.innerHTML = `
        <div class="event-header">
          <h4 class="event-title">${title}${catBadge}</h4>
          <span class="event-icon">${item.league || ''}</span>
        </div>
        <div class="event-details">
          <p><strong>${lang === 'en' ? 'Date' : (lang === 'pt' ? 'Data' : 'Fecha')}:</strong> ${(item.date && item.date.includes(" / ")) ? window.formatDateRange(...item.date.split(" / "), lang) : (window.formatDisplayDate ? window.formatDisplayDate(item.date, lang) : item.date)} · <strong>${lang === 'en' ? 'Location' : (lang === 'pt' ? 'Local' : 'Lugar')}:</strong> ${loc}</p>
          ${rows}
          ${note}
          ${item.link ? `<p class="results-source-link"><a href="${item.link}" target="_blank" rel="noopener noreferrer">${item.source || 'Fuente'}</a></p>` : ''}
        </div>
      `;
      container.appendChild(card);
    });
  }

  filterBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      filterBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      activeScope = btn.dataset.scope;
        currentPage = 1;
      renderResults();
    });
  });

  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      activeQuery = e.target.value.trim();
        currentPage = 1;
      renderResults();
    });
  }

  if (leagueSelect) {
    leagueSelect.addEventListener('change', (e) => {
      activeLeague = e.target.value;
        currentPage = 1;
      renderResults();
    });
  }

  if (categorySelect) {
    categorySelect.addEventListener('change', (e) => {
      activeCategory = e.target.value;
        currentPage = 1;
      renderResults();
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      activeScope = 'all';
      activeQuery = '';
      activeLeague = '';
      activeCategory = '';
      activeSort = 'date-desc';
    currentPage = 1;
      filterBtns.forEach(b => b.classList.toggle('active', b.dataset.scope === 'all'));
      if (searchInput) searchInput.value = '';
      if (leagueSelect) leagueSelect.value = '';
      if (categorySelect) categorySelect.value = '';
      if (sortSelect) sortSelect.value = 'date-desc';
      renderResults();
    });
  }

  if (sortSelect) {
    sortSelect.addEventListener('change', (e) => {
      activeSort = e.target.value;
        currentPage = 1;
      renderResults();
    });
  }

  document.addEventListener('langChanged', (e) => {
    activeLang = e.detail.lang;
    updateFilterLabels();
    renderResults();
  });

  loadResults();
});
