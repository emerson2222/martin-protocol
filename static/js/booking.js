import { refreshAvailability } from './calendar.js';
import { send } from './utilities.js';

let initialized = false;

export function initBooking() {
  if (initialized) return;
  initialized = true;

  const form = document.getElementById('onPageBookingForm');
  if (!form) return;

  const dateInput = document.getElementById('op_eventDate');
  const serviceSelect = form.elements.service_requested;
  const notesField = form.elements.notes;
  const updateOtherMessageRequirement = () => {
    if (notesField) notesField.required = serviceSelect?.value === 'other';
  };
  serviceSelect?.addEventListener('change', updateOtherMessageRequirement);
  updateOtherMessageRequirement();
  if (dateInput) {
    const now = new Date();
    dateInput.min = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
  }

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const confirmation = document.getElementById('onPageConfirmation');
    confirmation?.classList.add('hidden');

    const result = await send(form.action, new FormData(form), form, form.querySelector('[data-form-error]'));
    if (!result) {
      await refreshAvailability();
      return;
    }

    const name = document.getElementById('confName');
    const summary = document.getElementById('confSummary');
    const reference = document.getElementById('confRefCode');
    if (name) name.textContent = result.name || '';
    if (summary) {
      summary.textContent = `Reservation inquiry recorded for "${result.service_requested || 'your service'}" on ${result.event_date || 'your selected date'}. Our protocol coordinator will contact you shortly.`;
    }
    if (reference) reference.textContent = result.reference || '';
    confirmation?.classList.remove('hidden');
    confirmation?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    form.reset();
    updateOtherMessageRequirement();
  });
}
