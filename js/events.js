document.addEventListener('DOMContentLoaded', () => {
  const listContainer = document.getElementById('event-list');
  if (!listContainer) return;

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
    const leagues = [...new Set(events.map(ev => ev.league))];
    leagues.forEach(league => {
      const opt = document.createElement('option');
      opt.value = league;
      opt.textContent = league;
      leagueFilter.appendChild(opt);
    });
  }

  function renderEvents() {
    const lang = activeLang === 'en' ? 'en' : 'es';
    const selectedLeague = leagueFilter ? leagueFilter.value : 'all';
    const selectedType = typeFilter ? typeFilter.value : 'all';

    const filtered = events
      .filter(ev => (selectedLeague === 'all' || ev.league === selectedLeague))
      .filter(ev => (selectedType === 'all' || ev.type === selectedType))
      .sort((a, b) => a.startDate.localeCompare(b.startDate));

    const toRender = limit > 0 ? filtered.slice(0, limit) : filtered;
    const dateLabel = lang === 'en' ? 'Date' : 'Fecha';
    const locLabel = lang === 'en' ? 'Location' : 'Lugar';

    listContainer.innerHTML = '';
    toRender.forEach(ev => {
      const icon = ev.type === 'international' ? '🌍' : '🇦🇷';
      const title = ev.title[lang] || ev.title.es;
      const loc = ev.location[lang] || ev.location.es;

      const card = document.createElement('div');
      card.className = `event-card ${ev.type}`;
      card.innerHTML = `
        <div class="event-header">
          <h4 class="event-title">${title}</h4>
          <span class="event-icon">${icon}</span>
        </div>
        <div class="event-details">
          <p><strong>${dateLabel}:</strong> ${window.formatDateRange ? window.formatDateRange(ev.startDate, ev.endDate, lang) : ev.startDate + " → " + ev.endDate}</p>
          <p><strong>${locLabel}:</strong> ${loc}</p>
          ${ev.link ? `<p><a href="${ev.link}" target="_blank">${ev.source || ev.league}</a></p>` : ''}
        </div>
      `;
      listContainer.appendChild(card);
    });
  }

  if (leagueFilter) leagueFilter.addEventListener('change', renderEvents);
  if (typeFilter) typeFilter.addEventListener('change', renderEvents);

  document.addEventListener('langChanged', (e) => {
    activeLang = e.detail.lang;
    renderEvents();
  });

  loadEvents();
});
