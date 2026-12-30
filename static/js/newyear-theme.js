(() => {
  'use strict';
  const root = document.documentElement;
  const region = document.querySelector('[data-ny-season]');
  if (!region) return;
  const end = Number(root.dataset.newyearUntil || 0);
  const button = region.querySelector('[data-ny-toggle]');
  const pieces = region.querySelector('.ny-confetti');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const small = matchMedia('(max-width: 767px)');
  const key = 'oes-newyear';
  let expiryTimer;

  function expired() {
    if (Date.now() < end) return false;
    clearTimeout(expiryTimer);
    delete root.dataset.newyearUntil;
    root.classList.remove('theme-newyear');
    pieces.replaceChildren();
    region.remove();
    return true;
  }

  function celebrate() {
    pieces.replaceChildren();
    if (reduce.matches || !root.classList.contains('theme-newyear')) return;
    pieces.classList.toggle('paused', document.hidden);
    const count = small.matches ? 16 : 32;
    for (let i = 0; i < count; i++) {
      const piece = document.createElement('i');
      const spread = small.matches ? 7 : 20;
      const x = (i % 2 ? 99 - spread : 0) + Math.random() * spread;
      piece.style.setProperty('--x', x + '%');
      piece.style.setProperty('--delay', Math.random() * 1.2 - .65 + 's');
      piece.addEventListener('animationend', () => piece.remove(), {once:true});
      pieces.append(piece);
    }
  }

  function apply(enabled) {
    if (expired()) return;
    root.classList.toggle('theme-newyear', enabled);
    button.setAttribute('aria-pressed', String(enabled));
    button.hidden = false;
    celebrate();
  }

  function checkClock() {
    if (expired()) return;
    clearTimeout(expiryTimer);
    expiryTimer = setTimeout(checkClock, Math.min(2147483647, end - Date.now()));
    pieces.classList.toggle('paused', document.hidden);
  }

  if (expired()) return;
  apply(root.classList.contains('theme-newyear'));
  checkClock();
  button.addEventListener('click', () => {
    const enabled = !root.classList.contains('theme-newyear');
    apply(enabled);
    try { localStorage.setItem(key, enabled ? 'on' : 'off'); } catch {}
  });
  window.addEventListener('storage', event => {
    if (event.key === key || event.key === null) apply(event.newValue !== 'off');
  });
  document.addEventListener('visibilitychange', checkClock);
  window.addEventListener('pageshow', event => {
    if (expired()) return;
    if (event.persisted) {
      try { apply(localStorage.getItem(key) !== 'off'); } catch {}
    }
    checkClock();
  });
  reduce.addEventListener('change', () => pieces.replaceChildren());
  small.addEventListener('change', () => pieces.replaceChildren());
})();
