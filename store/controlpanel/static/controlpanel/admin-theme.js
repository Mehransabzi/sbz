(() => {
  const key = 'sabzi-admin-theme-v1';
  const root = document.documentElement;
  const buttons = document.querySelectorAll('[data-admin-theme-choice]');
  let theme = 'dark';
  try {
    const saved = localStorage.getItem(key);
    if (saved === 'dark' || saved === 'light') theme = saved;
  } catch {}

  function apply(value) {
    document.body.dataset.adminTheme = value;
    root.dataset.theme = value;
    buttons.forEach((button) => {
      button.setAttribute('aria-pressed', String(button.dataset.adminThemeChoice === value));
    });
  }

  apply(theme);

  buttons.forEach((button) => {
    button.addEventListener('click', () => {
      theme = button.dataset.adminThemeChoice;
      apply(theme);
      try {
        localStorage.setItem(key, theme);
      } catch {}
    });
  });
})();
