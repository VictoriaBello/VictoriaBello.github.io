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

  const labels = {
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
    const t = labels[lang];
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
    const t = labels[lang];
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
        if (activeScope !== 'all' && item.scope !== activeScope) return false;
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
      container.innerHTML = `<p style="color:#777;">${labels[lang].noResults}</p>`;
      return;
    }

    const totalPages = Math.ceil(filtered.length / PAGE_SIZE);
    if (currentPage > totalPages) currentPage = totalPages;
    if (currentPage < 1) currentPage = 1;
    const startIdx = (currentPage - 1) * PAGE_SIZE;
    const endIdx = Math.min(startIdx + PAGE_SIZE, filtered.length);
    const pageItems = filtered.slice(startIdx, endIdx);

    if (countEl) {
      countEl.textContent = labels[lang].showing(startIdx + 1, endIdx, filtered.length);
    }

    if (paginationEl) {
      if (totalPages <= 1) {
        paginationEl.style.display = 'none';
        paginationEl.innerHTML = '';
      } else {
        paginationEl.style.display = 'flex';
        paginationEl.innerHTML = `
          <button type="button" id="results-prev" ${currentPage <= 1 ? 'disabled' : ''} style="padding:0.4rem 0.8rem;border:1px solid #ccc;border-radius:6px;background:#fff;cursor:${currentPage <= 1 ? 'not-allowed' : 'pointer'};">${labels[lang].prevPage}</button>
          <span id="results-page-info" style="font-size:0.9rem;color:#555;">${labels[lang].pageInfo(currentPage, totalPages)}</span>
          <button type="button" id="results-next" ${currentPage >= totalPages ? 'disabled' : ''} style="padding:0.4rem 0.8rem;border:1px solid #ccc;border-radius:6px;background:#fff;cursor:${currentPage >= totalPages ? 'not-allowed' : 'pointer'};">${labels[lang].nextPage}</button>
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
      const note = noteText ? `<p style="font-size:0.85rem;color:#777;"><em>${noteText}</em></p>` : '';
      const catBadge = item.category ? `<span style="display:inline-block;padding:2px 8px;border-radius:4px;background:#e3f2fd;color:#1565c0;font-size:0.75rem;font-weight:bold;margin-left:8px;">${item.category}</span>` : '';

      let rows = '';
      if (item.podium && item.podium.length > 0) {
        rows = `
          <div style="overflow-x:auto;">
            <div class="table-scroll"><table style="width:100%;border-collapse:collapse;margin-top:0.8rem;font-size:0.9rem;">
              <thead>
                <tr style="border-bottom:1px solid #ddd;text-align:left;">
                  <th style="padding:4px;">#</th>
                  <th style="padding:4px;">${lang === 'en' ? 'Handler' : (lang === 'pt' ? 'Condutor' : 'Guía')}</th>
                  <th style="padding:4px;">${lang === 'en' ? 'Dog' : (lang === 'pt' ? 'Cão' : 'Perro')}</th>
                  <th style="padding:4px;">A / B / C</th>
                  <th style="padding:4px;">Total</th>
                </tr>
              </thead>
              <tbody>
                ${item.podium.map(p => `
                  <tr style="border-bottom:1px solid #f0f0f0;">
                    <td style="padding:4px;"><strong>${p.place}°</strong></td>
                    <td style="padding:4px;">${p.handler} (${p.country})</td>
                    <td style="padding:4px;">${p.dog}</td>
                    <td style="padding:4px;">${p.a ?? '-'} / ${p.b ?? '-'} / ${p.c ?? '-'}</td>
                    <td style="padding:4px;"><strong>${p.total ?? '-'}</strong> ${p.rating || ''}${p.scoreWarning ? ` <span title="${p.scoreWarning}" style="display:inline-block;margin-left:4px;padding:1px 6px;border-radius:4px;font-size:0.75em;background:#fff3cd;color:#856404;border:1px solid #ffeeba;">⚠ ${p.computedTotal} calc.</span>` : ''}${p.scoreWarning && item.link ? ` <a href="${item.link}" target="_blank" rel="noopener noreferrer" style="font-size:0.75em;margin-left:4px;">fuente oficial</a>` : ''}</td>
                  </tr>
                `).join('')}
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
