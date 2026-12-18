document.addEventListener('DOMContentLoaded', () => {
  const container = document.getElementById('results-container');
  if (!container) return;

  let results = [];
  let activeLang = localStorage.getItem('lang') || document.documentElement.lang || 'es';

  async function loadResults() {
    try {
      const res = await fetch('data/results.json');
      results = await res.json();
      renderResults();
    } catch (err) {
      console.error('Error cargando results.json:', err);
    }
  }

  function renderResults() {
    const lang = activeLang === 'en' ? 'en' : 'es';
    container.innerHTML = '';

    results.forEach(item => {
      const card = document.createElement('div');
      card.className = 'event-card international';
      const title = item.title[lang] || item.title.es;
      const loc = item.location[lang] || item.location.es;
      const note = item.note ? `<p style="font-size:0.85rem;color:#777;"><em>${item.note[lang] || item.note.es}</em></p>` : '';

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
                  <td style="padding:4px;"><strong>${p.total ?? '-'}</strong> ${p.rating || ''}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        `;
      }

      card.innerHTML = `
        <div class="event-header">
          <h4 class="event-title">${title}</h4>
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

  document.addEventListener('langChanged', (e) => {
    activeLang = e.detail.lang;
    renderResults();
  });

  loadResults();
});
