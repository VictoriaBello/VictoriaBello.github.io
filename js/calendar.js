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
  let currentDate = new Date();
  let currentYear = currentDate.getFullYear();
  let currentMonth = currentDate.getMonth();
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

  function renderCalendar() {
    const lang = activeLang === 'en' ? 'en' : 'es';
    calendarContainer.innerHTML = '';
    calendarContainer.style.display = 'flex';
    calendarContainer.style.flexDirection = 'column';
    calendarContainer.style.alignItems = 'center';

    const isMobile = window.innerWidth <= 600;
    const width = isMobile ? '100%' : '420px';

    // Header compacto
    const header = document.createElement('div');
    header.id = 'calendar-header';
    header.style.width = width;
    header.style.display = 'flex';
    header.style.justifyContent = 'space-between';
    header.style.alignItems = 'center';
    header.style.margin = '0 0 8px';
    header.innerHTML = `
      <button id="prev-month" style="padding:2px 8px;cursor:pointer;"><</button>
      <h3 style="margin:0;font-size:${isMobile ? '1rem' : '1.15rem'}">${monthNames[lang][currentMonth]} ${currentYear}</h3>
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

          events.forEach(ev => {
            const start = new Date(ev.startDate + 'T00:00:00');
            const end = new Date(ev.endDate + 'T23:59:59');
            if (cellDate >= start && cellDate <= end) {
              cell.style.backgroundColor = ev.color || '#FFDEB4';
              cell.style.cursor = 'pointer';
              cell.dataset.title = ev.title[lang] || ev.title.es;
              cell.dataset.type = ev.type;
              cell.dataset.start = ev.startDate;
              cell.dataset.end = ev.endDate;
            }
          });

          const today = new Date();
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
      tooltip.style.background = 'rgba(0,0,0,0.8)';
      tooltip.style.color = '#fff';
      tooltip.style.borderRadius = '4px';
      tooltip.style.fontSize = '0.8rem';
      tooltip.style.pointerEvents = 'none';
      tooltip.style.display = 'none';
      tooltip.style.zIndex = 1000;
      document.body.appendChild(tooltip);
    }

    table.querySelectorAll('td[data-title]').forEach(cell => {
      cell.addEventListener('mouseover', (e) => {
        tooltip.innerHTML = `<strong>${cell.dataset.title}</strong><br>${window.formatDateRange ? window.formatDateRange(cell.dataset.start, cell.dataset.end, activeLang) : cell.dataset.start + " → " + cell.dataset.end}`;
        tooltip.style.display = 'block';
        tooltip.style.left = (e.pageX + 10) + 'px';
        tooltip.style.top = (e.pageY + 10) + 'px';
      });
      cell.addEventListener('mousemove', (e) => {
        tooltip.style.left = (e.pageX + 10) + 'px';
        tooltip.style.top = (e.pageY + 10) + 'px';
      });
      cell.addEventListener('mouseout', () => {
        tooltip.style.display = 'none';
      });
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
  }

  document.addEventListener('langChanged', (e) => {
    activeLang = e.detail.lang;
    renderCalendar();
  });

  window.addEventListener('resize', renderCalendar);
  loadEvents();
});
