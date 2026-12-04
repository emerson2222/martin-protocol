import { escapeHtml, readJson, send } from './utilities.js';

let initialized = false;
const quoteState = {
  multiDay: false,
  days: 2,
  occasion: '',
  positions: []
};

function renderQuotePositions() {
  const container = document.getElementById('quotePositionsList');
  if (!container) return;

  container.innerHTML = quoteState.positions.map((position, index) => {
    const activeText = position.checked ? 'text-obsidian font-medium' : 'text-obsidian/80 font-medium';
    const stepperState = position.checked ? 'text-obsidian' : 'text-obsidian/30';
    const tooltipMarkup = position.tooltip ? `
      <span class="relative group inline-flex items-center ml-1.5">
        <span class="w-4 h-4 rounded-full bg-sand/80 text-taupe text-[11px] font-bold inline-flex items-center justify-center cursor-help">?</span>
        <span class="invisible opacity-0 group-hover:visible group-hover:opacity-100 transition-opacity absolute left-1/2 -translate-x-1/2 bottom-full mb-2 w-56 rounded-md bg-espresso text-ivory font-sans font-medium leading-snug p-2.5 shadow-lg z-30 pointer-events-none text-[14px]">
          ${escapeHtml(position.tooltip)}
        </span>
      </span>
    ` : '';
    const stepButton = (field, delta, label, glyph) => `
          <button type="button" data-action="count" data-index="${index}" data-field="${field}" data-delta="${delta}" aria-label="${label} ${escapeHtml(position.name)} ${field}"
            class="w-7 h-7 rounded-[6px] bg-obsidian/[0.06] hover:bg-obsidian/10 flex items-center justify-center text-[15px] font-medium leading-none cursor-pointer transition-colors">${glyph}</button>`;

    return `
      <div class="grid grid-cols-[40fr_30fr_30fr] sm:grid-cols-[35fr_30fr_35fr] divide-x divide-obsidian/10 items-stretch font-sans text-[15.5px]">
        <div class="flex items-center gap-2.5 px-3 sm:px-4 py-3">
          <input type="checkbox" ${position.checked ? 'checked' : ''} data-toggle="${index}" aria-label="Select ${escapeHtml(position.name)}"
            class="w-[18px] h-[18px] rounded-[4px] border-sand accent-espresso cursor-pointer shrink-0" />
          <span data-action="toggle" data-index="${index}" class="${activeText} cursor-pointer select-none leading-snug">${escapeHtml(position.name)}</span>
          ${tooltipMarkup}
        </div>
        <div class="flex items-center justify-center gap-1.5 sm:gap-2.5 px-1 py-2.5 ${stepperState}">
          ${stepButton('staff', -1, 'Decrease', '&minus;')}
          <span class="w-5 text-center font-semibold tabular-nums select-none">${position.staff}</span>
          ${stepButton('staff', 1, 'Increase', '+')}
        </div>
        <div class="flex items-center justify-center gap-1.5 sm:gap-2.5 px-1 py-2.5 ${stepperState}">
          ${stepButton('hours', -1, 'Decrease', '&minus;')}
          <span class="w-5 text-center font-semibold tabular-nums select-none">${position.hours}</span>
          ${stepButton('hours', 1, 'Increase', '+')}
        </div>
      </div>
    `;
  }).join('');
}

function recalculateQuote() {
  const guestsInput = document.getElementById('iq_guests');
  const guests = Math.max(1, parseInt(guestsInput?.value || '200', 10) || 200);
  const dayMultiplier = quoteState.multiDay ? quoteState.days : 1;
  const total = quoteState.positions.reduce((sum, position) => (
    position.checked ? sum + position.staff * position.hours * position.rate * dayMultiplier : sum
  ), 0);
  const totalElement = document.getElementById('iq_totalEstimate');
  const perGuestElement = document.getElementById('iq_costPerGuest');
  if (totalElement) totalElement.textContent = `$${total.toLocaleString('en-US')}`;
  if (perGuestElement) perGuestElement.textContent = `$${(total / guests).toFixed(2)}`;
}

function togglePosition(index) {
  const position = quoteState.positions[index];
  if (!position) return;
  position.checked = !position.checked;
  document.getElementById('iq_validationMsg')?.classList.add('hidden');
  renderQuotePositions();
  recalculateQuote();
}

