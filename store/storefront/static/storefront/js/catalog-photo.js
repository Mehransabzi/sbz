(() => {
  const dialog = document.querySelector('[data-photo-dialog]');
  if (!dialog) return;
  const form = dialog.querySelector('form');
  const preview = dialog.querySelector('[data-photo-preview]');
  const status = dialog.querySelector('[data-photo-status]');
  const save = dialog.querySelector('[data-photo-save]');
  const inputs = [...dialog.querySelectorAll('[data-photo-input]')];
  const cameraStart = dialog.querySelector('[data-camera-start]');
  const cameraPanel = dialog.querySelector('[data-camera-panel]');
  const video = dialog.querySelector('[data-camera-video]');
  const capture = dialog.querySelector('[data-camera-capture]');
  let cameraStream;
  let cameraRequest = 0;
  let selection;
  let previewUrl;
  let opener;
  let productId;
  let busy = false;

  function releasePreview() {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = null;
    preview.removeAttribute('src');
    preview.hidden = true;
  }

  function stopCamera() {
    cameraRequest += 1;
    cameraStream?.getTracks().forEach(track => track.stop());
    cameraStream = null;
    video.pause();
    video.srcObject = null;
    cameraPanel.hidden = true;
    cameraStart.disabled = busy;
    capture.disabled = true;
    save.disabled = busy || !selection;
  }

  function selectPhoto(file) {
    releasePreview();
    selection = null;
    save.disabled = true;
    status.textContent = '';
    if (file.size > 12 * 1024 * 1024) {
      status.textContent = 'حجم عکس حداکثر ۱۲ مگابایت باشد.';
      return;
    }
    selection = file;
    previewUrl = URL.createObjectURL(file);
    preview.src = previewUrl;
    preview.hidden = false;
    save.disabled = false;
  }

  cameraStart.addEventListener('click', async () => {
    if (busy || cameraStart.disabled) return;
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      status.textContent = 'دوربین در این مرورگر یا اتصال در دسترس نیست. سایت را با HTTPS باز کنید یا از انتخاب فایل استفاده کنید.';
      return;
    }
    stopCamera();
    const request = cameraRequest;
    cameraStart.disabled = true;
    cameraPanel.hidden = false;
    save.disabled = true;
    status.textContent = 'برای نمایش دوربین، اجازه دسترسی مرورگر را تأیید کنید.';
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: false, video: { facingMode: { ideal: 'environment' } }
      });
      if (request !== cameraRequest || !dialog.open) {
        stream.getTracks().forEach(track => track.stop());
        return;
      }
      cameraStream = stream;
      video.srcObject = stream;
      await video.play();
      if (request !== cameraRequest) return;
      capture.disabled = !video.videoWidth;
      status.textContent = 'محصول را در کادر قرار دهید و «ثبت عکس» را بزنید.';
    } catch (error) {
      if (request !== cameraRequest) return;
      stopCamera();
      const messages = {
        NotAllowedError: 'دسترسی دوربین مجاز نیست؛ از تنظیمات مرورگر اجازه دوربین این سایت را فعال کنید.',
        SecurityError: 'مرورگر اجازه استفاده از دوربین را نمی‌دهد؛ مجوز دوربین و اتصال HTTPS را بررسی کنید.',
        NotFoundError: 'دوربینی پیدا نشد؛ اتصال وبکم یا دوربین دستگاه را بررسی کنید.',
        NotReadableError: 'دوربین قابل استفاده نیست؛ برنامه‌های دیگری را که از دوربین استفاده می‌کنند ببندید.'
      };
      status.textContent = messages[error.name] || 'دوربین باز نشد؛ اتصال و مجوز دوربین را بررسی کنید یا از انتخاب فایل استفاده کنید.';
    }
  });

  video.addEventListener('loadeddata', () => {
    capture.disabled = !cameraStream || !video.videoWidth;
  });
  dialog.querySelector('[data-camera-stop]').addEventListener('click', () => {
    stopCamera();
    status.textContent = '';
  });
  capture.addEventListener('click', () => {
    if (!cameraStream || capture.disabled || !video.videoWidth || !video.videoHeight) return;
    capture.disabled = true;
    const request = cameraRequest;
    const canvas = document.createElement('canvas');
    const scale = Math.min(1, 1200 / Math.max(video.videoWidth, video.videoHeight));
    canvas.width = Math.max(1, Math.round(video.videoWidth * scale));
    canvas.height = Math.max(1, Math.round(video.videoHeight * scale));
    canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(blob => {
      if (request !== cameraRequest || !dialog.open) return;
      if (!blob) {
        capture.disabled = false;
        status.textContent = 'ثبت عکس انجام نشد؛ دوباره تلاش کنید.';
        return;
      }
      stopCamera();
      selectPhoto(new File([blob], 'camera-photo.jpg', { type: 'image/jpeg' }));
      status.textContent = 'عکس ثبت شد؛ برای ارسال «ذخیره عکس محصول» را بزنید.';
    }, 'image/jpeg', 0.9);
  });
  window.addEventListener('pagehide', stopCamera);

  document.addEventListener('click', event => {
    const button = event.target.closest('[data-catalog-photo]');
    if (!button || busy) return;
    opener = button;
    productId = button.dataset.productId;
    form.action = button.dataset.catalogPhoto;
    dialog.querySelector('[data-photo-name]').textContent = button.dataset.productName;
    form.reset();
    stopCamera();
    selection = null;
    releasePreview();
    status.textContent = '';
    save.disabled = true;
    dialog.showModal();
  });

  inputs.forEach(input => input.addEventListener('change', () => {
    const file = input.files[0];
    if (!file) return;
    stopCamera();
    selectPhoto(file);
  }));

  dialog.querySelector('[data-photo-close]').addEventListener('click', () => {
    if (!busy) dialog.close();
  });
  dialog.addEventListener('cancel', event => {
    if (busy) event.preventDefault();
  });
  dialog.addEventListener('close', () => {
    stopCamera();
    releasePreview();
    selection = null;
    opener?.focus({ preventScroll: true });
  });

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (!selection || busy || !cameraPanel.hidden) return;
    const data = new FormData(form);
    data.set('image', selection, selection.name);
    busy = true;
    cameraStart.disabled = true;
    save.disabled = true;
    inputs.forEach(input => input.disabled = true);
    dialog.querySelector('[data-photo-close]').disabled = true;
    form.setAttribute('aria-busy', 'true');
    status.textContent = 'در حال ارسال و ذخیره عکس…';
    try {
      const response = await fetch(form.action, {
        method: 'POST', body: data, credentials: 'same-origin',
        headers: { Accept: 'application/json' }, signal: AbortSignal.timeout(60000)
      });
      if (response.redirected || !response.headers.get('content-type')?.includes('application/json')) {
        throw new Error('نشست مدیریت پایان یافته؛ صفحه را تازه کنید و دوباره وارد شوید.');
      }
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error(result.error || 'ذخیره عکس انجام نشد.');
      document.querySelectorAll('[data-photo-product]').forEach(container => {
        if (container.dataset.photoProduct !== productId) return;
        container.querySelectorAll('.product-photo img, .table-product-image img').forEach(image => {
          image.closest('picture')?.querySelector('source')?.remove();
          image.src = result.image_url;
        });
        container.querySelectorAll('.js-cart-step').forEach(button => button.dataset.image = result.image_url);
      });
      status.textContent = 'عکس ذخیره شد و در سایت نمایش داده می‌شود.';
      selection = null;
    } catch (error) {
      status.textContent = error.name === 'TimeoutError'
        ? 'پاسخ سرور طول کشید؛ اتصال را بررسی و دوباره تلاش کنید.'
        : error.message || 'ارسال عکس انجام نشد؛ دوباره تلاش کنید.';
    } finally {
      busy = false;
      cameraStart.disabled = false;
      save.disabled = !selection;
      inputs.forEach(input => input.disabled = false);
      dialog.querySelector('[data-photo-close]').disabled = false;
      form.removeAttribute('aria-busy');
    }
  });
})();
