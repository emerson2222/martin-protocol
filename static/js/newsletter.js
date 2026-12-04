import { send } from './utilities.js';

let initialized = false;
let feedbackTimer = null;

export function initNewsletter() {
  if (initialized) return;
  initialized = true;

  const form = document.getElementById('newsletterForm');
  const feedback = document.getElementById('newsletterFeedback');
  if (!form || !feedback) return;

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    window.clearTimeout(feedbackTimer);
    // The same element shows either the thank-you message or a request error.
    feedback.dataset.success = feedback.dataset.success || feedback.textContent.trim();
    const errorElement = document.createElement('p');
    errorElement.className = 'hidden';
    const result = await send(form.action, new FormData(form), form, errorElement);
    if (result) form.reset();
    feedback.textContent = result ? feedback.dataset.success : (errorElement.textContent || 'We could not subscribe you. Please try again.');
    feedback.classList.remove('hidden');
    feedbackTimer = window.setTimeout(() => feedback.classList.add('hidden'), 6000);
  });
}
