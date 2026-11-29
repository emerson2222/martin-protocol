// Martin Protocol front-end. Prices, availability and reference codes come from Django.
const readJson = (id) => JSON.parse(document.getElementById(id).textContent);
const escapeHtml = (v) => String(v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const csrfToken = () => document.querySelector('input[name="csrfmiddlewaretoken"]').value;
let unavailable = readJson('unavailable-dates');
let renderCalendar = () => {};

// Send a form to Django. Success is only shown after the server has saved the request.
async function send(url, data, form, errorEl) {
  const button = form.querySelector('button[type="submit"]');
  if (button.disabled) return null;
  button.disabled = true;
  errorEl.classList.add('hidden');
  try {
    const response = await fetch(url, { method: 'POST', body: data, credentials: 'same-origin', headers: { 'X-CSRFToken': csrfToken() } });
    const result = await response.json();
    if (response.ok && result.ok) return result;
    errorEl.textContent = Object.entries(result.errors || {}).map(([field, list]) => {
      const label = field === '__all__' || field === 'website_url' ? '' : `${field.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase())}: `;
      return label + list.join(' ');
    }).join(' ');
  } catch (err) {
    errorEl.textContent = 'We could not send your request. Please refresh the page and try again, or contact us directly.';
  } finally {
    button.disabled = false;
  }
  errorEl.classList.remove('hidden');
  return null;
}

async function refreshAvailability() {
  try {
    const response = await fetch('/api/availability/');
    if (response.ok) { unavailable = (await response.json()).unavailable; renderCalendar(); }
  } catch (err) { /* keep the last known dates */ }
}

// State for the 'Build an Instant Quote' Calculator
const quoteState = {
  multiDay: false,
  days: 2,
  occasion: '',
  positions: readJson('quote-roles')
};

// Initialize date pickers & URL hash check on load
// Mobile step indicator follows whichever quote step is visible
(function initQuoteStepIndicator() {
  const ids = ['quoteStep1', 'quoteStep2', 'quoteStep3'];
  const labels = document.querySelectorAll('#quoteStepIndicator [data-step]');
  const sync = () => {
    const cur = ids.findIndex((id) => !document.getElementById(id).classList.contains('hidden'));
    labels.forEach((el, i) => {
      el.classList.toggle('text-obsidian', i === cur);
      el.classList.toggle('text-obsidian/25', i !== cur);
    });
  };
  ids.forEach((id) => new MutationObserver(sync).observe(document.getElementById(id), { attributes: true, attributeFilter: ['class'] }));
  sync();
})();

// Mega menu: close the panel after a choice; it re-opens on the next hover
document.querySelectorAll('.mega-group').forEach((g) => {
  g.addEventListener('click', (e) => {
    if (e.target.closest('.mega-panel button, .mega-panel a')) {
      g.classList.add('is-closed');
      if (document.activeElement) document.activeElement.blur();
    }
  });
  g.addEventListener('mouseleave', () => g.classList.remove('is-closed'));
});

// Show the header divider only after the hero section has scrolled out
(function initHeaderDivider() {
  const header = document.getElementById('siteHeader');
  const hero = document.getElementById('hero');
  if (!header || !hero) return;
  const update = () => {
    const passed = hero.getBoundingClientRect().bottom <= header.offsetHeight;
    header.classList.toggle('is-scrolled', passed);
  };
  window.addEventListener('scroll', update, { passive: true });
  window.addEventListener('resize', update);
  document.addEventListener('DOMContentLoaded', update);
  update();
})();

document.addEventListener('DOMContentLoaded', () => {
  const now = new Date();
  const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
  const opDate = document.getElementById('op_eventDate');
  const iqDate = document.getElementById('iq_startDate');
  if (opDate) opDate.min = today;
  if (iqDate) iqDate.min = today;

  renderQuotePositions();
  recalculateQuote();

  if (window.location.hash === '#quote') {
    openQuoteModal();
  }
});

// Mobile Menu Toggle
function toggleMobileMenu() {
  const menu = document.getElementById('mobileMenu');
  const openIcon = document.getElementById('menuIconOpen');
  const closeIcon = document.getElementById('menuIconClose');
  const isHidden = menu.classList.contains('hidden');
  menu.classList.toggle('hidden', !isHidden);
  openIcon.classList.toggle('hidden', isHidden);
  closeIcon.classList.toggle('hidden', !isHidden);
  document.getElementById('siteHeader').classList.toggle('menu-open', isHidden);
}

// Tap anywhere outside the open menu to close it
document.addEventListener('click', (e) => {
  const menu = document.getElementById('mobileMenu');
  if (!menu || menu.classList.contains('hidden')) return;
  if (menu.contains(e.target) || document.getElementById('mobileMenuBtn').contains(e.target)) return;
  toggleMobileMenu();
});

// Render Interactive Table Rows Inside Instant Quote Modal
function renderQuotePositions() {
  const container = document.getElementById('quotePositionsList');
  if (!container) return;

  container.innerHTML = quoteState.positions.map((pos, index) => {
    const activeText = pos.checked ? 'text-obsidian font-medium' : 'text-obsidian/80 font-medium';
    const stepperState = pos.checked ? 'text-obsidian' : 'text-obsidian/30';

    const tooltipMarkup = pos.tooltip ? `
      <span class="relative group inline-flex items-center ml-1.5">
        <span class="w-4 h-4 rounded-full bg-sand/80 text-taupe text-[11px] font-bold inline-flex items-center justify-center cursor-help">?</span>
        <span class="invisible opacity-0 group-hover:visible group-hover:opacity-100 transition-opacity absolute left-1/2 -translate-x-1/2 bottom-full mb-2 w-56 rounded-md bg-espresso text-ivory font-sans font-medium leading-snug p-2.5 shadow-lg z-30 pointer-events-none text-[14px]">
          ${escapeHtml(pos.tooltip)}
        </span>
      </span>
    ` : '';

    const stepBtn = (field, dir, label, glyph) => `
          <button type="button" data-action="count" data-index="${index}" data-field="${field}" data-delta="${dir}" aria-label="${label} ${escapeHtml(pos.name)} ${field}"
            class="w-7 h-7 rounded-[6px] bg-obsidian/[0.06] hover:bg-obsidian/10 flex items-center justify-center text-[15px] font-medium leading-none cursor-pointer transition-colors">${glyph}</button>`;
    return `
      <div class="grid grid-cols-[40fr_30fr_30fr] sm:grid-cols-[35fr_30fr_35fr] divide-x divide-obsidian/10 items-stretch font-sans text-[15.5px]">
        <div class="flex items-center gap-2.5 px-3 sm:px-4 py-3">
          <input type="checkbox" ${pos.checked ? 'checked' : ''} data-toggle="${index}" aria-label="Select ${escapeHtml(pos.name)}"
            class="w-[18px] h-[18px] rounded-[4px] border-sand accent-espresso cursor-pointer shrink-0" />
          <span data-action="toggle" data-index="${index}" class="${activeText} cursor-pointer select-none leading-snug">${escapeHtml(pos.name)}</span>
          ${tooltipMarkup}
        </div>
        <div class="flex items-center justify-center gap-1.5 sm:gap-2.5 px-1 py-2.5 ${stepperState}">
          ${stepBtn('staff', -1, 'Decrease', '&minus;')}
          <span class="w-5 text-center font-semibold tabular-nums select-none">${pos.staff}</span>
          ${stepBtn('staff', 1, 'Increase', '+')}
        </div>
        <div class="flex items-center justify-center gap-1.5 sm:gap-2.5 px-1 py-2.5 ${stepperState}">
          ${stepBtn('hours', -1, 'Decrease', '&minus;')}
          <span class="w-5 text-center font-semibold tabular-nums select-none">${pos.hours}</span>
          ${stepBtn('hours', 1, 'Increase', '+')}
        </div>
      </div>
    `;
  }).join('');
}

function togglePosition(index) {
  quoteState.positions[index].checked = !quoteState.positions[index].checked;
  document.getElementById('iq_validationMsg').classList.add('hidden');
  renderQuotePositions();
  recalculateQuote();
}

function updatePositionCount(index, field, delta) {
  const pos = quoteState.positions[index];
  // Automatically check the row if user clicks '+' on an unchecked position
  if (!pos.checked && delta > 0) {
    pos.checked = true;
  }
  const nextVal = pos[field] + delta;
  if (field === 'staff') {
    pos.staff = Math.max(1, Math.min(100, nextVal));
  } else if (field === 'hours') {
    pos.hours = Math.max(2, Math.min(24, nextVal));
  }
  document.getElementById('iq_validationMsg').classList.add('hidden');
  renderQuotePositions();
  recalculateQuote();
}

function toggleMultiDay() {
  const cb = document.getElementById('iq_multiDay');
  const wrap = document.getElementById('iq_daysStepperWrap');
  quoteState.multiDay = cb.checked;
  wrap.classList.toggle('hidden', !quoteState.multiDay);
  recalculateQuote();
}

function adjustDays(delta) {
  quoteState.days = Math.max(2, Math.min(14, quoteState.days + delta));
  document.getElementById('iq_daysValue').textContent = quoteState.days;
  recalculateQuote();
}

function recalculateQuote() {
  const guestsInput = document.getElementById('iq_guests');
  const guests = Math.max(1, parseInt(guestsInput && guestsInput.value ? guestsInput.value : '200', 10) || 200);
  const dayMultiplier = quoteState.multiDay ? quoteState.days : 1;

  let total = 0;
  quoteState.positions.forEach((pos) => {
    if (pos.checked) {
      total += pos.staff * pos.hours * pos.rate * dayMultiplier;
    }
  });

  const costPerGuest = total / guests;

  document.getElementById('iq_totalEstimate').textContent = `$${total.toLocaleString('en-US')}`;
  document.getElementById('iq_costPerGuest').textContent = `$${costPerGuest.toFixed(2)}`;
}

// Open & Close Instant Quote Modal
function openQuoteModal(presetRoleName, presetOccasion) {
  const modal = document.getElementById('instantQuoteModal');
  const badge = document.getElementById('quoteOccasionBadge');

  if (presetRoleName) {
    quoteState.positions.forEach((pos) => {
      if (pos.name.toLowerCase() === presetRoleName.toLowerCase()) {
        pos.checked = true;
      }
    });
    renderQuotePositions();
    recalculateQuote();
  }

  if (presetOccasion) {
    quoteState.occasion = presetOccasion;
    badge.textContent = presetOccasion;
    badge.classList.remove('hidden');
  } else {
    quoteState.occasion = '';
    badge.classList.add('hidden');
  }

  document.getElementById('quoteStep1').classList.remove('hidden');
  document.getElementById('quoteStep2').classList.add('hidden');
  document.getElementById('quoteStep3').classList.add('hidden');
  document.getElementById('iq_validationMsg').classList.add('hidden');

  modal.classList.remove('hidden');
  document.body.style.overflow = 'hidden';
}

function closeQuoteModal() {
  const modal = document.getElementById('instantQuoteModal');
  modal.classList.add('hidden');
  document.body.style.overflow = '';
}

function proceedToQuoteStep2() {
  const selected = quoteState.positions.filter((p) => p.checked);
  if (selected.length === 0) {
    document.getElementById('iq_validationMsg').classList.remove('hidden');
    return;
  }

  const dateInput = document.getElementById('iq_startDate');
  const guestsInput = document.getElementById('iq_guests');
  if (!dateInput.value || !dateInput.checkValidity()) { dateInput.reportValidity(); dateInput.focus(); return; }
  if (!guestsInput.value) guestsInput.value = '200';
  if (!guestsInput.reportValidity()) return;

  const totalText = document.getElementById('iq_totalEstimate').textContent;
  const region = document.getElementById('iq_region').value;
  const guests = guestsInput.value;
  const daysLabel = quoteState.multiDay ? ` · ${quoteState.days} Days` : '';

  document.getElementById('quoteStep2Recap').textContent =
    `Estimated Total: ${totalText} · ${region} · ${guests} Guests${daysLabel}`;

  document.getElementById('quoteStep1').classList.add('hidden');
  document.getElementById('quoteStep2').classList.remove('hidden');
}

function backToQuoteStep1() {
  document.getElementById('quoteStep2').classList.add('hidden');
  document.getElementById('quoteStep1').classList.remove('hidden');
}

async function submitInstantQuoteContact(event) {
  event.preventDefault();
  const form = event.target;
  const data = new FormData(form);
  data.set('start_date', document.getElementById('iq_startDate').value);
  data.set('region', document.getElementById('iq_region').value);
  data.set('guests', document.getElementById('iq_guests').value || '200');
  data.set('days', quoteState.multiDay ? quoteState.days : 1);
  data.set('occasion', quoteState.occasion);
  data.set('positions', JSON.stringify(quoteState.positions.filter((p) => p.checked)
    .map((p) => ({ id: p.id, staff: p.staff, hours: p.hours }))));

  const result = await send(form.action, data, form, form.querySelector('[data-form-error]'));
  if (!result) return;

  document.getElementById('quoteStep3Summary').textContent =
    `Thank you, ${result.name}. We will review your request for ${result.region} (${result.guests} guests) and contact you shortly.`;
  document.getElementById('quoteStep3Ref').textContent = result.reference;
  document.getElementById('quoteStep3Roles').textContent = result.roles.join('\n');
  document.getElementById('quoteStep3Total').textContent = `$${result.total.toLocaleString('en-US')}`;
  document.getElementById('quoteStep3PerGuest').textContent = `$${result.per_guest}/guest`;
  form.reset();

  document.getElementById('quoteStep2').classList.add('hidden');
  document.getElementById('quoteStep3').classList.remove('hidden');
}

// Close modal when clicking backdrop or pressing Escape
window.addEventListener('click', (e) => {
  if (e.target === document.getElementById('instantQuoteModal')) closeQuoteModal();
});

window.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') closeQuoteModal();
});

