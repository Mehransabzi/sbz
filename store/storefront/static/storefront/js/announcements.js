(() => {
  const banner = document.querySelector('[data-announcement-banner]');
  if (!banner) return;

  const key = 'sabzi-dismissed-announcements-v1';
  const slides = [...banner.querySelectorAll('[data-announcement-id]')];
  const controls = banner.querySelector('[data-announcement-navigation]');
  const previous = banner.querySelector('[data-announcement-prev]');
  const next = banner.querySelector('[data-announcement-next]');
  const close = banner.querySelector('[data-announcement-close]');
  const count = banner.querySelector('[data-announcement-count]');
  const format = new Intl.NumberFormat('fa-IR');
  const dismissed = new Set();
  let available = [];
  let current = 0;

  function readDismissed() {
    try {
      const saved = JSON.parse(localStorage.getItem(key) || '[]');
      if (Array.isArray(saved)) saved.forEach(id => dismissed.add(String(id)));
    } catch {}
  }

  function render() {
    available = slides.filter(slide => !dismissed.has(slide.dataset.announcementId));
    current %= available.length || 1;
    slides.forEach(slide => { slide.hidden = slide !== available[current]; });
    banner.hidden = available.length === 0;
    controls.hidden = available.length < 2;
    if (available.length) {
      count.textContent = `${format.format(current + 1)} از ${format.format(available.length)}`;
    }
  }

  function move(offset) {
    if (available.length < 2) return;
    current = (current + offset + available.length) % available.length;
    render();
  }

  previous.addEventListener('click', () => move(-1));
  next.addEventListener('click', () => move(1));
  close.addEventListener('click', () => {
    if (!available[current]) return;
    readDismissed();
    dismissed.add(available[current].dataset.announcementId);
    try { localStorage.setItem(key, JSON.stringify([...dismissed])); } catch {}
    render();
    if (banner.hidden) document.querySelector('.site-header .brand')?.focus();
  });
  window.addEventListener('storage', event => {
    if (event.key === key) { readDismissed(); render(); }
  });
  window.addEventListener('pageshow', event => {
    if (event.persisted) { readDismissed(); render(); }
  });
  readDismissed();
  render();
})();