function updatePositionCount(index, field, delta) {
  const position = quoteState.positions[index];
  if (!position || !['staff', 'hours'].includes(field)) return;
  if (!position.checked && delta > 0) position.checked = true;
  const nextValue = position[field] + delta;
  position[field] = field === 'staff'
    ? Math.max(1, Math.min(100, nextValue))
    : Math.max(2, Math.min(24, nextValue));
  document.getElementById('iq_validationMsg')?.classList.add('hidden');
  renderQuotePositions();
  recalculateQuote();
}

function toggleMultiDay() {
  const checkbox = document.getElementById('iq_multiDay');
  const wrapper = document.getElementById('iq_daysStepperWrap');
  if (!checkbox || !wrapper) return;
  quoteState.multiDay = checkbox.checked;
  wrapper.classList.toggle('hidden', !quoteState.multiDay);
  recalculateQuote();
}

function adjustDays(delta) {
  quoteState.days = Math.max(2, Math.min(14, quoteState.days + delta));
  const daysValue = document.getElementById('iq_daysValue');
  if (daysValue) daysValue.textContent = quoteState.days;
  recalculateQuote();
}

export function openQuoteModal(presetRoleId, presetOccasion) {
  const modal = document.getElementById('instantQuoteModal');
  const badge = document.getElementById('quoteOccasionBadge');
  if (!modal || !badge) return;

  if (presetRoleId !== undefined && presetRoleId !== null && presetRoleId !== '') {
    const roleId = Number(presetRoleId);
    if (Number.isSafeInteger(roleId) && roleId > 0) {
      const position = quoteState.positions.find((candidate) => Number(candidate.id) === roleId);
      if (position) {
        position.checked = true;
        renderQuotePositions();
        recalculateQuote();
      }
    }
  }

  quoteState.occasion = presetOccasion || '';
  badge.textContent = quoteState.occasion;
  badge.classList.toggle('hidden', !quoteState.occasion);
  document.getElementById('quoteStep1')?.classList.remove('hidden');
  document.getElementById('quoteStep2')?.classList.add('hidden');
  document.getElementById('quoteStep3')?.classList.add('hidden');
  document.getElementById('iq_validationMsg')?.classList.add('hidden');
  modal.classList.remove('hidden');
  document.body.style.overflow = 'hidden';
}

function closeQuoteModal() {
  document.getElementById('instantQuoteModal')?.classList.add('hidden');
  document.body.style.overflow = '';
}

function proceedToQuoteStep2() {
  const selectedPositions = quoteState.positions.filter((position) => position.checked);
  if (!selectedPositions.length) {
    document.getElementById('iq_validationMsg')?.classList.remove('hidden');
    return;
  }

  const dateInput = document.getElementById('iq_startDate');
  const guestsInput = document.getElementById('iq_guests');
  if (!dateInput?.value || !dateInput.checkValidity()) {
    dateInput?.reportValidity();
    dateInput?.focus();
    return;
  }
  if (!guestsInput.value) guestsInput.value = '200';
  if (!guestsInput.reportValidity()) return;

  const totalText = document.getElementById('iq_totalEstimate')?.textContent || '$0';
  const region = document.getElementById('iq_region')?.value || '';
  const daysLabel = quoteState.multiDay ? ` · ${quoteState.days} Days` : '';
  const recap = document.getElementById('quoteStep2Recap');
  if (recap) recap.textContent = `Estimated Total: ${totalText} · ${region} · ${guestsInput.value} Guests${daysLabel}`;
  document.getElementById('quoteStep1')?.classList.add('hidden');
  document.getElementById('quoteStep2')?.classList.remove('hidden');
}

function backToQuoteStep1() {
  document.getElementById('quoteStep2')?.classList.add('hidden');
  document.getElementById('quoteStep1')?.classList.remove('hidden');
}

