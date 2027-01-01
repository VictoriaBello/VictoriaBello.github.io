document.addEventListener('DOMContentLoaded', () => {
  const list = document.getElementById('news-list');
  const searchInput = document.getElementById('news-search');
  const categorySelect = document.getElementById('news-category');
  const sourceSelect = document.getElementById('news-source');
  const resetBtn = document.getElementById('news-reset');
  if (!list) return;
  const limit = parseInt(list.dataset.limit || '0', 10);

  let items = [];
  let activeQuery = '';
  let activeCategory = '';
  let activeSource = '';
  let activeLang = localStorage.getItem('lang') || document.documentElement.lang || 'es';
  const PAGE_SIZE = 6;
  let visibleCount = PAGE_SIZE;

  const fallbackLabels = {
    es: {
      searchPlaceholder: 'Buscar noticia, fuente...',
      allCategories: 'Todas las categorías',
      allSources: 'Todas las fuentes',
      reset: 'Limpiar',
      source: 'Fuente:',
      empty: 'No hay noticias cargadas todavía.',
      noResults: 'No hay noticias para este filtro.',
      loadMore: 'Ver más'
    },
    en: {
      searchPlaceholder: 'Search news, source...',
      allCategories: 'All categories',
      allSources: 'All sources',
      reset: 'Clear',
      source: 'Source:',
      empty: 'No news posted yet.',
      noResults: 'No news for this filter.',
      loadMore: 'Show more'
    },
    pt: {
      searchPlaceholder: 'Buscar notícia, fonte...',
      allCategories: 'Todas as categorias',
      allSources: 'Todas as fontes',
      reset: 'Limpar',
      source: 'Fonte:',
      empty: 'Nenhuma notícia publicada ainda.',
      noResults: 'Nenhuma notícia para este filtro.',
      loadMore: 'Ver mais'
    }
  };

  function getCategory(n, lang) {
    if (!n.category) return '';
    return typeof n.category === 'object' ? (n.category[lang] || n.category.es || '') : n.category;
  }

  function updateFilterLabels() {
    const lang = ['en', 'pt'].includes(activeLang) ? activeLang : 'es';
    const t = Object.assign({}, fallbackLabels[lang], {
      searchPlaceholder: window.getUiLabel ? window.getUiLabel('newsSearchPlaceholder', fallbackLabels[lang].searchPlaceholder) : fallbackLabels[lang].searchPlaceholder,
      allCategories: window.getUiLabel ? window.getUiLabel('newsAllCategories', fallbackLabels[lang].allCategories) : fallbackLabels[lang].allCategories,
      allSources: window.getUiLabel ? window.getUiLabel('newsAllSources', fallbackLabels[lang].allSources) : fallbackLabels[lang].allSources,
      reset: window.getUiLabel ? window.getUiLabel('reset', fallbackLabels[lang].reset) : fallbackLabels[lang].reset,
      source: window.getUiLabel ? window.getUiLabel('newsSource', fallbackLabels[lang].source) : fallbackLabels[lang].source,
      empty: window.getUiLabel ? window.getUiLabel('newsEmpty', fallbackLabels[lang].empty) : fallbackLabels[lang].empty,
      noResults: window.getUiLabel ? window.getUiLabel('newsNoResults', fallbackLabels[lang].noResults) : fallbackLabels[lang].noResults,
      loadMore: window.getUiLabel ? window.getUiLabel('newsLoadMore', fallbackLabels[lang].loadMore) : fallbackLabels[lang].loadMore
    });
    if (searchInput) searchInput.placeholder = t.searchPlaceholder;
    if (categorySelect && categorySelect.options.length > 0) categorySelect.options[0].textContent = t.allCategories;
    if (sourceSelect && sourceSelect.options.length > 0) sourceSelect.options[0].textContent = t.allSources;
    if (resetBtn) resetBtn.textContent = t.reset;
  }

  function populateSelects() {
    const lang = ['en', 'pt'].includes(activeLang) ? activeLang : 'es';
    const t = Object.assign({}, fallbackLabels[lang], {
      searchPlaceholder: window.getUiLabel ? window.getUiLabel('newsSearchPlaceholder', fallbackLabels[lang].searchPlaceholder) : fallbackLabels[lang].searchPlaceholder,
      allCategories: window.getUiLabel ? window.getUiLabel('newsAllCategories', fallbackLabels[lang].allCategories) : fallbackLabels[lang].allCategories,
      allSources: window.getUiLabel ? window.getUiLabel('newsAllSources', fallbackLabels[lang].allSources) : fallbackLabels[lang].allSources,
      reset: window.getUiLabel ? window.getUiLabel('reset', fallbackLabels[lang].reset) : fallbackLabels[lang].reset,
      source: window.getUiLabel ? window.getUiLabel('newsSource', fallbackLabels[lang].source) : fallbackLabels[lang].source,
      empty: window.getUiLabel ? window.getUiLabel('newsEmpty', fallbackLabels[lang].empty) : fallbackLabels[lang].empty,
      noResults: window.getUiLabel ? window.getUiLabel('newsNoResults', fallbackLabels[lang].noResults) : fallbackLabels[lang].noResults,
      loadMore: window.getUiLabel ? window.getUiLabel('newsLoadMore', fallbackLabels[lang].loadMore) : fallbackLabels[lang].loadMore
    });
    const categories = [...new Set(items.map(n => getCategory(n, lang)).filter(Boolean))].sort();
    const sources = [...new Set(items.map(n => n.source).filter(Boolean))].sort();

    if (categorySelect) {
      categorySelect.innerHTML = `<option value="">${t.allCategories}</option>` +
        categories.map(c => `<option value="${c}">${c}</option>`).join('');
      categorySelect.value = categories.includes(activeCategory) ? activeCategory : '';
      activeCategory = categorySelect.value;
    }

    if (sourceSelect) {
      sourceSelect.innerHTML = `<option value="">${t.allSources}</option>` +
        sources.map(s => `<option value="${s}">${s}</option>`).join('');
      sourceSelect.value = sources.includes(activeSource) ? activeSource : '';
      activeSource = sourceSelect.value;
    }
  }

  function mapFacebookPost(p) {
    const date = (p.time || '').slice(0, 10);
    const text = (p.text || '').trim();
    const firstLine = text.split('\n')[0] || 'Facebook update';
    const title = firstLine.length > 90 ? `${firstLine.slice(0, 87)}...` : firstLine;
    const sourceName = (p.source_url || '')
      .replace(/^https?:\/\/(www\.)?facebook\.com\//, '')
      .replace(/\/$/, '') || 'Facebook';

    return {
      date,
      category: { es: 'Facebook', en: 'Facebook' },
      title: { es: title, en: title },
      summary: { es: text, en: text },
      link: p.post_url || p.source_url || '',
      source: sourceName
    };
  }

  async function loadNews() {
    try {
      const [newsRes, fbRes] = await Promise.all([
        fetch('data/news.json'),
        fetch('data/facebook_posts.json').catch(() => null)
      ]);

      const newsData = newsRes && newsRes.ok ? await newsRes.json() : [];
      const fbJson = fbRes && fbRes.ok ? await fbRes.json() : { posts: [] };
      const EXCLUDED_RE = /\b(seminari[oa]|seminar|workshop|cl[ií]nica|curso|taller)\b/i;
      const fbItems = Array.isArray(fbJson.posts)
        ? fbJson.posts.filter(p => !EXCLUDED_RE.test(p.text || '')).map(mapFacebookPost)
        : [];

      items = [...newsData, ...fbItems];
      items.sort((a, b) => (b.date || '').localeCompare(a.date || ''));
      populateSelects();
      updateFilterLabels();
      renderNews();
    } catch (err) {
      console.error('Error cargando noticias:', err);
    }
  }

  function formatDate(iso, lang) {
    if (!iso) return '';
    if (window.formatDate) return window.formatDate(iso, lang);
    return iso;
  }

  function renderNews() {
    const lang = ['en', 'pt'].includes(activeLang) ? activeLang : 'es';
    const t = Object.assign({}, fallbackLabels[lang], {
      searchPlaceholder: window.getUiLabel ? window.getUiLabel('newsSearchPlaceholder', fallbackLabels[lang].searchPlaceholder) : fallbackLabels[lang].searchPlaceholder,
      allCategories: window.getUiLabel ? window.getUiLabel('newsAllCategories', fallbackLabels[lang].allCategories) : fallbackLabels[lang].allCategories,
      allSources: window.getUiLabel ? window.getUiLabel('newsAllSources', fallbackLabels[lang].allSources) : fallbackLabels[lang].allSources,
      reset: window.getUiLabel ? window.getUiLabel('reset', fallbackLabels[lang].reset) : fallbackLabels[lang].reset,
      source: window.getUiLabel ? window.getUiLabel('newsSource', fallbackLabels[lang].source) : fallbackLabels[lang].source,
      empty: window.getUiLabel ? window.getUiLabel('newsEmpty', fallbackLabels[lang].empty) : fallbackLabels[lang].empty,
      noResults: window.getUiLabel ? window.getUiLabel('newsNoResults', fallbackLabels[lang].noResults) : fallbackLabels[lang].noResults,
      loadMore: window.getUiLabel ? window.getUiLabel('newsLoadMore', fallbackLabels[lang].loadMore) : fallbackLabels[lang].loadMore
    });

    if (!items.length) {
      list.innerHTML = `<p>${t.empty}</p>`;
      return;
    }

    const q = activeQuery.toLowerCase();
    const filtered = items.filter(n => {
      const cat = getCategory(n, lang);
      if (activeCategory && cat !== activeCategory) return false;
      if (activeSource && (n.source || '') !== activeSource) return false;
      if (q) {
        const titleStr = typeof n.title === 'object' ? `${n.title.es || ''} ${n.title.en || ''}` : (n.title || '');
        const sumStr = typeof n.summary === 'object' ? `${n.summary.es || ''} ${n.summary.en || ''}` : (n.summary || '');
        const hay = `${titleStr} ${sumStr} ${cat} ${n.source || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (!filtered.length) {
      list.innerHTML = `<p style="color:#777;">${t.noResults}</p>`;
      return;
    }

    const maxItems = limit > 0 ? limit : visibleCount;
    const toRender = filtered.slice(0, maxItems);
    const hasMore = limit === 0 && filtered.length > visibleCount;

    list.innerHTML = toRender.map(n => {
      const rawSum = (n.summary && (n.summary[lang] || n.summary.es)) || '';
      const shortSum = rawSum.length > 200 ? `${rawSum.slice(0, 197)}...` : rawSum;
      return `
      <article class="news-item">
        <div class="news-meta">
          <span class="news-category">${getCategory(n, lang)}</span>
          <span class="news-date">${formatDate(n.date, lang)}</span>
        </div>
        <h3>${(n.title && (n.title[lang] || n.title.es)) || ''}</h3>
        <p>${shortSum}</p>
        ${n.link ? `<p class="news-source"><strong>${t.source}</strong> <a href="${n.link}" target="_blank" rel="noopener">${n.source || n.link}</a></p>` : ''}
      </article>`;
    }).join('') + (hasMore
      ? `<div style="text-align:center;margin-top:1rem;"><button type="button" id="news-load-more" class="btn-secondary">${t.loadMore} (${filtered.length - visibleCount})</button></div>`
      : '');

    const moreBtn = document.getElementById('news-load-more');
    if (moreBtn) {
      moreBtn.addEventListener('click', () => {
        visibleCount += PAGE_SIZE;
        renderNews();
      });
    }
  }

  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      activeQuery = e.target.value.trim();
      renderNews();
    });
  }

  if (categorySelect) {
    categorySelect.addEventListener('change', (e) => {
      activeCategory = e.target.value;
      renderNews();
    });
  }

  if (sourceSelect) {
    sourceSelect.addEventListener('change', (e) => {
      activeSource = e.target.value;
      renderNews();
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      activeQuery = '';
      activeCategory = '';
      activeSource = '';
      if (searchInput) searchInput.value = '';
      if (categorySelect) categorySelect.value = '';
      if (sourceSelect) sourceSelect.value = '';
      renderNews();
    });
  }

  document.addEventListener('langChanged', (e) => {
    activeLang = e.detail.lang;
    populateSelects();
    updateFilterLabels();
    renderNews();
  });

  loadNews();
});
