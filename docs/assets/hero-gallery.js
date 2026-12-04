(() => {
  const gallery = document.querySelector('[data-hero-gallery]');
  if (!gallery) return;

  const photos = Array.from(gallery.querySelectorAll('.hero-art img'));
  const controls = gallery.querySelector('.hero-photo-controls');
  const toggle = gallery.querySelector('[data-photo-toggle]');
  const status = gallery.querySelector('.hero-photo-status');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const rotationDelay = 30_000;
  let current = 0;
  let playing = !reducedMotion.matches;
  let hovering = gallery.matches(':hover');
  let changing = false;
  let timer;

  function canRotate() {
    return playing && !hovering && !document.hidden;
  }

  function schedule() {
    clearTimeout(timer);
    if (canRotate() && !changing) timer = setTimeout(() => changePhoto(1), rotationDelay);
  }

  function setPlaying(value) {
    playing = value;
    toggle.textContent = playing ? 'Pause photos' : 'Play photos';
    schedule();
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

  toggle.addEventListener('click', () => setPlaying(!playing));
  for (const button of gallery.querySelectorAll('[data-photo-step]')) {
    button.addEventListener('click', () => {
      setPlaying(false);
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
    if (event.target.matches(':focus-visible')) setPlaying(false);
  });
  document.addEventListener('visibilitychange', schedule);
  reducedMotion.addEventListener('change', event => {
    if (event.matches) setPlaying(false);
  });

  setPlaying(playing);
  controls.hidden = false;
})();
