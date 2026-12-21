document.addEventListener('DOMContentLoaded', () => {
  const list = document.getElementById('news-list');
  if (!list) return;
  const limit = parseInt(list.dataset.limit || '0', 10);

  let items = [];
  let activeLang = localStorage.getItem('lang') || document.documentElement.lang || 'es';

  async function loadNews() {
    try {
      const res = await fetch('data/news.json');
      items = await res.json();
      items.sort((a, b) => (b.date || '').localeCompare(a.date || ''));
      renderNews();
    } catch (err) {
      console.error('Error cargando news.json:', err);
    }
  }

  function formatDate(iso, lang) {
    if (!iso) return '';
    if (window.formatDate) return window.formatDate(iso, lang);
    return iso;
  }

  function renderNews() {
    const lang = activeLang === 'en' ? 'en' : 'es';
    const sourceLabel = lang === 'en' ? 'Source:' : 'Fuente:';

    if (!items.length) {
      list.innerHTML = `<p>${lang === 'en' ? 'No news posted yet.' : 'No hay noticias cargadas todavía.'}</p>`;
      return;
    }

    const toRender = limit > 0 ? items.slice(0, limit) : items;
    list.innerHTML = toRender.map(n => `
      <article class="news-item">
        <div class="news-meta">
          <span class="news-category">${n.category[lang] || n.category.es}</span>
          <span class="news-date">${formatDate(n.date, lang)}</span>
        </div>
        <h3>${n.title[lang] || n.title.es}</h3>
        <p>${n.summary[lang] || n.summary.es}</p>
        ${n.link ? `<p class="news-source"><strong>${sourceLabel}</strong> <a href="${n.link}" target="_blank" rel="noopener">${n.source || n.link}</a></p>` : ''}
      </article>
    `).join('');
  }

  document.addEventListener('langChanged', (e) => {
    activeLang = e.detail.lang;
    renderNews();
  });

  loadNews();
});
