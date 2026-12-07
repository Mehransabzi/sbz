(() => {
  const field = document.querySelector('[data-catalog-suggestions]');
  if (!field) return;
  const input = field.querySelector('input');
  const popup = field.querySelector('.catalog-suggestion-popup');
  const status = field.querySelector('[data-suggestion-status]');
  const list = field.querySelector('[role="listbox"]');
  const formatPrice = new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 0 });
  let timer;
  let controller;
  let active = -1;
  let options = [];

  input.setAttribute('role', 'combobox');
  input.setAttribute('aria-autocomplete', 'list');
  input.setAttribute('aria-controls', list.id);
  input.setAttribute('aria-expanded', 'false');

  function select(index) {
    options[active]?.setAttribute('aria-selected', 'false');
    active = index;
    const option = options[active];
    if (option) {
      option.setAttribute('aria-selected', 'true');
      input.setAttribute('aria-activedescendant', option.id);
      const itemBox = option.getBoundingClientRect();
      const listBox = list.getBoundingClientRect();
      if (itemBox.top < listBox.top) list.scrollTop += itemBox.top - listBox.top;
      else if (itemBox.bottom > listBox.bottom) list.scrollTop += itemBox.bottom - listBox.bottom;
    } else {
      input.removeAttribute('aria-activedescendant');
    }
  }

  function close() {
    clearTimeout(timer);
    controller?.abort();
    popup.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    select(-1);
  }

  function render(data) {
    const description = {
      nearby: 'نتیجهٔ دقیق نبود؛ پیشنهادهای نزدیک',
      alternatives: 'نتیجهٔ مشابهی پیدا نشد؛ چند کالای دیگر',
    };
    status.textContent = data.suggestions.length
      ? (description[data.kind] || 'پیشنهادهای کالا')
      : 'کالایی برای پیشنهاد پیدا نشد.';
    options = data.suggestions.map((product, index) => {
      const link = document.createElement('a');
      link.id = `catalog-suggestion-${index}`;
      const catalogUrl = new URL(input.form.action);
      catalogUrl.search = new URLSearchParams(new FormData(input.form));
      catalogUrl.searchParams.set('product', product.id);
      link.href = catalogUrl;
      link.tabIndex = -1;
      link.setAttribute('role', 'option');
      link.setAttribute('aria-selected', 'false');
      link.addEventListener('click', event => {
        if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        close();
        input.form.dispatchEvent(new CustomEvent('catalog:select-product', { detail: product }));
      });
      const name = document.createElement('span');
      name.textContent = product.name;
      const price = document.createElement('small');
      price.textContent = product.price == null
        ? product.price_label : `${formatPrice.format(Number(product.price))} ریال`;
      link.append(name, price);
      return link;
    });
    list.replaceChildren(...options.map(option => {
      const item = document.createElement('li');
      item.setAttribute('role', 'presentation');
      item.append(option);
      return item;
    }));
    list.scrollTop = 0;
    popup.hidden = false;
    input.setAttribute('aria-expanded', 'true');
  }

  function schedule() {
    close();
    const term = input.value.trim();
    if (!term) return;
    timer = setTimeout(async () => {
      const request = new AbortController();
      controller = request;
      const url = new URL(field.dataset.catalogSuggestions, location.href);
      url.searchParams.set('q', term);
      const category = input.form.elements.category?.value;
      if (category) url.searchParams.set('category', category);
      try {
        const response = await fetch(url, { signal: request.signal, cache: 'no-store' });
        if (!response.ok) return;
        const data = await response.json();
        if (!request.signal.aborted && input.value.trim() === term && document.activeElement === input) render(data);
      } catch {}
    }, 140);
  }

  input.addEventListener('input', event => { if (!event.isComposing) schedule(); });
  input.addEventListener('compositionstart', close);
  input.addEventListener('compositionend', schedule);
  input.addEventListener('focus', schedule);
  input.addEventListener('keydown', event => {
    if (event.isComposing) return;
    if (event.key === 'Escape') {
      if (!popup.hidden) event.preventDefault();
      close();
    } else if (!popup.hidden && options.length && ['ArrowDown', 'ArrowUp'].includes(event.key)) {
      event.preventDefault();
      const direction = event.key === 'ArrowDown' ? 1 : -1;
      const index = active === -1 && direction < 0 ? options.length - 1 : active + direction;
      select((index + options.length) % options.length);
    } else if (!popup.hidden && event.key === 'Enter' && options[active]) {
      event.preventDefault();
      options[active].click();
    }
  });
  input.form.addEventListener('submit', close);
  document.addEventListener('pointerdown', event => { if (!field.contains(event.target)) close(); });
  field.addEventListener('focusout', event => { if (!field.contains(event.relatedTarget)) close(); });
})();
