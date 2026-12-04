import { readJson } from './utilities.js';

let initialized = false;
let unavailableDates = [];
let renderCalendar = () => {};

export async function refreshAvailability() {
  try {
    const response = await fetch('/api/availability/', { credentials: 'same-origin' });
    if (!response.ok) return;
    const result = await response.json();
    if (!result || !Array.isArray(result.unavailable)) return;
    unavailableDates = result.unavailable;
    renderCalendar();
  } catch (error) {
    // Keep the initial server-rendered availability if refreshing fails.
  }
}

export function initCalendar() {
  if (initialized) return;
  initialized = true;

  const dayContainer = document.getElementById('calDays');
  if (!dayContainer) return;

  const data = readJson('unavailable-dates', []);
  unavailableDates = Array.isArray(data) ? data : [];

  const months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const startMonth = new Date(today.getFullYear(), today.getMonth(), 1);
  let view = new Date(startMonth);
  let selected = null;
  let selectionTimer = null;

  const toIsoDate = (year, month, day) => `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
  const formatDate = (value) => {
    const [year, month, day] = value.split('-').map(Number);
    return `${months[month - 1]} ${day}, ${year}`;
  };

  const render = () => {
    const year = view.getFullYear();
    const month = view.getMonth();
    const title = document.getElementById('calTitle');
    const previous = document.getElementById('calPrev');
    const next = document.getElementById('calNext');
    if (!title || !previous || !next) return;

    title.textContent = `${months[month]} ${year}`;
    previous.disabled = view <= startMonth;
    const firstDay = new Date(year, month, 1).getDay();
    const totalDays = new Date(year, month + 1, 0).getDate();
    let html = '<span></span>'.repeat(firstDay);

    for (let day = 1; day <= totalDays; day += 1) {
      const key = toIsoDate(year, month, day);
      const date = new Date(year, month, day);
      const past = date < today;
      const booked = unavailableDates.includes(key);
      const classes = [
        'cal-day', past ? 'past' : '', booked && !past ? 'booked' : '',
        +date === +today ? 'today' : '', key === selected ? 'selected' : ''
      ].join(' ').replace(/\s+/g, ' ').trim();
      const availability = past ? '' : booked ? ', unavailable' : ', available';
      html += `<button type="button" class="${classes}" data-date="${key}" ${past ? 'disabled' : ''} aria-label="${formatDate(key)}${availability}">${day}<i></i></button>`;
    }
    dayContainer.innerHTML = html;
  };

  const setStatus = (text, color) => {
    const status = document.getElementById('calStatusText');
    const dot = document.getElementById('calStatusDot');
    if (status) status.textContent = text;
    if (dot) dot.style.background = color;
  };

  dayContainer.addEventListener('click', (event) => {
    const button = event.target.closest('button[data-date]');
    if (!button || button.disabled) return;
    selected = button.dataset.date;
    render();
    setStatus(`${formatDate(selected)} selected. Checking availability…`, '#A9B3C4');
    clearTimeout(selectionTimer);
    selectionTimer = window.setTimeout(() => {
      if (unavailableDates.includes(selected)) {
        setStatus(`${formatDate(selected)} is already booked. Please choose another date.`, '#C0504D');
      } else {
        setStatus(`${formatDate(selected)} is available. You can reserve it below.`, '#4C9A6A');
        const eventDate = document.getElementById('op_eventDate');
        if (eventDate) {
          eventDate.value = selected;
          eventDate.dispatchEvent(new Event('input', { bubbles: true }));
          eventDate.dispatchEvent(new Event('change', { bubbles: true }));
        }
      }
    }, 600);
  });

  document.getElementById('calPrev')?.addEventListener('click', () => {
    view = new Date(view.getFullYear(), view.getMonth() - 1, 1);
    render();
  });
  document.getElementById('calNext')?.addEventListener('click', () => {
    view = new Date(view.getFullYear(), view.getMonth() + 1, 1);
    render();
  });

  renderCalendar = render;
  render();
}
