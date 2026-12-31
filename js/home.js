document.addEventListener('DOMContentLoaded', () => {
  const resultsContainer = document.getElementById('home-results-container');
  if (!resultsContainer) return;

  let results = [];
  let activeLang = localStorage.getItem('lang') || document.documentElement.lang || 'es';

  async function loadHomeResults() {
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
      const chunks = await Promise.all(
        RESULT_FILES.map((url) => fetch(url).then((r) => (r.ok ? r.json() : [])).catch(() => []))
      );
      results = chunks.flat();
      renderHomeResults();
    } catch (err) {
      console.error('Error cargando results_*.json en inicio:', err);
    }
  }

  function renderHomeResults() {
    const lang = ['en', 'pt'].includes(activeLang) ? activeLang : 'es';
    const national = results.find(r => r.scope === 'national');
    const international = results.find(r => r.scope === 'international');
    const picks = [national, international].filter(Boolean);

    if (!picks.length) {
      resultsContainer.innerHTML = `<p>${lang === 'en' ? 'No results yet.' : (lang === 'pt' ? 'Nenhum resultado ainda.' : 'No hay resultados cargados.')}</p>`;
      return;
    }

    resultsContainer.innerHTML = picks.map(item => {
      const title = item.title[lang] || item.title.es;
      const loc = item.location[lang] || item.location.es;
      const scopeLabel = item.scope === 'national'
        ? (lang === 'en' ? 'National' : 'Nacional')
        : (lang === 'en' ? 'International' : 'Internacional');
      const podiumRows = (item.podium || []).slice(0, 3).map(p => `
        <tr style="border-bottom:1px solid #f0f0f0;">
          <td style="padding:4px;"><strong>${p.place}°</strong></td>
          <td style="padding:4px;">${p.handler} (${p.country})</td>
          <td style="padding:4px;">${p.dog}</td>
          <td style="padding:4px;"><strong>${p.total ?? '-'}</strong></td>
        </tr>
      `).join('');

      return `
        <div class="event-card ${item.scope === 'national' ? 'national' : 'international'}">
          <div class="event-header">
            <h4 class="event-title">${title}</h4>
            <span class="event-icon">${scopeLabel} · ${item.league}</span>
          </div>
          <div class="event-details">
            <p>${loc}</p>
            ${podiumRows ? `<div class="table-scroll"><table style="width:100%;border-collapse:collapse;margin-top:0.5rem;font-size:0.9rem;"><tbody>${podiumRows}</tbody></table></div>` : ''}
          </div>
        </div>
      `;
    }).join('');
  }

  document.addEventListener('langChanged', (e) => {
    activeLang = e.detail.lang;
    renderHomeResults();
  });

  loadHomeResults();
});
