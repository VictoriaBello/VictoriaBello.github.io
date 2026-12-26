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
    const res = await fetch('data/lang.json');
    translations = await res.json();
    applyLanguage(currentLang);
  } catch (err) {
    console.error('Error cargando lang.json:', err);
  }
}

function getNestedValue(obj, path) {
  return path.split('.').reduce((acc, part) => acc && acc[part], obj);
}

function applyLanguage(lang) {
  currentLang = lang;
  localStorage.setItem('lang', lang);
  document.documentElement.lang = lang;

  document.querySelectorAll('[data-i18n]').forEach(el => {
    const key = el.getAttribute('data-i18n');
    const text = getNestedValue(translations[lang], key);
    if (text) el.textContent = text;
  });

  document.dispatchEvent(new CustomEvent('langChanged', { detail: { lang } }));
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
