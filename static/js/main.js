import { initBooking } from './booking.js';
import { initCalendar } from './calendar.js';
import { initNavigation } from './navigation.js';
import { initNewsletter } from './newsletter.js';
import { initQuote, openQuoteModal } from './quote.js';
import { initUtilities } from './utilities.js';

let initialized = false;

function initializeMartinProtocol() {
  if (initialized) return;
  initialized = true;

  initUtilities();
  initNavigation(openQuoteModal);
  initQuote();
  initCalendar();
  initBooking();
  initNewsletter();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initializeMartinProtocol, { once: true });
} else {
  initializeMartinProtocol();
}
