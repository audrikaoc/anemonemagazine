(() => {
  const gallery = document.querySelector('[data-hero-gallery]');
  if (!gallery) return;

  function showDatedMessage() {
    const messages = new Map(Array.from(gallery.querySelectorAll('[data-hero-message]'),
      element => [element.dataset.heroMessage, element]));
    if (!messages.size) return;

    const previewButton = gallery.querySelector('[data-greeting-preview]');
    const localPreview = ['127.0.0.1', 'localhost', '[::1]'].includes(window.location.hostname);
    let previewing = false;
    let midnightTimer;
    function refreshMessage() {
      clearTimeout(midnightTimer);
      const now = new Date();
      const year = now.getFullYear();
      const month = now.getMonth();
      const day = now.getDate();
      const monthDay = String(month + 1).padStart(2, '0') + '-' + String(day).padStart(2, '0');
      const scheduled = messages.get(year + '-' + monthDay) ?? messages.get(monthDay);
      const message = previewing ? messages.values().next().value : scheduled;
      for (const element of messages.values()) element.hidden = element !== message;
      const midnight = new Date(year, month, day + 1);
      midnightTimer = setTimeout(refreshMessage, midnight - now);
    }

    if (localPreview) {
      previewButton.hidden = false;
      previewButton.addEventListener('click', () => {
        previewing = !previewing;
        previewButton.setAttribute('aria-pressed', String(previewing));
        refreshMessage();
      });
    }
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden) refreshMessage();
    });
    refreshMessage();
  }

  const photos = Array.from(gallery.querySelectorAll('.hero-art img'));
  const controls = gallery.querySelector('.hero-photo-controls');
  const status = gallery.querySelector('.hero-photo-status');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const rotationDelay = 30_000;
  let current = 0;
  let paused = reducedMotion.matches;
  let hovering = gallery.matches(':hover');
  let changing = false;
  let timer;

  function canRotate() {
    return !paused && !hovering && !document.hidden;
  }

  function schedule() {
    clearTimeout(timer);
    if (canRotate() && !changing) timer = setTimeout(() => changePhoto(1), rotationDelay);
  }

  function pauseRotation() {
    paused = true;
    clearTimeout(timer);
  }

  async function changePhoto(direction, manual = false) {
    if (changing) return;
    changing = true;
    const next = (current + direction + photos.length) % photos.length;
    const photo = photos[next];
    try {
      await photo.decode();
      if (!manual && !canRotate()) return;
      photos[current].setAttribute('aria-hidden', 'true');
      photo.removeAttribute('aria-hidden');
      current = next;
      if (manual) status.textContent = photo.alt;
    } catch {
      // Leave the current photo visible if the next image cannot load.
    } finally {
      changing = false;
      schedule();
    }
  }

  for (const button of gallery.querySelectorAll('[data-photo-step]')) {
    button.addEventListener('click', () => {
      pauseRotation();
      changePhoto(Number(button.dataset.photoStep), true);
    });
  }
  gallery.addEventListener('mouseenter', () => {
    hovering = true;
    schedule();
  });
  gallery.addEventListener('mouseleave', () => {
    hovering = false;
    schedule();
  });
  gallery.addEventListener('focusin', event => {
    if (event.target.matches(':focus-visible')) pauseRotation();
  });
  document.addEventListener('visibilitychange', schedule);
  reducedMotion.addEventListener('change', event => {
    if (event.matches) pauseRotation();
  });

  schedule();
  controls.hidden = false;
  showDatedMessage();
})();
