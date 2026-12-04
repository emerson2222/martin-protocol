// Shared, page-safe utilities for the Django-rendered frontend.
let initialized = false;

export function readJson(id, fallback = null) {
  const node = document.getElementById(id);
  if (!node) return fallback;
  try {
    return JSON.parse(node.textContent);
  } catch (error) {
    console.error(`Unable to read JSON data from #${id}.`, error);
    return fallback;
  }
}

export function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[character]);
}

function getCsrfToken(form) {
  return form.querySelector('input[name="csrfmiddlewaretoken"]')?.value
    || document.querySelector('input[name="csrfmiddlewaretoken"]')?.value
    || '';
}

function formatValidationErrors(errors) {
  if (!errors || typeof errors !== 'object') return '';
  return Object.entries(errors).map(([field, messages]) => {
    const list = Array.isArray(messages) ? messages : [String(messages)];
    const label = field === '__all__' || field === 'website_url'
      ? ''
      : `${field.replace(/_/g, ' ').replace(/^./, (character) => character.toUpperCase())}: `;
    return label + list.join(' ');
  }).join(' ');
}

// Send a form to Django. Success is reported only after a valid JSON success response.
export async function send(url, data, form, errorElement) {
  const button = form.querySelector('button[type="submit"]');
  if (button?.disabled) return null;
  if (button) button.disabled = true;
  errorElement?.classList.add('hidden');

  let message = '';
  try {
    const response = await fetch(url, {
      method: 'POST',
      body: data,
      credentials: 'same-origin',
      headers: { 'X-CSRFToken': getCsrfToken(form) }
    });
    let result;
    try {
      result = await response.json();
    } catch (error) {
      throw new Error('The server returned an unreadable response.');
    }

    if (response.ok && result && result.ok) return result;
    message = formatValidationErrors(result?.errors)
      || result?.error
      || 'We could not process your request. Please check your details and try again.';
  } catch (error) {
    message = 'We could not send your request. Please refresh the page and try again, or contact us directly.';
  } finally {
    if (button) button.disabled = false;
  }

  if (errorElement) {
    errorElement.textContent = message;
    errorElement.classList.remove('hidden');
  }
  return null;
}

function copyReferenceCode(elementId, button) {
  const source = document.getElementById(elementId);
  if (!source || !button) return;
  const text = source.textContent.trim();
  const originalText = button.textContent;
  const temporaryInput = document.createElement('input');
  temporaryInput.value = text;
  temporaryInput.setAttribute('readonly', '');
  temporaryInput.style.position = 'fixed';
  temporaryInput.style.opacity = '0';
  document.body.appendChild(temporaryInput);
  temporaryInput.select();

  let copied = false;
  try {
    copied = document.execCommand('copy');
  } catch (error) {
    copied = false;
  }
  temporaryInput.remove();

  if (copied) {
    button.textContent = 'Copied!';
    window.setTimeout(() => { button.textContent = originalText; }, 2000);
  } else {
    button.textContent = text || originalText;
  }
}

function handleImageFailure(image) {
  if (image.dataset.fallback) {
    const fallback = image.dataset.fallback;
    delete image.dataset.fallback;
    image.src = fallback;
  } else if (image.dataset.logo !== undefined) {
    image.style.display = 'none';
    image.nextElementSibling?.classList.remove('hidden');
  }
}

export function initUtilities() {
  if (initialized) return;
  initialized = true;

  document.addEventListener('click', (event) => {
    const button = event.target.closest('[data-action="copy"]');
    if (button) copyReferenceCode(button.dataset.target, button);
  });

  document.querySelectorAll('img[data-fallback], img[data-logo]').forEach((image) => {
    image.addEventListener('error', () => handleImageFailure(image));
    if (image.complete && image.naturalWidth === 0 && image.loading !== 'lazy') {
      handleImageFailure(image);
    }
  });
}
