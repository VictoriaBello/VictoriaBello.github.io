(function () {
  function getLang() {
    const stored = localStorage.getItem("lang");
    if (stored && ["es", "en", "pt"].includes(stored)) return stored;
    const htmlLang = (document.documentElement.lang || "es").slice(0, 2);
    return ["es", "en", "pt"].includes(htmlLang) ? htmlLang : "es";
  }

  function renderSponsors(container, items) {
    const placement = container.dataset.sponsorPlacement;
    const lang = getLang();
    const active = items.filter(
      (s) => s.active && Array.isArray(s.placements) && s.placements.includes(placement)
    );

    if (!active.length) {
      container.innerHTML = "";
      return;
    }

    container.innerHTML = active
      .map((s) => {
        const tagline = (s.tagline && (s.tagline[lang] || s.tagline.es)) || "";
        const cta = (s.cta && (s.cta[lang] || s.cta.es)) || "→";
        return `
          <div class="sponsor-card" data-sponsor-id="${s.id}">
            ${s.image ? `<img src="${s.image}" alt="${s.name}" class="sponsor-card-img">` : ""}
            <div class="sponsor-card-body">
              <strong class="sponsor-card-name">${s.name}</strong>
              <p class="sponsor-card-tagline">${tagline}</p>
            </div>
            <a href="${s.url}" class="sponsor-card-cta" target="_blank" rel="sponsored noopener noreferrer" data-sponsor-id="${s.id}">${cta}</a>
          </div>
        `;
      })
      .join("");

    container.querySelectorAll(".sponsor-card-cta").forEach((link) => {
      link.addEventListener("click", () => {
        if (typeof gtag === "function") {
          gtag("event", "sponsor_click", {
            sponsor_id: link.dataset.sponsorId,
            placement: placement,
          });
        }
      });
    });
  }

  let cachedSponsors = null;

  function loadAndRender() {
    const container = document.getElementById("sponsor-slot");
    if (!container) return;
    if (cachedSponsors) {
      renderSponsors(container, cachedSponsors);
      return;
    }
    fetch("data/sponsors.json")
      .then((res) => (res.ok ? res.json() : []))
      .then((data) => {
        cachedSponsors = Array.isArray(data) ? data : [];
        renderSponsors(container, cachedSponsors);
      })
      .catch(() => {});
  }

  document.addEventListener("DOMContentLoaded", () => {
    loadAndRender();
    document.querySelectorAll("[data-set-lang]").forEach((btn) => {
      btn.addEventListener("click", () => setTimeout(loadAndRender, 50));
    });
  });
})();
