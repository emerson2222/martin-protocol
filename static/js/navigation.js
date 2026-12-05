let initialized = false;

export function initNavigation(onBuildQuote = () => {}) {
  if (initialized) return;
  initialized = true;

  document.querySelectorAll('.mega-group').forEach((group) => {
    group.addEventListener('click', (event) => {
      const toggle = event.target.closest('.mega-toggle');
      if (toggle) {
        const opening = !group.classList.contains('is-open');
        group.classList.remove('is-closed');
        document.querySelectorAll('.mega-group.is-open').forEach((openGroup) => {
          openGroup.classList.remove('is-open');
          openGroup.querySelector('.mega-toggle')?.setAttribute('aria-expanded', 'false');
        });
        group.classList.toggle('is-open', opening);
        group.classList.toggle('is-closed', !opening);
        toggle.setAttribute('aria-expanded', String(opening));
        return;
      }
      if (event.target.closest('.mega-panel button, .mega-panel a')) {
        group.classList.remove('is-open');
        group.classList.add('is-closed');
        group.querySelector('.mega-toggle')?.setAttribute('aria-expanded', 'false');
      }
    });
    group.addEventListener('mouseleave', () => {
      group.classList.remove('is-open');
      group.querySelector('.mega-toggle')?.setAttribute('aria-expanded', 'false');
    });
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
    menuButton?.setAttribute('aria-expanded', String(opening));
  };

  document.addEventListener('click', (event) => {
    if (!event.target.closest('.mega-group')) {
      document.querySelectorAll('.mega-group.is-open').forEach((group) => {
        group.classList.remove('is-open');
        group.querySelector('.mega-toggle')?.setAttribute('aria-expanded', 'false');
      });
    }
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
    if (event.target.closest('#mobileMenu [data-quote]')) {
      if (menu && !menu.classList.contains('hidden')) toggleMenu();
      return;
    }
    if (!menu || menu.classList.contains('hidden')) return;
    if (menu.contains(event.target) || menuButton?.contains(event.target)) return;
    toggleMenu();
  });

  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    const openGroup = document.querySelector('.mega-group.is-open');
    if (openGroup) {
      openGroup.classList.remove('is-open');
      openGroup.classList.add('is-closed');
      openGroup.querySelector('.mega-toggle')?.setAttribute('aria-expanded', 'false');
      openGroup.querySelector('.mega-toggle')?.focus();
    }
    if (menu && !menu.classList.contains('hidden')) toggleMenu();
  });
}
