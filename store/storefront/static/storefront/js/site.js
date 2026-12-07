(() => {
  'use strict';

  function forEachFrame(nodes, visit) {
    let index = 0;
    function run() {
      const deadline = performance.now() + 8;
      do {
        if (index >= nodes.length) return;
        visit(nodes[index], index);
        index += 1;
      } while (performance.now() < deadline);
      if (index < nodes.length) requestAnimationFrame(run);
    }
    if (nodes.length) run();
  }

  if (document.body.dataset.publicPrefetch === 'true') {
    const prefetched = new Set();
    function prefetch(event) {
      const link = event.target.closest('a[href]');
      const connection = navigator.connection;
      if (!link || link.target || link.hasAttribute('download') || connection?.saveData
          || /(^|-)2g$/.test(connection?.effectiveType || '') || prefetched.size >= 3) return;
      const url = new URL(link.href);
      if (url.origin !== location.origin || url.search || url.hash || url.pathname === location.pathname
          || !/^(?:\/|\/catalog\/|\/products\/[0-9]+\/)$/.test(url.pathname)
          || prefetched.has(url.href)) return;
      prefetched.add(url.href);
      const hint = document.createElement('link');
      hint.rel = 'prefetch';
      hint.href = url.href;
      document.head.append(hint);
    }
    document.addEventListener('pointerover', prefetch, { passive: true });
    document.addEventListener('focusin', prefetch);
  }

  const navigation = document.querySelector('#main-nav');
  const mobileNavSlot = document.querySelector('[data-mobile-navigation]');
  const headerActions = document.querySelector('.header-actions');
  const mobileNavigation = window.matchMedia('(max-width:760px)');

  if (navigation && mobileNavSlot && headerActions) {
    function placeNavigation() {
      const focused = document.activeElement;
      if (mobileNavigation.matches) {
        mobileNavSlot.append(navigation);
      } else {
        headerActions.before(navigation);
      }
      if (navigation.contains(focused)) focused.focus({ preventScroll: true });
    }
    placeNavigation();
    mobileNavigation.addEventListener('change', placeNavigation);
  }
  let pricesHidden = document.body.dataset.pricesHidden === 'true';
  const checkoutPriceNotice = document.querySelector('#checkout-price-notice');
  const CART_KEY = 'sabzi-store-cart-v1';
  const digits = new Intl.NumberFormat('fa-IR');
  const priceFormat = new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 0, useGrouping: true });
  const revealItems = document.querySelectorAll('[data-reveal]');
  if ('IntersectionObserver' in window && revealItems.length) {
    document.documentElement.classList.add('motion-ready');
    const revealObserver = new IntersectionObserver((entries, observer) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12 });
    forEachFrame(revealItems, (item, index) => {
      item.style.setProperty('--reveal-delay', `${Math.min(index % 5, 4) * 65}ms`);
      revealObserver.observe(item);
    });
  }
  const safeReadCart = () => {
    try {
      const data = JSON.parse(localStorage.getItem(CART_KEY) || '[]');
      return Array.isArray(data) ? data.flatMap((row) => {
        if (!row || typeof row.code !== 'string') return [];
        const quantity = Math.floor(Number(row.quantity) || 0);
        if (quantity <= 0) return [];
        return [{ ...row, quantity: Math.min(999, quantity), price: pricesHidden || row.price == null ? null : Math.max(0, Number(row.price) || 0) }];
      }) : [];
    } catch {
      return [];
    }
  };
  let cart = document.querySelector('[data-order-confirmed]') ? [] : safeReadCart();
  if (pricesHidden && cart.length) {
    try { localStorage.setItem(CART_KEY, JSON.stringify(cart)); } catch { /* storage may be disabled */ }
  }
  if (document.querySelector('[data-order-confirmed]')) {
    try { localStorage.removeItem(CART_KEY); } catch { /* storage may be disabled */ }
  }

  const reducedCartMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const activeCartFeedback = new WeakMap();
  const bumpCart = () => {
    if (reducedCartMotion.matches) return;
    document.querySelectorAll('.cart-count, .floating-cart:not([hidden]) .floating-cart-icon').forEach((node) => {
      if (activeCartFeedback.get(node)?.playState === 'running') return;
      if (typeof node.animate !== 'function') return;
      activeCartFeedback.set(node, node.animate(
        [{ transform: 'scale(1)' }, { transform: 'scale(1.12)', offset: 0.4 }, { transform: 'scale(1)' }],
        { duration: 240, easing: 'ease-in-out' },
      ));
    });
  };
  const saveCart = (bump = true) => {
    try { localStorage.setItem(CART_KEY, JSON.stringify(cart)); } catch { /* storage may be disabled */ }
    renderCart();
    if (bump) bumpCart();
  };
  const money = (value) => pricesHidden || value == null ? 'تماس بگیرید' : `${priceFormat.format(Number(value) || 0)} ریال`;
  const safeImage = (value) => {
    try {
      const url = new URL(String(value || ''), window.location.origin);
      return value && ['http:', 'https:'].includes(url.protocol) ? url.href : '';
    } catch { return ''; }
  };
  let cartRefreshing = Boolean(document.querySelector('.checkout-cart-items') && cart.length);
  function renderCart() {
    const count = cart.reduce((sum, row) => sum + row.quantity, 0);
    const total = cart.some(row => row.price == null) ? null : cart.reduce((sum, row) => sum + row.price * row.quantity, 0);
    document.querySelectorAll('.cart-count').forEach((node) => { node.textContent = digits.format(count); });
    const floating = document.querySelector('.floating-cart');
    if (floating) {
      floating.hidden = count === 0;
      floating.querySelector('.floating-cart-count').textContent = digits.format(count);
      floating.querySelector('.floating-cart-total').textContent = money(total);
    }
    document.querySelectorAll('[data-product-quantity]').forEach((node) => {
      const row = cart.find((item) => item.code === node.dataset.productQuantity);
      node.textContent = digits.format(row ? row.quantity : 0);
      const minus = node.parentElement?.querySelector('[data-delta="-1"]');
      if (minus) minus.disabled = !row;
    });
    const detailCart = document.querySelector('[data-detail-cart]');
    if (detailCart) {
      const hasProduct = cart.some(row => row.code === detailCart.dataset.detailCart);
      const add = detailCart.querySelector('[data-detail-cart-add]');
      const quantity = detailCart.querySelector('[data-detail-cart-quantity]');
      const previous = hasProduct ? add : quantity;
      const next = hasProduct ? quantity : add;
      const moveFocus = previous.contains(document.activeElement);
      previous.hidden = true;
      next.hidden = false;
      detailCart.hidden = false;
      if (moveFocus) next.querySelector(hasProduct ? '.stepper-plus' : 'button').focus();
    }
    const list = document.querySelector('.checkout-cart-items');
    if (!list) return;
    list.replaceChildren();
    const hidden = document.querySelector('#id_cart_items');
    const submit = document.querySelector('.submit-order');
    const totalNode = document.querySelector('.checkout-total');
    if (hidden) hidden.value = JSON.stringify(cart.map(({ code, quantity }) => ({ code, quantity })));
    document.querySelectorAll('.checkout-item-count').forEach(node => { node.textContent = digits.format(cart.length); });
    document.querySelectorAll('.checkout-unit-count').forEach(node => { node.textContent = digits.format(count); });
    if (!cart.length) {
      const empty = document.createElement('div'); empty.className = 'friendly-empty';
      const icon = document.createElement('span');
      icon.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="width:44px;height:44px;display:block;margin:auto"><circle cx="9" cy="21" r="1"/><circle cx="20" cy="21" r="1"/><path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6"/></svg>';
      icon.setAttribute('aria-hidden', 'true');
      const title = document.createElement('h3'); title.textContent = 'سبد خریدتان منتظر انتخاب شماست';
      const hint = document.createElement('p'); hint.textContent = 'قطعات موردنیاز را از کاتالوگ انتخاب کنید.';
      const link = document.createElement('a'); link.className = 'button button-primary'; link.href = '/catalog/';
      link.innerHTML = 'مشاهده قطعات <span class="link-arrow" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="width:16px;height:16px;vertical-align:middle"><path d="M19 12H5M12 19l-7-7 7-7"/></svg></span>';
      empty.append(icon, title, hint, link); list.append(empty);
    } else {
      cart.forEach((row, index) => {
        const line = document.createElement('article'); line.className = 'checkout-line cart-product' + (row.available === false ? ' cart-unavailable' : '');
        const photo = document.createElement('div'); photo.className = 'cart-product-photo';
        const placeholder = document.createElement('span');
        placeholder.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="width:28px;height:28px"><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="9"/></svg>';
        placeholder.setAttribute('aria-hidden', 'true'); photo.append(placeholder);
        const imageUrl = safeImage(row.image);
        if (imageUrl) {
          const image = document.createElement('img'); image.src = imageUrl; image.alt = row.name; image.loading = 'lazy'; image.decoding = 'async';
          image.addEventListener('error', () => { image.remove(); placeholder.hidden = false; }, { once: true });
          placeholder.hidden = true; photo.append(image);
        }
        const info = document.createElement('div'); info.className = 'cart-product-info';
        const title = document.createElement('h3'); title.textContent = row.name;
        const meta = document.createElement('p'); meta.className = 'cart-product-code'; meta.textContent = 'کد ' + String(row.code).replace(/\d/g, digit => '۰۱۲۳۴۵۶۷۸۹'[Number(digit)]) + ' · ' + (row.unit || 'عدد');
        const price = document.createElement('p'); price.className = 'cart-unit-price'; price.textContent = 'قیمت واحد: ' + money(row.price);
        info.append(title, meta, price);
        if (checkoutPriceNotice && !pricesHidden && row.price != null) info.append(checkoutPriceNotice.content.cloneNode(true));
        if (row.available === false) { const note = document.createElement('p'); note.className = 'cart-unavailable-note'; note.textContent = 'این کالا دیگر در فهرست فروش نیست؛ آن را از سبد حذف کنید.'; info.append(note); }
        const tools = document.createElement('div'); tools.className = 'cart-product-controls';
        const stepper = document.createElement('div'); stepper.className = 'quantity-tools'; stepper.setAttribute('role', 'group'); stepper.setAttribute('aria-label', 'تعداد ' + row.name);
        const minus = document.createElement('button'); minus.type = 'button';
        minus.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="width:14px;height:14px"><line x1="5" y1="12" x2="19" y2="12"/></svg>';
        minus.setAttribute('aria-label', 'کم کردن تعداد ' + row.name); minus.addEventListener('click', () => changeQuantity(index, -1));
        const quantity = document.createElement('span'); quantity.textContent = digits.format(row.quantity);
        const plus = document.createElement('button'); plus.type = 'button';
        plus.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="width:14px;height:14px"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>';
        plus.disabled = row.quantity >= 999 || row.available === false; plus.setAttribute('aria-label', 'افزودن تعداد ' + row.name); plus.addEventListener('click', () => changeQuantity(index, 1));
        stepper.append(minus, quantity, plus);
        const remove = document.createElement('button'); remove.type = 'button'; remove.className = 'cart-remove';
        remove.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="width:15px;height:15px;vertical-align:-2px"><path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg> <span>حذف کالا</span>';
        remove.setAttribute('aria-label', 'حذف ' + row.name); remove.addEventListener('click', () => { cart.splice(index, 1); saveCart(); });
        const subtotal = document.createElement('div'); subtotal.className = 'cart-line-total'; const label = document.createElement('small'); label.textContent = 'مبلغ این ردیف'; const amount = document.createElement('strong'); amount.textContent = money(row.price == null ? null : row.price * row.quantity); subtotal.append(label, amount);
        tools.append(stepper, remove); line.append(photo, info, tools, subtotal); list.append(line);
      });
    }
    if (totalNode) totalNode.textContent = money(total);
    if (submit) submit.disabled = cart.length === 0 || cartRefreshing || cart.some(row => row.available === false);
  }

  async function refreshCartProducts() {
    if (document.body.dataset.canOrder !== 'true') return;
    const status = document.querySelector('.cart-refresh-state');
    if (!cart.length) { cartRefreshing = false; if (status) status.hidden = true; renderCart(); return; }
    try {
      const codes = cart.map(row => row.code); const products = new Map();
      for (let offset = 0; offset < codes.length; offset += 80) {
        const url = new URL(document.body.dataset.cartProductsUrl, window.location.origin);
        codes.slice(offset, offset + 80).forEach(code => url.searchParams.append('code', code));
        const response = await fetch(url, { credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(15000) });
        if (!response.ok) throw new Error('Cart refresh failed');
        const data = await response.json();
        if (!Array.isArray(data.products)) throw new Error('Invalid product data');
        pricesHidden = Boolean(data.prices_hidden);
        data.products.forEach(row => products.set(row.code, row));
      }
      cart = cart.map(row => {
        const product = products.get(row.code);
        return product ? { ...row, name: product.name, image: product.image, price: pricesHidden ? null : Number(product.price) || 0, unit: product.unit, available: true } : { ...row, image: '', available: false };
      });
      if (status) { status.textContent = 'قیمت‌ها و تصاویر کالاها بروزرسانی شدند.'; status.classList.add('is-ready'); }
    } catch {
      if (status) { status.textContent = 'بررسی آنلاین سبد انجام نشد. مبلغ نهایی هنگام ثبت سفارش دوباره بررسی می‌شود.'; status.classList.add('is-warning'); }
    } finally {
      cartRefreshing = false; saveCart(false);
    }
  }

  function changeQuantity(index, delta) {
    if (!cart[index]) return;
    cart[index].quantity = Math.min(999, Math.max(0, cart[index].quantity + delta));
    if (cart[index].quantity === 0) cart.splice(index, 1);
    saveCart();
  }

  document.addEventListener('click', (event) => {
    const step = event.target.closest('.js-cart-step');
    if (step) {
      const code = step.dataset.code;
      if (!code) return;
      const existing = cart.find((row) => row.code === code);
      if (Number(step.dataset.delta) < 0) { if (existing) changeQuantity(cart.indexOf(existing), -1); }
      else if (existing) { existing.quantity = Math.min(999, existing.quantity + 1); saveCart(); }
      else { cart.push({ code, name: step.dataset.name || code, price: pricesHidden ? null : Number(step.dataset.price) || 0, unit: step.dataset.unit || 'عدد', image: safeImage(step.dataset.image), quantity: 1 }); saveCart(); }
      return;
    }
    const button = event.target.closest('.js-add-to-cart');
    if (!button) return;
    const code = button.dataset.code;
    if (!code) return;
    const existing = cart.find((row) => row.code === code);
    if (existing) existing.quantity = Math.min(999, existing.quantity + 1);
    else cart.push({ code, name: button.dataset.name || code, price: pricesHidden ? null : Number(button.dataset.price) || 0, unit: button.dataset.unit || 'عدد', image: safeImage(button.dataset.image), quantity: 1 });
    saveCart();
  });

  const menuToggle = document.querySelector('.menu-toggle');
  const nav = document.querySelector('.main-nav');
  menuToggle?.addEventListener('click', () => {
    const open = nav.classList.toggle('open');
    menuToggle.setAttribute('aria-expanded', String(open));
  });


  function initializeViews() { document.querySelectorAll('[data-view-switch]').forEach(container => {
    const key = 'sabzi-view-' + container.dataset.viewSwitch;
    const setView = (view) => {
      container.querySelectorAll('[data-view-panel]').forEach(panel => { panel.hidden = panel.dataset.viewPanel !== view; });
      container.querySelectorAll('[data-view]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.view === view)));
      try { localStorage.setItem(key, view); } catch {}
    };
    let view = 'cards'; try { if (localStorage.getItem(key) === 'table') view = 'table'; } catch {}
    setView(view);
    container.querySelectorAll('[data-view]').forEach(button => button.addEventListener('click', () => setView(button.dataset.view)));
  });
  }
  initializeViews();
  document.querySelectorAll('.main-nav a').forEach(link => {
    if (!link.hash && link.pathname === window.location.pathname) link.setAttribute('aria-current', 'page');
  });
  window.addEventListener('storage', event => { if (event.key === CART_KEY) { cart = safeReadCart(); renderCart(); refreshCartProducts(); } });
  window.addEventListener('pageshow', event => {
    if (event.persisted && document.querySelector('[data-detail-cart]')) {
      cart = safeReadCart();
      renderCart();
    }
  });
  const categoryStrip = document.querySelector('[data-catalog-category-strip]');
  if (categoryStrip) {
    const compactCatalog = matchMedia('(max-width: 760px)');
    const updateCategoryStrip = () => { categoryStrip.open = !compactCatalog.matches; };
    updateCategoryStrip();
    compactCatalog.addEventListener('change', updateCategoryStrip);
  }
  const catalogForm = document.querySelector('.catalog-tools');
  const catalogResults = document.querySelector('.catalog-results');
  if (catalogForm && catalogResults) {
    const input = catalogForm.querySelector('[name="q"]');
    const sortSelect = catalogForm.querySelector('[name="sort"]');
    let timer, controller, version = 0, finishLoading;
    const status = document.createElement('p');
    status.className = 'live-search-status';
    status.setAttribute('role', 'status');
    catalogForm.after(status);

    const scrollToProduct = (product) => {
      const catalog = catalogResults;
      const panel = catalog.querySelector('[data-view-panel]:not([hidden])');
      const link = Array.from(panel?.querySelectorAll('h2 a[href], .table-product[href]') || [])
        .find(candidate => candidate.getAttribute('href') === product.url);
      if (!link) return false;
      const item = link.closest('.product-card, tr');
      if (!item) return false;
      catalog.querySelector('.catalog-product-selected')?.classList.remove('catalog-product-selected');
      item.classList.add('is-visible', 'catalog-product-selected');
      link.focus({ preventScroll: true });
      item.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
      status.textContent = `کالای انتخاب‌شده: ${product.name}`;
      return true;
    };

    const performSearch = (immediate = false, product = null, initial = false) => {
      clearTimeout(timer);
      controller?.abort();
      finishLoading?.();
      finishLoading = null;
      const current = ++version;
      if (product && scrollToProduct(product)) {
        catalogForm.classList.remove('is-searching');
        return;
      }
      const execute = async () => {
        controller = new AbortController();
        catalogForm.classList.add('is-searching');
        const catalog = catalogResults;
        const mode = catalog.querySelector('[data-view-panel="table"]:not([hidden])') ? 'rows' : 'cards';
        finishLoading = window.sabziLoading?.list(catalog.querySelector('[data-catalog-loading]'), mode);
        const url = new URL(catalogForm.action, window.location.origin);
        url.search = new URLSearchParams(new FormData(catalogForm)).toString();
        if (initial) url.search = window.location.search;
        if (product) url.searchParams.set('product', product.id);
        status.textContent = product ? 'در حال پیدا کردن کالای انتخاب‌شده…' : 'در حال جست‌وجو…';
        try {
          const response = await fetch(url, { signal: AbortSignal.any([controller.signal, AbortSignal.timeout(20000)]), headers: { 'X-Catalog-Content': '1' } });
          if (!response.ok) throw new Error();
          const html = await response.text();
          if (current !== version) return;
          const doc = new DOMParser().parseFromString(html, 'text/html');
          const old = document.querySelector('.catalog-results');
          const fresh = doc.querySelector('.catalog-results');
          const updatedHeading = fresh?.querySelector('.catalog-results-heading');
          const updatedItems = fresh?.querySelector('[data-catalog-items]');
          if (!old || !updatedHeading || !updatedItems) throw new Error();
          old.querySelector('.catalog-results-heading')?.replaceWith(updatedHeading);
          old.querySelector('[data-catalog-items]')?.replaceWith(updatedItems);
          old.querySelectorAll('[data-reveal]').forEach(node => node.classList.add('is-visible'));
          initializeViews();
          renderCart();
          history.replaceState(null, '', url);
          const countHeading = old.querySelector('.catalog-results-heading span');
          if (product) {
            if (!scrollToProduct(product)) status.textContent = 'کالای انتخاب‌شده دیگر در کاتالوگ نیست.';
          } else {
            status.textContent = countHeading ? `نتایج بروزرسانی شد (${countHeading.textContent.trim()}).` : 'نتایج بروزرسانی شد.';
          }
        } catch (error) {
          if (current === version && error.name !== 'AbortError') {
            status.textContent = product ? 'کالا بارگذاری نشد؛ دوباره پیشنهاد را انتخاب کنید.' : 'جست‌وجوی زنده انجام نشد؛ دوباره جست‌وجو کنید.';
          }
        } finally {
          if (current === version) {
            finishLoading?.();
            finishLoading = null;
            catalogForm.classList.remove('is-searching');
          }
        }
      };
      if (immediate) execute();
      else timer = setTimeout(execute, 380);
    };

    input?.addEventListener('input', (event) => { if (!event.isComposing) performSearch(false); });
    input?.addEventListener('compositionend', () => performSearch(false));
    sortSelect?.addEventListener('change', () => performSearch(true));
    catalogForm.addEventListener('catalog:select-product', event => performSearch(true, event.detail));
    catalogForm.addEventListener('submit', (event) => {
      event.preventDefault();
      performSearch(true);
    });
    if (document.querySelector('[data-catalog-deferred]')) {
      requestAnimationFrame(() => performSearch(true, null, true));
    }
  }
  renderCart();
  refreshCartProducts();
})();