// Handle Direct Reservation Form Submission (#book)
async function handleBookingSubmit(event) {
  event.preventDefault();
  const form = event.target;
  const confBox = document.getElementById('onPageConfirmation');
  confBox.classList.add('hidden');
  const result = await send(form.action, new FormData(form), form, form.querySelector('[data-form-error]'));
  if (!result) { refreshAvailability(); return; }

  document.getElementById('confName').textContent = result.name;
  document.getElementById('confSummary').textContent =
    `Reservation inquiry recorded for "${result.event_type}" on ${result.event_date}. Our protocol coordinator will contact you shortly.`;
  document.getElementById('confRefCode').textContent = result.reference;
  confBox.classList.remove('hidden');
  confBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  form.reset();
}

// Handle Newsletter Subscription
let feedbackTimer = null;
async function handleNewsletterSubmit(event) {
  event.preventDefault();
  const form = event.target;
  const feedback = document.getElementById('newsletterFeedback');
  clearTimeout(feedbackTimer);
  // The same box shows either the thank-you message or an error.
  feedback.dataset.success = feedback.dataset.success || feedback.textContent.trim();
  const errorEl = document.createElement('p');
  errorEl.className = 'hidden';
  const result = await send(form.action, new FormData(form), form, errorEl);
  if (result) form.reset();
  feedback.textContent = result ? feedback.dataset.success : errorEl.textContent;
  feedback.classList.remove('hidden');
  feedbackTimer = setTimeout(() => feedback.classList.add('hidden'), 6000);
}

