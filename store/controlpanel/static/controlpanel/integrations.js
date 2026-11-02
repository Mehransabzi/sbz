(() => {
  'use strict';
  document.querySelector('#id_ai_api_format')?.addEventListener('change', event => {
    const path = document.querySelector('#id_ai_chat_endpoint');
    if (path && ['/chat/completions', '/responses'].includes(path.value)) path.value = event.target.value === 'responses' ? '/responses' : '/chat/completions';
  });
  document.querySelector('[data-model-picker]')?.addEventListener('change', event => {
    const model = document.querySelector('#id_ai_model');
    if (model && event.target.value) { model.value = event.target.value; model.focus(); model.scrollIntoView({block: 'center', behavior: 'smooth'}); }
  });
  document.querySelectorAll('[data-secret-control]').forEach(control => {
    const button = control.querySelector('[data-reveal-secret]');
    const input = control.querySelector('[data-secret-value]');
    const status = control.querySelector('[data-secret-status]');
    let timer;
    function hide() { clearTimeout(timer); input.value = ''; input.type = 'password'; input.hidden = true; button.textContent = 'نمایش توکن فعلی'; }
    button?.addEventListener('click', async () => {
      if (!input.hidden) { hide(); return; }
      button.disabled = true;
      try {
        const response = await fetch(control.dataset.secretUrl, {method: 'POST', credentials: 'same-origin', cache: 'no-store', headers: {'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value, 'Accept': 'application/json'}, signal: AbortSignal.timeout(15000)});
        if (!response.ok) throw new Error('دریافت توکن انجام نشد؛ دسترسی مدیریت و نشست ورود را بررسی کنید.');
        const data = await response.json();
        if (!data.secret) throw new Error('توکن قابل نمایش ثبت نشده است.');
        input.type = 'text'; input.value = data.secret; input.hidden = false;
        button.textContent = 'پنهان کردن توکن'; status.textContent = 'توکن فعلی؛ نمایش پس از ۴۵ ثانیه پاک می‌شود.';
        timer = window.setTimeout(hide, 45000);
      } catch { hide(); status.textContent = 'دریافت توکن انجام نشد؛ دسترسی مدیریت، نشست ورود یا وجود توکن را بررسی کنید.'; }
      finally { button.disabled = false; }
    });
    document.addEventListener('visibilitychange', () => { if (document.hidden) hide(); });
    window.addEventListener('pagehide', hide);
  });
})();
