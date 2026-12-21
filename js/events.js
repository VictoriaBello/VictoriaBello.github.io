document.addEventListener('DOMContentLoaded', () => {
  const listContainer = document.getElementById('event-list');
  if (!listContainer) return;

  const pastWrapper = document.getElementById('past-events-wrapper');
  const pastSummary = document.getElementById('past-events-summary');
  const pastList = document.getElementById('past-event-list');
  const periodFilter = document.getElementById('filter-period');
  const leagueFilter = document.getElementById('filter-league');
  const typeFilter = document.getElementById('filter-type');
  const limit = parseInt(listContainer.dataset.limit || '0', 10);

  let events = [];
  let activeLang = localStorage.getItem('lang') || document.documentElement.lang || 'es';

  async function loadEvents() {
    try {
      const res = await fetch('data/events.json');
      events = await res.json();
      if (leagueFilter) populateLeagueFilter();
      renderEvents();
    } catch (err) {
      console.error('Error cargando events.json:', err);
    }
  }

  function populateLeagueFilter() {
    const leagues = [...new Set(events.map(ev => ev.league).filter(Boolean))];
    leagues.forEach(league => {
      const opt = document.createElement('option');
      opt.value = league;
      opt.textContent = league;
      leagueFilter.appendChild(opt);
    });
  }

  function getTodayStart() {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), now.getDate());
  }

  function getCountdownBadge(ev, lang) {
    const today = getTodayStart();
    const start = new Date(ev.startDate + 'T00:00:00');
    const end = new Date(ev.endDate + 'T23:59:59');
    if (today >= start && today <= end) {
      return { text: lang === 'en' ? 'Ongoing' : 'En curso', bg: '#2e7d32', color: '#fff' };
    }
    const diffDays = Math.ceil((start - today) / (1000 * 60 * 60 * 24));
    if (diffDays === 0) return { text: lang === 'en' ? 'Today' : 'Hoy', bg: '#d32f2f', color: '#fff' };
    if (diffDays === 1) return { text: lang === 'en' ? 'Tomorrow' : 'Mañana', bg: '#e65100', color: '#fff' };
    if (diffDays > 1) {
      return { text: lang === 'en' ? `In ${diffDays} days` : `En ${diffDays} días`, bg: '#eee', color: '#333' };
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
    if (!ev.judges) return '';
    const label = lang === 'en' ? 'Judges' : 'Jueces';
    if (typeof ev.judges === 'string') {
      return `<p><strong>${label}:</strong> ${ev.judges}</p>`;
    }
    if (Array.isArray(ev.judges)) {
      return `<p><strong>${label}:</strong> ${ev.judges.join(', ')}</p>`;
    }
    const parts = [];
    if (ev.judges.head) parts.push(`${lang === 'en' ? 'Head' : 'Principal'}: ${ev.judges.head}`);
    if (ev.judges.tracking) parts.push(`${lang === 'en' ? 'Tracking' : 'Rastro'}: ${ev.judges.tracking}`);
    if (ev.judges.a) parts.push(`A: ${ev.judges.a}`);
    if (ev.judges.b) parts.push(`B: ${ev.judges.b}`);
    if (ev.judges.c) parts.push(`C: ${ev.judges.c}`);
    if (parts.length === 0) return '';
    return `<p style="font-size:0.9rem;"><strong>${label}:</strong> ${parts.join(' · ')}</p>`;
  }

  function buildCard(ev, lang, showBadge) {
    const dateLabel = lang === 'en' ? 'Date' : 'Fecha';
    const locLabel = lang === 'en' ? 'Location' : 'Lugar';
    const gcalLabel = lang === 'en' ? 'Add to Google Calendar' : 'Agregar a Google Calendar';
    const icon = ev.type === 'international' ? '🌍' : '🇦🇷';
    const title = ev.title[lang] || ev.title.es;
    const loc = ev.location[lang] || ev.location.es;
    const badge = showBadge ? getCountdownBadge(ev, lang) : null;
    const badgeHtml = badge
      ? `<span style="display:inline-block;padding:2px 8px;border-radius:12px;font-size:0.75rem;font-weight:bold;background:${badge.bg};color:${badge.color};margin-left:8px;">${badge.text}</span>`
      : '';
    const judgesHtml = buildJudgesHtml(ev, lang);
    const gcalUrl = buildGCalUrl(ev, title, loc);

    const card = document.createElement('div');
    card.className = `event-card ${ev.type}`;
    card.innerHTML = `
      <div class="event-header">
        <h4 class="event-title">${title}${badgeHtml}</h4>
        <span class="event-icon">${icon}</span>
      </div>
      <div class="event-details">
        <p><strong>${dateLabel}:</strong> ${window.formatDateRange ? window.formatDateRange(ev.startDate, ev.endDate, lang) : ev.startDate + ' → ' + ev.endDate}</p>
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
    const lang = activeLang === 'en' ? 'en' : 'es';
    const today = getTodayStart();
    const selectedPeriod = periodFilter ? periodFilter.value : 'upcoming';
    const selectedLeague = leagueFilter ? leagueFilter.value : 'all';
    const selectedType = typeFilter ? typeFilter.value : 'all';

    const baseFiltered = events
      .filter(ev => selectedLeague === 'all' || ev.league === selectedLeague)
      .filter(ev => selectedType === 'all' || ev.type === selectedType);

    const upcoming = baseFiltered
      .filter(ev => new Date(ev.endDate + 'T23:59:59') >= today)
      .sort((a, b) => a.startDate.localeCompare(b.startDate));

    const past = baseFiltered
      .filter(ev => new Date(ev.endDate + 'T23:59:59') < today)
      .sort((a, b) => b.startDate.localeCompare(a.startDate));

    listContainer.innerHTML = '';
    let mainList = upcoming;
    if (selectedPeriod === '2026' || selectedPeriod === '2027') {
      mainList = baseFiltered
        .filter(ev => ev.startDate.startsWith(selectedPeriod) || ev.endDate.startsWith(selectedPeriod))
        .sort((a, b) => a.startDate.localeCompare(b.startDate));
    } else if (selectedPeriod === 'all') {
      mainList = [...upcoming, ...past];
    }

    const toRender = limit > 0 ? mainList.slice(0, limit) : mainList;
    if (toRender.length === 0) {
      listContainer.innerHTML = `<p>${lang === 'en' ? 'No upcoming events for this filter.' : 'No hay próximos eventos para este filtro.'}</p>`;
    } else {
      toRender.forEach(ev => listContainer.appendChild(buildCard(ev, lang, true)));
    }

    if (pastWrapper && pastList && pastSummary) {
      const showPastSection = selectedPeriod === 'upcoming' && past.length > 0 && limit === 0;
      pastWrapper.style.display = showPastSection ? 'block' : 'none';
      if (showPastSection) {
        pastSummary.textContent = `${lang === 'en' ? 'Past events' : 'Eventos pasados'} (${past.length})`;
        pastList.innerHTML = '';
        past.forEach(ev => pastList.appendChild(buildCard(ev, lang, false)));
      }
    }
  }

  if (periodFilter) periodFilter.addEventListener('change', renderEvents);
  if (leagueFilter) leagueFilter.addEventListener('change', renderEvents);
  if (typeFilter) typeFilter.addEventListener('change', renderEvents);

  document.addEventListener('langChanged', (e) => {
    activeLang = e.detail.lang;
    renderEvents();
  });

  loadEvents();
});