async function submitInstantQuoteContact(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  data.set('start_date', document.getElementById('iq_startDate')?.value || '');
  data.set('region', document.getElementById('iq_region')?.value || '');
  data.set('guests', document.getElementById('iq_guests')?.value || '200');
  data.set('days', quoteState.multiDay ? quoteState.days : 1);
  data.set('occasion', quoteState.occasion);
  data.set('positions', JSON.stringify(quoteState.positions.filter((position) => position.checked)
    .map((position) => ({ id: position.id, staff: position.staff, hours: position.hours }))));

  const result = await send(form.action, data, form, form.querySelector('[data-form-error]'));
  if (!result) return;

  const summary = document.getElementById('quoteStep3Summary');
  const reference = document.getElementById('quoteStep3Ref');
  const roles = document.getElementById('quoteStep3Roles');
  const total = document.getElementById('quoteStep3Total');
  const perGuest = document.getElementById('quoteStep3PerGuest');
  if (summary) summary.textContent = `Thank you, ${result.name}. We will review your request for ${result.region} (${result.guests} guests) and contact you shortly.`;
  if (reference) reference.textContent = result.reference || '';
  if (roles) roles.textContent = Array.isArray(result.roles) ? result.roles.join('\n') : '';
  if (total) total.textContent = `$${Number(result.total || 0).toLocaleString('en-US')}`;
  if (perGuest) perGuest.textContent = `$${result.per_guest ?? '0.00'}/guest`;
  form.reset();
  document.getElementById('quoteStep2')?.classList.add('hidden');
  document.getElementById('quoteStep3')?.classList.remove('hidden');
}

export function initQuote() {
  if (initialized) return;
  initialized = true;

  const modal = document.getElementById('instantQuoteModal');
  const positionsList = document.getElementById('quotePositionsList');
  const positions = readJson('quote-roles', []);
  quoteState.positions = Array.isArray(positions) ? positions : [];

  const dateInput = document.getElementById('iq_startDate');
  if (dateInput) {
    const now = new Date();
    dateInput.min = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
  }

  if (positionsList) {
    renderQuotePositions();
    positionsList.addEventListener('change', (event) => {
      if (event.target.dataset.toggle !== undefined) togglePosition(Number(event.target.dataset.toggle));
    });
  }
  recalculateQuote();

  const stepIds = ['quoteStep1', 'quoteStep2', 'quoteStep3'];
  const stepElements = stepIds.map((id) => document.getElementById(id)).filter(Boolean);
  const labels = document.querySelectorAll('#quoteStepIndicator [data-step]');
  if (stepElements.length && labels.length) {
    const syncStepIndicator = () => {
      const current = stepIds.findIndex((id) => !document.getElementById(id)?.classList.contains('hidden'));
      labels.forEach((label, index) => {
        label.classList.toggle('text-obsidian', index === current);
        label.classList.toggle('text-obsidian/25', index !== current);
      });
    };
    stepElements.forEach((element) => new MutationObserver(syncStepIndicator).observe(element, {
      attributes: true,
      attributeFilter: ['class']
    }));
    syncStepIndicator();
  }

  document.addEventListener('click', (event) => {
    const trigger = event.target.closest('[data-quote]');
    if (trigger) {
      openQuoteModal(trigger.dataset.roleId, trigger.dataset.occasion);
      return;
    }
    const actionElement = event.target.closest('[data-action]');
    if (!actionElement) return;
    const delta = Number(actionElement.dataset.delta);
    const action = actionElement.dataset.action;
    if (action === 'close') closeQuoteModal();
    else if (action === 'step1') backToQuoteStep1();
    else if (action === 'step2') proceedToQuoteStep2();
    else if (action === 'days') adjustDays(delta);
    else if (action === 'count') updatePositionCount(Number(actionElement.dataset.index), actionElement.dataset.field, delta);
    else if (action === 'toggle') togglePosition(Number(actionElement.dataset.index));
  });

  if (modal) {
    window.addEventListener('click', (event) => {
      if (event.target === modal) closeQuoteModal();
    });
    window.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && !modal.classList.contains('hidden')) closeQuoteModal();
    });
  }

  document.getElementById('iq_region')?.addEventListener('change', recalculateQuote);
  document.getElementById('iq_guests')?.addEventListener('input', recalculateQuote);
  document.getElementById('iq_multiDay')?.addEventListener('change', toggleMultiDay);
  document.getElementById('quoteForm')?.addEventListener('submit', submitInstantQuoteContact);

  if (window.location.hash === '#quote') openQuoteModal();
}
