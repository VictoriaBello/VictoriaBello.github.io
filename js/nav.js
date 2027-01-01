document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.nav-toggle').forEach((btn) => {
    const header = btn.closest('header');
    const nav = (header && header.querySelector('nav')) || (btn.nextElementSibling && btn.nextElementSibling.matches('nav') ? btn.nextElementSibling : null);
    if (!nav) return;
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      const isOpen = nav.classList.toggle('is-open');
      btn.setAttribute('aria-expanded', String(isOpen));
    });
  });
});
