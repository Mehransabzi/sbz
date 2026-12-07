(() => {
  const currentTarget = (target) => !target || target.toLowerCase() === '_self';
  const baseTarget = () => document.querySelector('base[target]')?.target;
  let navigation;
  let navigationTimer;
  let revealTimer;

  function element(tag, className) {
    const node = document.createElement(tag);
    node.className = className;
    return node;
  }

  function skeleton(mode) {
    const grid = element('div', 'sl-skeleton sl-skeleton--' + mode);
    grid.setAttribute('aria-hidden', 'true');
    for (let index = 0; index < 6; index++) {
      const block = element('div', 'sl-placeholder');
      block.append(element('span', 'sl-picture'), element('span', 'sl-line'), element('span', 'sl-line sl-line--short'));
      grid.append(block);
    }
    return grid;
  }

  function label(message) {
    const status = element('p', 'sl-label');
    status.setAttribute('role', 'status');
    status.textContent = message;
    return status;
  }

  function fade(node) {
    node.classList.add('sl-done');
    node.setAttribute('aria-hidden', 'true');
    setTimeout(() => node.remove(), 170);
  }

  function clearNavigation(immediate = false) {
    clearTimeout(navigationTimer);
    clearTimeout(revealTimer);
    if (navigation) {
      if (immediate) navigation.remove();
      else fade(navigation);
    }
    navigation = null;
  }

  function navigate(destination) {
    let url;
    try { url = new URL(destination, location.href); } catch { return; }
    if (url.origin !== location.origin || !/^https?:$/.test(url.protocol)) return;

    clearNavigation(true);
    const mode = /\/catalog\/?$/.test(url.pathname) ? 'cards'
      : /\/panel\/products\/?$/.test(url.pathname) ? 'rows' : '';
    navigation = element('div', 'sl-navigation');
    const panel = element('div', mode ? 'sl-panel sl-panel--list' : 'sl-panel');
    const status = label(mode ? 'در حال بارگذاری کالاها…' : 'در حال بارگذاری صفحه…');
    if (mode) panel.append(status, skeleton(mode));
    else panel.append(element('span', 'sl-spinner'), status);
    navigation.append(element('div', 'sl-progress'), panel);
    document.body.append(navigation);
    revealTimer = setTimeout(() => navigation?.classList.add('sl-visible'), 130);
    navigationTimer = setTimeout(() => clearNavigation(), 15000);
  }

  function list(region, mode) {
    if (!region) return () => {};
    region.querySelector(':scope > .sl-inline')?.remove();
    const overlay = element('div', 'sl-inline');
    overlay.setAttribute('aria-hidden', 'true');
    overlay.append(skeleton(mode));
    region.setAttribute('aria-busy', 'true');
    region.classList.add('sl-region');
    region.append(overlay);
    const timer = setTimeout(() => overlay.classList.add('sl-visible'), 130);
    return () => {
      clearTimeout(timer);
      if (region.querySelector(':scope > .sl-inline') === overlay) region.removeAttribute('aria-busy');
      if (overlay.classList.contains('sl-visible')) fade(overlay);
      else overlay.remove();
    };
  }

  window.sabziLoading = { list, navigate };

  window.addEventListener('click', (event) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest?.('a[href]');
    if (!link || link.hasAttribute('download') || !currentTarget(link.target || baseTarget())) return;
    const href = link.getAttribute('href')?.trim();
    if (!href) return;
    let url;
    try { url = new URL(link.href, location.href); } catch { return; }
    if (href.includes('#') && url.pathname === location.pathname && url.search === location.search) return;
    if (/\/orders\/[^/]+\/invoice\/?$/.test(url.pathname)) return;
    navigate(url);
  });

  window.addEventListener('submit', (event) => {
    if (event.defaultPrevented) return;
    const form = event.target;
    const submitter = event.submitter;
    const method = submitter?.getAttribute('formmethod') || form.method;
    const target = submitter?.getAttribute('formtarget') ?? (form.target || baseTarget());
    if (method === 'dialog' || !currentTarget(target)) return;
    navigate(submitter?.getAttribute('formaction') || form.action || location.href);
  });

  window.addEventListener('pageswap', (event) => {
    const transition = event.viewTransition;
    if (!transition) return;
    transition.ready.catch(() => {});
    if (!navigation?.classList.contains('sl-visible')) transition.skipTransition();
  });
  window.addEventListener('pagereveal', (event) => {
    event.viewTransition?.ready.catch(() => {});
  });
  window.addEventListener('pagehide', () => {
    clearTimeout(navigationTimer);
    clearTimeout(revealTimer);
  });
  window.addEventListener('pageshow', (event) => {
    if (event.persisted) clearNavigation(true);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') clearNavigation();
  });
})();
