document.addEventListener('DOMContentLoaded', () => {
  const calendarContainer = document.getElementById('calendar-container');
  if (!calendarContainer) return;

  const monthNames = {
    es: ["Enero","Febrero","Marzo","Abril","Mayo","Junio","Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"],
    en: ["January","February","March","April","May","June","July","August","September","October","November","December"]
  };
  const daysOfWeek = {
    es: ['Dom','Lun','Mar','Mié','Jue','Vie','Sáb'],
    en: ['Sun','Mon','Tue','Wed','Thu','Fri','Sat']
  };

  let events = [];
  const now = new Date();
  let currentYear = now.getFullYear();
  let currentMonth = now.getMonth();
  let activeLang = localStorage.getItem('lang') || document.documentElement.lang || 'es';

  async function loadEvents() {
    try {
      const res = await fetch('data/events.json');
      events = await res.json();
      renderCalendar();
    } catch (err) {
      console.error('Error cargando events.json:', err);
    }
  }

  function hideTooltip() {
    const tooltip = document.getElementById('calendar-tooltip');
    if (tooltip) tooltip.style.display = 'none';
  }

  function renderCalendar() {
    const lang = ['en', 'pt'].includes(activeLang) ? activeLang : 'es';
    const today = new Date();
    const isCurrentMonth =
      currentYear === today.getFullYear() &&
      currentMonth === today.getMonth();

    hideTooltip();
    calendarContainer.innerHTML = '';
    calendarContainer.style.display = 'flex';
    calendarContainer.style.flexDirection = 'column';
    calendarContainer.style.alignItems = 'center';

    const isMobile = window.innerWidth <= 600;
    const width = isMobile ? '100%' : '420px';

    // Header compacto con botón Hoy/Today
    const header = document.createElement('div');
    header.id = 'calendar-header';
    header.style.width = width;
    header.style.display = 'flex';
    header.style.justifyContent = 'space-between';
    header.style.alignItems = 'center';
    header.style.gap = '6px';
    header.style.margin = '0 0 8px';
    header.innerHTML = `
      <button id="prev-month" style="padding:2px 8px;cursor:pointer;"><</button>
      <h3 style="margin:0;font-size:${isMobile ? '1rem' : '1.15rem'};flex:1;text-align:center;">
        ${monthNames[lang][currentMonth]} ${currentYear}
      </h3>
      <button id="today-btn" ${isCurrentMonth ? 'disabled' : ''} style="padding:2px 8px;cursor:${isCurrentMonth ? 'default' : 'pointer'};font-size:0.8rem;opacity:${isCurrentMonth ? '0.5' : '1'};">
        ${lang === 'en' ? 'Today' : (lang === 'pt' ? 'Hoje' : 'Hoy')}
      </button>
      <button id="next-month" style="padding:2px 8px;cursor:pointer;">></button>
    `;
    calendarContainer.appendChild(header);

    // Tabla compacta
    const table = document.createElement('table');
    table.id = 'calendar-table';
    table.style.width = width;
    table.style.borderCollapse = 'collapse';
    table.style.textAlign = 'center';
    table.style.fontSize = isMobile ? '0.75rem' : '0.85rem';

    const thead = document.createElement('thead');
    const headerRow = document.createElement('tr');
    daysOfWeek[lang].forEach(day => {
      const th = document.createElement('th');
      th.textContent = day;
      th.style.padding = '4px';
      th.style.borderBottom = '1px solid #ccc';
      headerRow.appendChild(th);
    });
    thead.appendChild(headerRow);
    table.appendChild(thead);

    const tbody = document.createElement('tbody');
    const firstDay = new Date(currentYear, currentMonth, 1).getDay();
    const monthLength = new Date(currentYear, currentMonth + 1, 0).getDate();

    let date = 1;
    for (let i = 0; i < 6; i++) {
      const weekRow = document.createElement('tr');
      for (let j = 0; j < 7; j++) {
        const cell = document.createElement('td');
        cell.style.padding = '4px';
        cell.style.height = isMobile ? '28px' : '32px';
        cell.style.border = '1px solid #eee';

        if ((i === 0 && j < firstDay) || date > monthLength) {
          cell.textContent = '';
        } else {
          const cellDate = new Date(currentYear, currentMonth, date);
          cell.textContent = date;

          const dayEvents = events.filter(ev => {
            const start = new Date(ev.startDate + 'T00:00:00');
            const end = new Date(ev.endDate + 'T23:59:59');
            return cellDate >= start && cellDate <= end;
          });

          if (dayEvents.length > 0) {
            cell.style.backgroundColor = dayEvents[dayEvents.length - 1].color || '#FFDEB4';
            cell.style.cursor = 'pointer';
            cell.dataset.events = JSON.stringify(
              dayEvents.map(ev => ({
                title: ev.title[lang] || ev.title.es,
                start: ev.startDate,
                end: ev.endDate
              }))
            );
          }

          if (
            cellDate.getFullYear() === today.getFullYear() &&
            cellDate.getMonth() === today.getMonth() &&
            cellDate.getDate() === today.getDate()
          ) {
            cell.style.border = '2px solid #333';
          }
          date++;
        }
        weekRow.appendChild(cell);
      }
      tbody.appendChild(weekRow);
    }
    table.appendChild(tbody);
    calendarContainer.appendChild(table);

    // Tooltip
    let tooltip = document.getElementById('calendar-tooltip');
    if (!tooltip) {
      tooltip = document.createElement('div');
      tooltip.id = 'calendar-tooltip';
      tooltip.style.position = 'absolute';
      tooltip.style.padding = '6px 10px';
      tooltip.style.background = 'rgba(0,0,0,0.85)';
      tooltip.style.color = '#fff';
      tooltip.style.borderRadius = '4px';
      tooltip.style.fontSize = '0.8rem';
      tooltip.style.pointerEvents = 'none';
      tooltip.style.display = 'none';
      tooltip.style.zIndex = 1000;
      document.body.appendChild(tooltip);
    }

    table.querySelectorAll('td[data-events]').forEach(cell => {
      cell.addEventListener('mouseover', (e) => {
        const list = JSON.parse(cell.dataset.events);
        tooltip.innerHTML = list.map(ev => {
          const range = window.formatDateRange
            ? window.formatDateRange(ev.start, ev.end, activeLang)
            : `${ev.start} → ${ev.end}`;
          return `<div><strong>${ev.title}</strong><br>${range}</div>`;
        }).join('<hr style="border:none;border-top:1px solid rgba(255,255,255,0.2);margin:4px 0;">');
        tooltip.style.display = 'block';
        tooltip.style.left = (e.pageX + 10) + 'px';
        tooltip.style.top = (e.pageY + 10) + 'px';
      });
      cell.addEventListener('mousemove', (e) => {
        tooltip.style.left = (e.pageX + 10) + 'px';
        tooltip.style.top = (e.pageY + 10) + 'px';
      });
      cell.addEventListener('mouseout', hideTooltip);
    });

    document.getElementById('prev-month').addEventListener('click', () => {
      currentMonth--;
      if (currentMonth < 0) { currentMonth = 11; currentYear--; }
      renderCalendar();
    });
    document.getElementById('next-month').addEventListener('click', () => {
      currentMonth++;
      if (currentMonth > 11) { currentMonth = 0; currentYear++; }
      renderCalendar();
    });
    document.getElementById('today-btn').addEventListener('click', () => {
      const t = new Date();
      currentYear = t.getFullYear();
      currentMonth = t.getMonth();
      renderCalendar();
    });
  }

  document.addEventListener('langChanged', (e) => {
    activeLang = e.detail.lang;
    renderCalendar();
  });

  window.addEventListener('resize', renderCalendar);
  window.addEventListener('scroll', hideTooltip);
  loadEvents();
});
