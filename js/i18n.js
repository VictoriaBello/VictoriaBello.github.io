let currentLang = localStorage.getItem('lang') || 'es';
let translations = {};

const MONTH_ABBR = {
  es: ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'],
  en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
  pt: ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez']
};

window.formatDisplayDate = function(dateStr, lang) {
  if (!dateStr) return '';
  const parts = dateStr.trim().split('-');
  if (parts.length !== 3) return dateStr;
  const [y, m, d] = parts;
  const monthIdx = parseInt(m, 10) - 1;
  const day = parseInt(d, 10);
  const l = MONTH_ABBR[lang] ? lang : 'es';
  const abbr = MONTH_ABBR[l][monthIdx] || m;
  return l === 'en' ? `${abbr} ${day}, ${y}` : `${day} ${abbr} ${y}`;
};

window.formatDateRange = function(startStr, endStr, lang) {
  if (!endStr || startStr === endStr) return window.formatDisplayDate(startStr, lang);
  return `${window.formatDisplayDate(startStr, lang)} → ${window.formatDisplayDate(endStr, lang)}`;
};

async function loadTranslations() {
  try {
    const res = await fetch('/data/lang.json');
    translations = await res.json();
    applyLanguage(currentLang);
  } catch (err) {
    console.error('Error cargando lang.json:', err);
  }
}


window.getUiLabel = function(key, fallback = '', vars = null) {
  const safeLang = ['es', 'en', 'pt'].includes(currentLang) ? currentLang : 'es';
  const dict = translations[safeLang] || translations.es || {};
  const fallbackDict = translations.es || {};
  let text = (dict.ui && dict.ui[key]) ?? (fallbackDict.ui && fallbackDict.ui[key]) ?? fallback;
  if (vars && typeof text === 'string') {
    for (const [k, v] of Object.entries(vars)) {
      text = text.replaceAll(`{${k}}`, String(v));
    }
  }
  return text;
};

function getNestedValue(obj, path) {
  return path.split('.').reduce((acc, part) => acc && acc[part], obj);
}

function applyLanguage(lang) {
  const safeLang = ['es', 'en', 'pt'].includes(lang) ? lang : 'es';
  currentLang = safeLang;
  localStorage.setItem('lang', safeLang);
  document.documentElement.lang = safeLang;

  document.querySelectorAll('[data-set-lang]').forEach(btn => {
    const isActive = btn.getAttribute('data-set-lang') === safeLang;
    btn.classList.toggle('active', isActive);
    btn.setAttribute('aria-current', isActive ? 'true' : 'false');
  });

  const dict = translations[safeLang] || translations['es'] || {};
  document.querySelectorAll('[data-i18n]').forEach(el => {
    const key = el.getAttribute('data-i18n');
    const text = getNestedValue(dict, key);
    if (text) el.textContent = text;
  });

  document.dispatchEvent(new CustomEvent('langChanged', { detail: { lang: safeLang } }));
}

document.addEventListener('DOMContentLoaded', () => {
  loadTranslations();
  document.querySelectorAll('[data-set-lang]').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      applyLanguage(btn.getAttribute('data-set-lang'));
    });
  });
});
