(() => {
  const sidebar = document.querySelector('[data-sidebar]');
  const backdrop = document.querySelector('[data-sidebar-backdrop]');
  const mobileToggle = document.querySelector('[data-sidebar-toggle]');
  const collapseToggle = document.querySelector('[data-sidebar-collapse]');
  const collapseIcon = document.querySelector('[data-collapse-icon]');
  const profileToggles = [...document.querySelectorAll('[data-profile-toggle]')];
  const profileMenu = document.querySelector('[data-profile-menu]');
  const sidebarStorageKey = 'martin-portal-sidebar-collapsed';

  const setMobileSidebar = (open) => {
    if (!sidebar || !backdrop) return;
    sidebar.classList.toggle('is-open', open);
    backdrop.classList.toggle('hidden', !open);
    mobileToggle?.setAttribute('aria-expanded', String(open));
    mobileToggle?.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
  };

  const setSidebarCollapsed = (collapsed, persist = true) => {
    if (!sidebar || !collapseToggle) return;
    sidebar.classList.toggle('is-collapsed', collapsed);
    collapseToggle.setAttribute('aria-expanded', String(!collapsed));
    collapseToggle.setAttribute('aria-label', collapsed ? 'Expand sidebar' : 'Collapse sidebar');
    collapseToggle.title = collapsed ? 'Expand sidebar' : 'Collapse sidebar';
    collapseIcon?.classList.toggle('is-flipped', collapsed);
    if (persist) {
      try {
        localStorage.setItem(sidebarStorageKey, collapsed ? 'true' : 'false');
      } catch (_) {
        // The sidebar remains usable if storage is unavailable.
      }
    }
  };

  const closeProfileMenu = () => {
    if (!profileMenu) return;
    profileMenu.classList.add('hidden');
    profileToggles.forEach((toggle) => toggle.setAttribute('aria-expanded', 'false'));
  };

  mobileToggle?.addEventListener('click', () => {
    setMobileSidebar(!sidebar?.classList.contains('is-open'));
  });
  backdrop?.addEventListener('click', () => setMobileSidebar(false));
  sidebar?.querySelectorAll('nav a').forEach((link) => link.addEventListener('click', () => setMobileSidebar(false)));

  collapseToggle?.addEventListener('click', () => {
    setSidebarCollapsed(!sidebar?.classList.contains('is-collapsed'));
  });
  try {
    setSidebarCollapsed(localStorage.getItem(sidebarStorageKey) === 'true', false);
  } catch (_) {
    setSidebarCollapsed(false, false);
  }

  profileToggles.forEach((toggle) => {
    toggle.addEventListener('click', () => {
      const shouldOpen = profileMenu?.classList.contains('hidden');
      if (shouldOpen) {
        profileMenu.classList.remove('hidden');
        profileToggles.forEach((item) => item.setAttribute('aria-expanded', 'true'));
      } else {
        closeProfileMenu();
      }
    });
  });

  document.addEventListener('click', (event) => {
    const clickedToggle = profileToggles.some((toggle) => toggle.contains(event.target));
    if (profileMenu && !profileMenu.contains(event.target) && !clickedToggle) closeProfileMenu();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      setMobileSidebar(false);
      closeProfileMenu();
      const modalRoot = document.querySelector('#portal-modal-root');
      if (modalRoot) modalRoot.replaceChildren();
    }
  });
  document.addEventListener('click', (event) => {
    const closeButton = event.target.closest('[data-delete-close]');
    const backdropClick = event.target.matches('[data-delete-modal-backdrop]');
    if (closeButton || backdropClick) {
      document.querySelector('#portal-modal-root')?.replaceChildren();
    }
  });
  document.body.addEventListener('portalRecordDeleted', (event) => {
    const detail = event.detail || {};
    const id = detail.id || detail.value?.id;
    const message = detail.message || detail.value?.message || 'Record deleted.';
    if (id) document.getElementById(id)?.remove();
    const region = document.querySelector('#portal-toast-region');
    if (!region) return;
    const toast = document.createElement('div');
    toast.className = 'pointer-events-auto rounded-lg border border-emerald-200 bg-white px-4 py-3 text-[13px] font-semibold text-emerald-800 shadow-lg';
    toast.setAttribute('role', 'status');
    toast.textContent = message;
    region.append(toast);
    window.setTimeout(() => toast.remove(), 4500);
  });
  document.querySelectorAll('form[data-submit-once]').forEach((form) => {
    form.addEventListener('submit', (event) => {
      if (form.dataset.submitting === 'true') {
        event.preventDefault();
        return;
      }
      form.dataset.submitting = 'true';
      const button = form.querySelector('button[type="submit"], input[type="submit"]');
      if (button) {
        button.disabled = true;
        if (button.tagName === 'BUTTON') button.textContent = 'Saving…';
      }
    });
  });
  window.addEventListener('resize', () => {
    if (window.innerWidth >= 1024) setMobileSidebar(false);
  });
})();
