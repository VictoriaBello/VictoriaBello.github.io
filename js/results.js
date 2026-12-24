document.addEventListener('DOMContentLoaded', () => {
  const container = document.getElementById('results-container');
  const filterBtns = document.querySelectorAll('#results-filters .filter-btn');
  if (!container) return;

  let results = [];
  let activeScope = 'all';
  let activeLang = localStorage.getItem('lang') || document.documentElement.lang || 'es';

  const labels = {
    es: { all: 'Todos', national: 'Nacional', international: 'Internacional' },
    en: { all: 'All', national: 'National', international: 'International' }
  };

  function updateFilterLabels() {
    const lang = activeLang === 'en' ? 'en' : 'es';
    filterBtns.forEach(btn => {
      const scope = btn.dataset.scope;
      if (labels[lang][scope]) btn.textContent = labels[lang][scope];
    });
  }

  async function loadResults() {
    try {
      const res = await fetch('data/results.json');
      results = await res.json();
      updateFilterLabels();
      renderResults();
    } catch (err) {
      console.error('Error cargando results.json:', err);
    }
  }

  function renderResults() {
    const lang = activeLang === 'en' ? 'en' : 'es';
    container.innerHTML = '';

    const filtered = activeScope === 'all'
      ? results
      : results.filter(item => item.scope === activeScope);

    if (filtered.length === 0) {
      container.innerHTML = `<p style="color:#777;">${lang === 'en' ? 'No results for this filter.' : 'No hay resultados para este filtro.'}</p>`;
      return;
    }

    filtered.forEach(item => {
      const card = document.createElement('div');
      const scopeClass = item.scope === 'national' ? 'national' : 'international';
      card.className = `event-card ${scopeClass}`;
      const title = item.title[lang] || item.title.es;
      const loc = item.location[lang] || item.location.es;
      const note = item.note ? `<p style="font-size:0.85rem;color:#777;"><em>${item.note[lang] || item.note.es}</em></p>` : '';
      const catBadge = item.category ? `<span style="display:inline-block;padding:2px 8px;border-radius:4px;background:#e3f2fd;color:#1565c0;font-size:0.75rem;font-weight:bold;margin-left:8px;">${item.category}</span>` : '';

      let rows = '';
      if (item.podium && item.podium.length > 0) {
        rows = `
          <table style="width:100%;border-collapse:collapse;margin-top:0.8rem;font-size:0.9rem;">
            <thead>
              <tr style="border-bottom:1px solid #ddd;text-align:left;">
                <th style="padding:4px;">#</th>
                <th style="padding:4px;">${lang === 'en' ? 'Handler' : 'Guía'}</th>
                <th style="padding:4px;">${lang === 'en' ? 'Dog' : 'Perro'}</th>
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
          </table>
        `;
      }

      card.innerHTML = `
        <div class="event-header">
          <h4 class="event-title">${title}${catBadge}</h4>
          <span class="event-icon">${item.league}</span>
        </div>
        <div class="event-details">
          <p><strong>${lang === 'en' ? 'Date' : 'Fecha'}:</strong> ${(item.date && item.date.includes(" / ")) ? window.formatDateRange(...item.date.split(" / "), lang) : (window.formatDisplayDate ? window.formatDisplayDate(item.date, lang) : item.date)} · <strong>${lang === 'en' ? 'Location' : 'Lugar'}:</strong> ${loc}</p>
          ${rows}
          ${note}
          <p style="margin-top:0.6rem;"><a href="${item.link}" target="_blank">${item.source}</a></p>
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
      renderResults();
    });
  });

  document.addEventListener('langChanged', (e) => {
    activeLang = e.detail.lang;
    updateFilterLabels();
    renderResults();
  });

  loadResults();
});
