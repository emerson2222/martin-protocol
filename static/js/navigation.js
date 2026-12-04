let initialized = false;

export function initNavigation(onBuildQuote = () => {}) {
  if (initialized) return;
  initialized = true;

  document.querySelectorAll('.mega-group').forEach((group) => {
    group.addEventListener('click', (event) => {
      if (event.target.closest('.mega-panel button, .mega-panel a')) {
        group.classList.add('is-closed');
        document.activeElement?.blur();
      }
    });
    group.addEventListener('mouseleave', () => group.classList.remove('is-closed'));
  });

  const header = document.getElementById('siteHeader');
  const hero = document.getElementById('hero');
  if (header && hero) {
    const updateDivider = () => {
      const passed = hero.getBoundingClientRect().bottom <= header.offsetHeight;
      header.classList.toggle('is-scrolled', passed);
    };
    window.addEventListener('scroll', updateDivider, { passive: true });
    window.addEventListener('resize', updateDivider);
    updateDivider();
  }

  const menu = document.getElementById('mobileMenu');
  const menuButton = document.getElementById('mobileMenuBtn');
  const openIcon = document.getElementById('menuIconOpen');
  const closeIcon = document.getElementById('menuIconClose');
  const toggleMenu = () => {
    if (!menu || !header || !openIcon || !closeIcon) return;
    const opening = menu.classList.contains('hidden');
    menu.classList.toggle('hidden', !opening);
    openIcon.classList.toggle('hidden', opening);
    closeIcon.classList.toggle('hidden', !opening);
    header.classList.toggle('menu-open', opening);
  };

  document.addEventListener('click', (event) => {
    const action = event.target.closest('[data-action]');
    if (action?.dataset.action === 'menu') {
      toggleMenu();
      return;
    }
    if (action?.dataset.action === 'menu-quote') {
      toggleMenu();
      onBuildQuote();
      return;
    }
    if (!menu || menu.classList.contains('hidden')) return;
    if (menu.contains(event.target) || menuButton?.contains(event.target)) return;
    toggleMenu();
  });
}