// Copy Reference Code to Clipboard using execCommand fallback
function copyReferenceCode(elementId, buttonEl) {
  const text = document.getElementById(elementId).textContent.trim();
  const tempInput = document.createElement('input');
  tempInput.value = text;
  document.body.appendChild(tempInput);
  tempInput.select();
  try {
    document.execCommand('copy');
    const originalText = buttonEl.textContent;
    buttonEl.textContent = 'Copied!';
    setTimeout(() => {
      buttonEl.textContent = originalText;
    }, 2000);
  } catch (err) {
    buttonEl.textContent = text;
  }
  document.body.removeChild(tempInput);
}
  
// ---- Availability calendar (live data from the database) ----
(function () {
  const MONTHS = ['January','February','March','April','May','June','July','August','September','October','November','December'];
  const daysEl = document.getElementById('calDays');
  if (!daysEl) return;
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const startMonth = new Date(today.getFullYear(), today.getMonth(), 1);
  let view = new Date(startMonth), selected = null, timer = null;
  const iso = (y, m, d) => `${y}-${String(m + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
  const nice = (s) => { const [y, m, d] = s.split('-').map(Number); return `${MONTHS[m - 1]} ${d}, ${y}`; };

  function render() {
    const y = view.getFullYear(), m = view.getMonth();
    document.getElementById('calTitle').textContent = `${MONTHS[m]} ${y}`;
    document.getElementById('calPrev').disabled = view <= startMonth;
    const first = new Date(y, m, 1).getDay(), total = new Date(y, m + 1, 0).getDate();
    let html = '<span></span>'.repeat(first);
    for (let d = 1; d <= total; d++) {
      const key = iso(y, m, d), date = new Date(y, m, d);
      const past = date < today, booked = unavailable.includes(key);
      const cls = ['cal-day', past ? 'past' : '', booked && !past ? 'booked' : '', +date === +today ? 'today' : '', key === selected ? 'selected' : ''].join(' ').replace(/\s+/g, ' ').trim();
      html += `<button type="button" class="${cls}" data-date="${key}" ${past ? 'disabled' : ''} aria-label="${nice(key)}${past ? '' : booked ? ', unavailable' : ', available'}">${d}<i></i></button>`;
    }
    daysEl.innerHTML = html;
  }

  function setStatus(text, color) {
    document.getElementById('calStatusText').textContent = text;
    document.getElementById('calStatusDot').style.background = color;
  }

  daysEl.addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-date]');
    if (!btn || btn.disabled) return;
    selected = btn.dataset.date;
    render();
    setStatus(`${nice(selected)} selected. Checking availability…`, '#A9B3C4');
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (unavailable.includes(selected)) {
        setStatus(`${nice(selected)} is already booked. Please choose another date.`, '#C0504D');
      } else {
        setStatus(`${nice(selected)} is available. You can reserve it below.`, '#4C9A6A');
        const f = document.getElementById('op_eventDate');
        if (f) { f.value = selected; f.dispatchEvent(new Event('input', { bubbles: true })); f.dispatchEvent(new Event('change', { bubbles: true })); }
      }
    }, 600);
  });
  document.getElementById('calPrev').addEventListener('click', () => { view = new Date(view.getFullYear(), view.getMonth() - 1, 1); render(); });
  document.getElementById('calNext').addEventListener('click', () => { view = new Date(view.getFullYear(), view.getMonth() + 1, 1); render(); });
  renderCalendar = render;
  render();
})();
  
// ---- Event wiring (no inline handlers, so the Content Security Policy can stay strict) ----
document.addEventListener('click', (e) => {
  const quoteTrigger = e.target.closest('[data-quote]');
  if (quoteTrigger) { openQuoteModal(quoteTrigger.dataset.role, quoteTrigger.dataset.occasion); return; }
  const el = e.target.closest('[data-action]');
  if (!el) return;
  const actions = {
    menu: toggleMobileMenu,
    'menu-quote': () => { toggleMobileMenu(); openQuoteModal(); },
    close: closeQuoteModal,
    step1: backToQuoteStep1,
    step2: proceedToQuoteStep2,
    copy: () => copyReferenceCode(el.dataset.target, el),
    days: () => adjustDays(Number(el.dataset.delta)),
    count: () => updatePositionCount(Number(el.dataset.index), el.dataset.field, Number(el.dataset.delta)),
    toggle: () => togglePosition(Number(el.dataset.index))
  };
  if (actions[el.dataset.action]) actions[el.dataset.action]();
});
document.getElementById('quotePositionsList').addEventListener('change', (e) => {
  if (e.target.dataset.toggle !== undefined) togglePosition(Number(e.target.dataset.toggle));
});
document.getElementById('iq_region').addEventListener('change', recalculateQuote);
document.getElementById('iq_guests').addEventListener('input', recalculateQuote);
document.getElementById('iq_multiDay').addEventListener('change', toggleMultiDay);
document.getElementById('onPageBookingForm').addEventListener('submit', handleBookingSubmit);
document.getElementById('newsletterForm').addEventListener('submit', handleNewsletterSubmit);
document.getElementById('quoteForm').addEventListener('submit', submitInstantQuoteContact);

// Broken images: show the placeholder (photos) or the partner's name (logos).
function imageFailed(img) {
  if (img.dataset.fallback) { const url = img.dataset.fallback; delete img.dataset.fallback; img.src = url; }
  else if (img.dataset.logo !== undefined) { img.style.display = 'none'; img.nextElementSibling.classList.remove('hidden'); }
}
document.querySelectorAll('img[data-fallback], img[data-logo]').forEach((img) => {
  img.addEventListener('error', () => imageFailed(img));
  if (img.complete && img.naturalWidth === 0 && img.loading !== 'lazy') imageFailed(img);
});
