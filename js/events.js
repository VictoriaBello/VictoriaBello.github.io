document.addEventListener('DOMContentLoaded', () => {
  const listContainer = document.getElementById('event-list');
  if (!listContainer) return;

  const pastWrapper = document.getElementById('past-events-wrapper');
  const pastSummary = document.getElementById('past-events-summary');
  const pastList = document.getElementById('past-event-list');
  const periodFilter = document.getElementById('filter-period');
  const leagueFilter = document.getElementById('filter-league');
  const typeFilter = document.getElementById('filter-type');
  const countryWrapper = document.getElementById('filter-country-wrapper');
  const countryFilter = document.getElementById('filter-country');
  const paginationContainer = document.getElementById('events-pagination');
  const limit = parseInt(listContainer.dataset.limit || '0', 10);
  const PAGE_SIZE = 18;
  let currentPage = 1;

  let events = [];
  let activeLang = localStorage.getItem('lang') || document.documentElement.lang || 'es';


  let hydratedFromUrl = false;
  function readEventParams() {
    const params = new URLSearchParams(window.location.search);
    if (periodFilter && params.get('period')) periodFilter.value = params.get('period');
    if (leagueFilter && params.get('league')) {
      const raw = params.get('league').trim();
      const match = [...leagueFilter.options].find(o => o.value.toLowerCase() === raw.toLowerCase());
      const val = match ? match.value : raw;
      if (!match) {
        const opt = document.createElement('option');
        opt.value = val;
        opt.textContent = val;
        leagueFilter.appendChild(opt);
      }
      leagueFilter.value = val;
    }
    if (typeFilter && params.get('type')) typeFilter.value = params.get('type');
    if (countryFilter && params.get('country')) countryFilter.value = params.get('country');
    const rawPage = parseInt(params.get('page') || '1', 10);
    currentPage = (!Number.isNaN(rawPage) && rawPage >= 1) ? rawPage : 1;
    hydratedFromUrl = true;
  }
  function syncEventParams() {
    if (!hydratedFromUrl) return;
    const params = new URLSearchParams(window.location.search);
    if (periodFilter && periodFilter.value && periodFilter.value !== 'all') params.set('period', periodFilter.value);
    else params.delete('period');
    if (leagueFilter && leagueFilter.value && leagueFilter.value !== 'all') params.set('league', leagueFilter.value);
    else params.delete('league');
    if (typeFilter && typeFilter.value && typeFilter.value !== 'all') params.set('type', typeFilter.value);
    else params.delete('type');
    if (countryFilter && countryFilter.value && countryFilter.value !== 'all') params.set('country', countryFilter.value);
    else params.delete('country');
    if (limit === 0 && currentPage > 1) params.set('page', String(currentPage));
    else params.delete('page');
    const qs = params.toString();
    const newUrl = qs ? `${window.location.pathname}?${qs}` : window.location.pathname;
    try { window.history.replaceState(null, '', newUrl); } catch {}
  }

  async function loadEvents() {
    try {
      const res = await fetch('data/events.json');
      events = await res.json();
      if (leagueFilter) populateLeagueFilter();
      if (countryFilter) populateCountryFilter();
      readEventParams();
      if (countryFilter && countryFilter.value !== 'all') populateCountryFilter();
      renderEvents();
      queueMicrotask(readEventParams);
      setTimeout(readEventParams, 0);
    } catch (err) {
      console.error('Error cargando events.json:', err);
    }
  }

  function populateLeagueFilter() {
    const leagues = [...new Set(events.map(ev => ev.league).filter(l => l && l.toLowerCase() !== 'caniva'))].sort();
    leagues.forEach(league => {
      const opt = document.createElement('option');
      opt.value = league;
      opt.textContent = league;
      leagueFilter.appendChild(opt);
    });
  }

  function getCountryLabel(code, lang) {
    try {
      const dn = new Intl.DisplayNames([lang], { type: 'region' });
      return dn.of(code) || code;
    } catch {
      return code;
    }
  }

  function populateCountryFilter() {
    if (!countryFilter) return;
    const lang = ['en', 'pt'].includes(activeLang) ? activeLang : 'es';
    const current = countryFilter.value || 'all';
    const allLabel = lang === 'en' ? 'All countries' : (lang === 'pt' ? 'Todos os países' : 'Todos los países');
    const countries = [...new Set(
      events
        .filter(ev => ev.type === 'international')
        .map(ev => (ev.country || '').trim().toUpperCase())
        .filter(c => c && c !== 'INT')
    )].sort((a, b) => getCountryLabel(a, lang).localeCompare(getCountryLabel(b, lang), lang));

    countryFilter.innerHTML = `<option value="all">${allLabel}</option>`;
    countries.forEach(code => {
      const opt = document.createElement('option');
      opt.value = code;
      opt.textContent = getCountryLabel(code, lang);
      countryFilter.appendChild(opt);
    });
    countryFilter.value = countries.includes(current) ? current : 'all';
  }

  function getTodayStart() {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), now.getDate());
  }

  function getCountdownBadge(ev, lang) {
    const today = getTodayStart();
    const start = new Date((ev.date || ev.startDate) + 'T00:00:00');
    const end = new Date((ev.endDate || ev.date || ev.startDate) + 'T23:59:59');
    if (today >= start && today <= end) {
      return { text: lang === 'en' ? 'Ongoing' : (lang === 'pt' ? 'Em andamento' : 'En curso'), bg: '#2e7d32', color: '#fff' };
    }
    const diffDays = Math.ceil((start - today) / (1000 * 60 * 60 * 24));
    if (diffDays === 0) return { text: lang === 'en' ? 'Today' : (lang === 'pt' ? 'Hoje' : 'Hoy'), bg: '#d32f2f', color: '#fff' };
    if (diffDays === 1) return { text: lang === 'en' ? 'Tomorrow' : (lang === 'pt' ? 'Amanhã' : 'Mañana'), bg: '#e65100', color: '#fff' };
    if (diffDays > 1) {
      return { text: lang === 'en' ? `In ${diffDays} days` : (lang === 'pt' ? `Em ${diffDays} dias` : `En ${diffDays} días`), bg: '#eee', color: '#333' };
    }
    return null;
  }

  function formatGCalDate(dateStr, addDays = 0) {
    const d = new Date(dateStr + 'T00:00:00');
    if (addDays) d.setDate(d.getDate() + addDays);
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}${m}${day}`;
  }

  function buildGCalUrl(ev, title, loc) {
    const start = formatGCalDate(ev.startDate, 0);
    const end = formatGCalDate(ev.endDate || ev.startDate, 1);
    const params = new URLSearchParams({
      action: 'TEMPLATE',
      text: title,
      dates: `${start}/${end}`,
      location: loc,
      details: ev.link ? `${ev.league} — ${ev.link}` : (ev.league || '')
    });
    return `https://calendar.google.com/calendar/render?${params.toString()}`;
  }

  function buildJudgesHtml(ev, lang) {
    const tba = lang === 'en' ? 'TBA' : (lang === 'pt' ? 'A confirmar' : 'A confirmar');
    const label = lang === 'en' ? 'Judges' : (lang === 'pt' ? 'Juízes' : 'Jueces');
    if (!ev.judges) {
      return `<p><strong>${label}:</strong> ${tba}</p>`;
    }
    if (typeof ev.judges === 'string') {
      return `<p><strong>${label}:</strong> ${ev.judges || tba}</p>`;
    }
    if (Array.isArray(ev.judges)) {
      const list = ev.judges.filter(Boolean).join(', ');
      return `<p><strong>${label}:</strong> ${list || tba}</p>`;
    }
    const parts = [
      `${lang === 'en' ? 'Head' : (lang === 'pt' ? 'Principal' : 'Principal')}: ${ev.judges.head || tba}`,
      `${lang === 'en' ? 'Tracking' : (lang === 'pt' ? 'Rastreamento' : 'Rastro')}: ${ev.judges.tracking || tba}`,
      `A: ${ev.judges.a || tba}`,
      `B: ${ev.judges.b || tba}`,
      `C: ${ev.judges.c || tba}`,
    ];
    return `<p><strong>${label}:</strong> ${parts.join(' · ')}</p>`;
  }

  function buildCard(ev, lang, showBadge) {
    const dateLabel = lang === 'en' ? 'Date' : (lang === 'pt' ? 'Data' : 'Fecha');
    const locLabel = lang === 'en' ? 'Location' : (lang === 'pt' ? 'Local' : 'Lugar');
    const gcalLabel = lang === 'en' ? 'Add to Google Calendar' : (lang === 'pt' ? 'Adicionar ao Google Agenda' : 'Agregar a Google Calendar');
    const icon = ev.type === 'international' ? '🌍' : '🇦🇷';
    const title = typeof ev.title === 'string' ? ev.title : (ev.title?.[lang] || ev.title?.es || ev.name || '');
    const loc = typeof ev.location === 'string' ? ev.location : (ev.location?.[lang] || ev.location?.es || '');
    const badge = showBadge ? getCountdownBadge(ev, lang) : null;
    const badgeHtml = badge
      ? `<span style="display:inline-block;padding:2px 8px;border-radius:12px;font-size:0.75rem;font-weight:bold;background:${badge.bg};color:${badge.color};margin-left:8px;">${badge.text}</span>`
      : '';
    const judgesHtml = buildJudgesHtml(ev, lang);
    const gcalUrl = buildGCalUrl(ev, title, loc);

    const card = document.createElement('div');
    card.className = `event-card ${ev.type}`;
    card.dataset.league = ev.league || '';
    card.innerHTML = `
      <div class="event-header">
        <h4 class="event-title">${title}${badgeHtml}</h4>
        <span class="event-icon">${icon}</span>
      </div>
      <div class="event-details">
        <p><strong>${dateLabel}:</strong> ${window.formatDateRange ? window.formatDateRange(ev.startDate || ev.date, ev.endDate || ev.startDate || ev.date, lang) : (ev.startDate || ev.date) + ' → ' + (ev.endDate || ev.startDate || ev.date)}</p>
        <p><strong>${locLabel}:</strong> ${loc}</p>
        ${judgesHtml}
        <p style="display:flex;gap:1rem;flex-wrap:wrap;align-items:center;margin-top:0.5rem;">
          ${ev.link ? `<a href="${ev.link}" target="_blank" rel="noopener">${ev.source || ev.league}</a>` : ''}
          <a href="${gcalUrl}" target="_blank" rel="noopener" style="font-size:0.85rem;">📅 ${gcalLabel}</a>
        </p>
      </div>
    `;
    return card;
  }

  function renderEvents() {
    const lang = ['en', 'pt'].includes(activeLang) ? activeLang : 'es';
    const today = getTodayStart();
    const selectedPeriod = periodFilter ? periodFilter.value : 'upcoming';
    const selectedLeague = leagueFilter ? leagueFilter.value : 'all';
    const selectedType = typeFilter ? typeFilter.value : 'all';
    const isIntl = selectedType === 'international';
    if (countryWrapper) countryWrapper.style.display = isIntl ? '' : 'none';
    if (!isIntl && countryFilter) countryFilter.value = 'all';
    const selectedCountry = (isIntl && countryFilter && countryFilter.value) ? countryFilter.value : 'all';

    const baseFiltered = events
      .filter(ev => selectedLeague === 'all' || ev.league === selectedLeague)
      .filter(ev => selectedType === 'all' || ev.type === selectedType)
      .filter(ev => selectedCountry === 'all' || (ev.country || '').trim().toUpperCase() === selectedCountry);

    const upcoming = baseFiltered
      .filter(ev => new Date((ev.endDate || ev.date || ev.startDate) + 'T23:59:59') >= today)
      .sort((a, b) => (a.date || a.startDate || "").localeCompare(b.date || b.startDate || ""));

    const past = baseFiltered
      .filter(ev => new Date((ev.endDate || ev.date || ev.startDate) + 'T23:59:59') < today)
      .sort((a, b) => (b.date || b.startDate || "").localeCompare(a.date || a.startDate || ""));

    const emptyTexts = {
      es: {
        msg: 'No encontramos eventos para esos filtros. Si buscás uno que no aparece,',
        link: 'avisanos desde Sugerencias',
        prev: 'Anterior',
        next: 'Siguiente',
        info: (p, t, c) => `Página ${p} de ${t} (${c} eventos)`
      },
      en: {
        msg: "No events match these filters. If you're looking for one that isn't listed,",
        link: 'let us know via Suggestions',
        prev: 'Previous',
        next: 'Next',
        info: (p, t, c) => `Page ${p} of ${t} (${c} events)`
      },
      pt: {
        msg: 'Não encontramos eventos para esses filtros. Se você procura um que não aparece,',
        link: 'avise-nos em Sugestões',
        prev: 'Anterior',
        next: 'Próxima',
        info: (p, t, c) => `Página ${p} de ${t} (${c} eventos)`
      }
    };
    const t = emptyTexts[lang] || emptyTexts.es;

    listContainer.innerHTML = '';
    let mainList = upcoming;
    if (selectedPeriod === 'next30') {
      const end30 = new Date(today);
      end30.setDate(end30.getDate() + 30);
      end30.setHours(23, 59, 59, 999);
      mainList = upcoming.filter(ev => {
        const start = new Date((ev.startDate || ev.date) + 'T00:00:00');
        return start <= end30;
      });
    } else if (selectedPeriod === '2026' || selectedPeriod === '2027') {
      mainList = baseFiltered
        .filter(ev => String(ev.startDate || ev.date || '').startsWith(selectedPeriod) || String(ev.endDate || ev.date || ev.startDate || '').startsWith(selectedPeriod))
        .sort((a, b) => (a.date || a.startDate || "").localeCompare(b.date || b.startDate || ""));
    } else if (selectedPeriod === 'all') {
      mainList = [...upcoming, ...past];
    }

    const totalItems = mainList.length;
    const totalPages = limit > 0 ? 1 : Math.max(1, Math.ceil(totalItems / PAGE_SIZE));
    if (currentPage > totalPages) currentPage = totalPages;
    if (currentPage < 1) currentPage = 1;
    syncEventParams();

    const toRender = limit > 0
      ? mainList.slice(0, limit)
      : mainList.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);

    if (toRender.length === 0) {
      listContainer.innerHTML = `<p class="events-empty">${t.msg} <a href="suggestions.html">${t.link}</a>.</p>`;
    } else {
      toRender.forEach(ev => listContainer.appendChild(buildCard(ev, lang, true)));
    }

    if (paginationContainer) {
      if (limit > 0 || totalItems <= PAGE_SIZE) {
        paginationContainer.style.display = 'none';
        paginationContainer.innerHTML = '';
      } else {
        paginationContainer.style.display = 'flex';
        paginationContainer.innerHTML = '';
        const prevBtn = document.createElement('button');
        prevBtn.type = 'button';
        prevBtn.textContent = t.prev;
        prevBtn.disabled = currentPage <= 1;
        prevBtn.addEventListener('click', () => {
          if (currentPage > 1) {
            currentPage -= 1;
            renderEvents();
            listContainer.scrollIntoView({ behavior: 'smooth', block: 'start' });
          }
        });
        const info = document.createElement('span');
        info.id = 'events-page-info';
        info.textContent = t.info(currentPage, totalPages, totalItems);
        const nextBtn = document.createElement('button');
        nextBtn.type = 'button';
        nextBtn.textContent = t.next;
        nextBtn.disabled = currentPage >= totalPages;
        nextBtn.addEventListener('click', () => {
          if (currentPage < totalPages) {
            currentPage += 1;
            renderEvents();
            listContainer.scrollIntoView({ behavior: 'smooth', block: 'start' });
          }
        });
        paginationContainer.appendChild(prevBtn);
        paginationContainer.appendChild(info);
        paginationContainer.appendChild(nextBtn);
      }
    }

    if (pastWrapper && pastList && pastSummary) {
      const showPastSection = selectedPeriod === 'upcoming' && past.length > 0 && limit === 0;
      pastWrapper.style.display = showPastSection ? 'block' : 'none';
      if (showPastSection) {
        pastSummary.textContent = `${lang === 'en' ? 'Past events' : (lang === 'pt' ? 'Eventos passados' : 'Eventos pasados')} (${past.length})`;
        pastList.innerHTML = '';
        past.forEach(ev => pastList.appendChild(buildCard(ev, lang, false)));
      }
    }
  }

  const onFilterChange = () => { currentPage = 1; renderEvents(); };
  if (periodFilter) periodFilter.addEventListener('change', onFilterChange);
  if (leagueFilter) leagueFilter.addEventListener('change', onFilterChange);
  if (typeFilter) typeFilter.addEventListener('change', onFilterChange);
  if (countryFilter) countryFilter.addEventListener('change', onFilterChange);

  document.addEventListener('langChanged', (e) => {
    const prevLeague = leagueFilter ? leagueFilter.value : 'all';
    activeLang = e.detail.lang;
    if (countryFilter) populateCountryFilter();
    renderEvents();
    if (leagueFilter && prevLeague && prevLeague !== 'all') leagueFilter.value = prevLeague;
  });

  loadEvents();
});
