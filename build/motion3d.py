<<<<<<< HEAD
"""3D motion for every page: cards deal in with depth as they scroll into view, every time a page is opened,
lean back as they scroll away, and moving between the Arena and Match Day pages is a 3D hand-over.

Only transform and opacity move (the compositor runs them, so phones stay smooth), each effect plays once per
appearance, and prefers-reduced-motion turns all of it off.

- M3_CSS / M3_JS: the Arena page (index.html). Loaded last, so this entrance replaces the earlier flat arc.
- M3_PAGE_CSS: the cross-page transition, shared by the Arena and Match Day pages.
- md_css() / md_js(): the same entrance for Match Day's cards, which re-render on every point: a card plays its
  entrance the first time it is seen, not again on each re-render.
"""

from shuttle_reveal import SR_CSS, SR_JS

# the entrance: from below and behind, swinging in from its own side, a small overshoot, then flat
_DEAL = r"""
@keyframes m3-deal {
  0%   { opacity: 0; transform: perspective(1000px) translate3d(calc(var(--sr-x, -1) * 34px), 92px, -240px) rotateX(34deg) rotateY(calc(var(--sr-x, -1) * -18deg)); }
  55%  { opacity: 1; transform: perspective(1000px) translate3d(0, -8px, 24px) rotateX(-5deg) rotateY(calc(var(--sr-x, -1) * 2deg)); }
  80%  { transform: perspective(1000px) translate3d(0, 2px, 0) rotateX(1.2deg); }
  100% { transform: none; }
}
"""

M3_PAGE_CSS = r"""
/* moving between the Arena and Match Day pages: the old page falls back into the screen, the new one comes forward */
@view-transition { navigation: auto; }
@media (prefers-reduced-motion: no-preference) {
  ::view-transition-old(root) { animation: m3-vt-out .42s cubic-bezier(.4, 0, .2, 1) both; transform-origin: 50% 30%; }
  ::view-transition-new(root) { animation: m3-vt-in .6s cubic-bezier(.16, .84, .3, 1) both; transform-origin: 50% 30%; }
}
@keyframes m3-vt-out { to { opacity: 0; transform: perspective(1200px) translate3d(0, 30px, -220px) rotateX(10deg); } }
@keyframes m3-vt-in { from { opacity: 0; transform: perspective(1200px) translate3d(0, -20px, 160px) rotateX(-8deg); } }
@media (prefers-reduced-motion: reduce) { ::view-transition-group(*), ::view-transition-old(*), ::view-transition-new(*) { animation: none !important; } }
"""

M3_CSS = r"""
/* =====================================================================
   3D MOTION — every card deals in with depth, on every page, phones included
   ===================================================================== */
.ar-js .ar-reveal.is-in, .ar-js .bx-card.is-in, .ar-js .bx-findings li.is-in {
  animation: m3-deal .95s cubic-bezier(.2, .8, .25, 1) var(--d, 0ms) backwards; transform-origin: 50% 100%; }
.ar-js .ar-reveal.is-in.sr-r, .ar-js .bx-card.is-in.sr-r { --sr-x: 1; }
""" + _DEAL + r"""
/* section titles flip up when a page opens */
.bx.ar-swap > .bx-sec:not([hidden]) > h2 { animation: m3-title .8s cubic-bezier(.2, .85, .3, 1.15) both; transform-origin: 0 100%; }
@keyframes m3-title { from { opacity: 0; transform: perspective(700px) rotateX(-85deg) translateY(-6px); } }
/* a page opening: the whole page comes forward out of the screen (phones get the lighter version: cards still deal in) */
.bx.ar-swap > .bx-sec:not([hidden]) { animation: m3-swap .6s cubic-bezier(.16, .84, .3, 1) both; transform-origin: 50% 0; }
@keyframes m3-swap { from { opacity: 0; transform: perspective(1600px) translate3d(0, 40px, -160px) rotateX(7deg); } to { opacity: 1; transform: none; } }
@media (max-width: 760px), (pointer: coarse) {
  .bx.ar-swap > .bx-sec:not([hidden]) { animation: m3-swap-lite .45s ease-out both; }
  .ar-js .ar-reveal.is-in, .ar-js .bx-card.is-in, .ar-js .bx-findings li.is-in { animation-duration: .8s; }
}
@keyframes m3-swap-lite { from { opacity: 0; transform: translateY(18px); } }
/* scrolling away: in its last 260px on screen a card leans back and shrinks a little as it leaves the top
   (browsers with scroll-linked animation; tall tables stay flat while they are being read) */
.a7-grid, .bx-grid, .ar-lb, .tg-grid, .rc-ml, .bx-awards, .ob-grid { perspective: 1400px; }
@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    .ar-js .ar-reveal.is-in, .ar-js .bx-card.is-in {
      animation: m3-deal .95s cubic-bezier(.2, .8, .25, 1) var(--d, 0ms) backwards, m3-away linear both;
      animation-timeline: auto, view(); animation-range: normal, exit-crossing calc(100% - 260px) exit-crossing 100%; }
    @media (max-width: 760px), (pointer: coarse) {
      .ar-js .ar-reveal.is-in, .ar-js .bx-card.is-in { animation-duration: .8s, auto; }
    }
  }
}
@keyframes m3-away { from { scale: 1; rotate: x 0deg; translate: 0 0; } to { scale: .9; rotate: x 16deg; translate: 0 -18px; } }
@media (prefers-reduced-motion: reduce) {
  .ar-js .ar-reveal.is-in, .ar-js .bx-card.is-in, .ar-js .bx-findings li.is-in, .bx.ar-swap > .bx-sec:not([hidden]), .bx.ar-swap > .bx-sec:not([hidden]) > h2 { animation: none !important; }
}
""" + M3_PAGE_CSS

M3_JS = r"""
(() => {
if (matchMedia('(prefers-reduced-motion: reduce)').matches || !('IntersectionObserver' in window)) return;
// Every time a page (a group of [data-panel] sections) opens, its cards play the 3D entrance again as they
// scroll into view, not only the first time the page was seen.
const SEL = '.ar-reveal, .bx-card, .bx-findings li';
let k = 0, kT = 0;
const io = new IntersectionObserver((es) => {
  for (const e of es) {
    if (!e.isIntersecting) continue;
    const el = e.target; io.unobserve(el);
    el.style.setProperty('--d', (k++ % 6) * 70 + 'ms');
    clearTimeout(kT); kT = setTimeout(() => { k = 0; }, 200);
    // which side it swings in from: the half of the screen it sits in
    const r = e.boundingClientRect;
    el.classList.toggle('sr-r', r.left + r.width / 2 > innerWidth / 2);
    el.classList.add('is-in');
    el.dispatchEvent(new CustomEvent('ar:reveal', { bubbles: true }));
  }
}, { rootMargin: '0px 0px -6% 0px', threshold: 0.06 });
const rearm = (sec) => {
  sec.querySelectorAll(SEL).forEach((el) => {
    if (!el.classList.contains('is-in')) return;   // never shown yet: the page's own reveal handles it
    el.classList.remove('is-in'); io.observe(el);
  });
};
const main = document.querySelector('.bx') || document.body;
new MutationObserver((ms) => {
  for (const m of ms) {
    const s = m.target;
    if (s.hidden || !(s instanceof Element) || !s.matches('[data-panel]')) continue;
    rearm(s);
  }
}).observe(main, { subtree: true, attributes: true, attributeFilter: ['hidden'], attributeOldValue: false });
// the awards and other late blocks join the page's reveal list
document.querySelectorAll('.a7, .a7-roll').forEach((el) => el.classList.add('ar-reveal'));
})();
"""


def md_css():
    return r"""
/* 3D entrance for Match Day's cards (each plays once, not on every re-render) */
.m3w { opacity: 0; }
.m3i { animation: m3-deal .85s cubic-bezier(.2, .8, .25, 1) var(--d, 0ms) backwards; transform-origin: 50% 100%; }
.m3i.m3r { --sr-x: 1; }
""" + _DEAL + r"""
@media (prefers-reduced-motion: reduce) { .m3w { opacity: 1; } .m3i { animation: none; } }
""" + M3_PAGE_CSS + SR_CSS


def md_js():
    return SR_JS + r"""
(() => {
const app = document.getElementById('md-app');
if (!app || matchMedia('(prefers-reduced-motion: reduce)').matches || !('IntersectionObserver' in window)) return;
// a card's identity across re-renders: the match it shows, else its heading
const keyOf = (el) => el.dataset.now || el.dataset.card || (el.className.split(' ')[0] + '|' + (el.querySelector('h1, h2')?.textContent || '').trim().slice(0, 40));
const done = new Set();
let k = 0, kT = 0;
const play = (el) => {
  done.add(el.dataset.m3k);
  el.style.setProperty('--d', (k++ % 5) * 80 + 'ms');
  clearTimeout(kT); kT = setTimeout(() => { k = 0; }, 200);
  el.classList.remove('m3w'); el.classList.add('m3i');
  window.srFx?.(el);   // the shuttle, its landing and the IN call, as on the Arena page
  el.addEventListener('animationend', () => el.classList.remove('m3i'), { once: true });
};
const io = new IntersectionObserver((es) => {
  for (const e of es) {
    if (!e.isIntersecting) continue;
    io.unobserve(e.target);
    if (!done.has(e.target.dataset.m3k)) { const r = e.boundingClientRect; e.target.classList.toggle('m3r', r.left + r.width / 2 > innerWidth / 2); play(e.target); }
    else e.target.classList.remove('m3w');
  }
}, { rootMargin: '0px 0px -4% 0px', threshold: 0.05 });
const scan = () => {
  app.querySelectorAll('.md-hero, section.md-card, .md-now, .md-champ').forEach((el) => {
    if (el.dataset.m3k) return;
    const key = keyOf(el); el.dataset.m3k = key;
    if (done.has(key)) return;
    el.classList.add('m3w'); io.observe(el);
  });
};
let t = 0;
new MutationObserver(() => { if (!t) t = requestAnimationFrame(() => { t = 0; scan(); }); }).observe(app, { childList: true, subtree: true });
scan();
})();
"""
=======
"""3D motion for every page: cards deal in with depth as they scroll into view, every time a page is opened,
lean back as they scroll away, and moving between the Arena and Match Day pages is a 3D hand-over.

Only transform and opacity move (the compositor runs them, so phones stay smooth), each effect plays once per
appearance, and prefers-reduced-motion turns all of it off.

- M3_CSS / M3_JS: the Arena page (index.html). Loaded last, so this entrance replaces the earlier flat arc.
- M3_PAGE_CSS: the cross-page transition, shared by the Arena and Match Day pages.
- md_css() / md_js(): the same entrance for Match Day's cards, which re-render on every point: a card plays its
  entrance the first time it is seen, not again on each re-render.
"""

from shuttle_reveal import SR_CSS, SR_JS

# the entrance: from below and behind, swinging in from its own side, a small overshoot, then flat
_DEAL = r"""
@keyframes m3-deal {
  0%   { opacity: 0; transform: perspective(1000px) translate3d(calc(var(--sr-x, -1) * 34px), 92px, -240px) rotateX(34deg) rotateY(calc(var(--sr-x, -1) * -18deg)); }
  55%  { opacity: 1; transform: perspective(1000px) translate3d(0, -8px, 24px) rotateX(-5deg) rotateY(calc(var(--sr-x, -1) * 2deg)); }
  80%  { transform: perspective(1000px) translate3d(0, 2px, 0) rotateX(1.2deg); }
  100% { transform: none; }
}
"""

M3_PAGE_CSS = r"""
/* moving between the Arena and Match Day pages: the old page falls back into the screen, the new one comes forward */
@view-transition { navigation: auto; }
@media (prefers-reduced-motion: no-preference) {
  ::view-transition-old(root) { animation: m3-vt-out .42s cubic-bezier(.4, 0, .2, 1) both; transform-origin: 50% 30%; }
  ::view-transition-new(root) { animation: m3-vt-in .6s cubic-bezier(.16, .84, .3, 1) both; transform-origin: 50% 30%; }
}
@keyframes m3-vt-out { to { opacity: 0; transform: perspective(1200px) translate3d(0, 30px, -220px) rotateX(10deg); } }
@keyframes m3-vt-in { from { opacity: 0; transform: perspective(1200px) translate3d(0, -20px, 160px) rotateX(-8deg); } }
@media (prefers-reduced-motion: reduce) { ::view-transition-group(*), ::view-transition-old(*), ::view-transition-new(*) { animation: none !important; } }
"""

M3_CSS = r"""
/* =====================================================================
   3D MOTION — every card deals in with depth, on every page, phones included
   ===================================================================== */
.ar-js .ar-reveal.is-in, .ar-js .bx-card.is-in, .ar-js .bx-findings li.is-in {
  animation: m3-deal .95s cubic-bezier(.2, .8, .25, 1) var(--d, 0ms) backwards; transform-origin: 50% 100%; }
.ar-js .ar-reveal.is-in.sr-r, .ar-js .bx-card.is-in.sr-r { --sr-x: 1; }
""" + _DEAL + r"""
/* section titles flip up when a page opens */
.bx.ar-swap > .bx-sec:not([hidden]) > h2 { animation: m3-title .8s cubic-bezier(.2, .85, .3, 1.15) both; transform-origin: 0 100%; }
@keyframes m3-title { from { opacity: 0; transform: perspective(700px) rotateX(-85deg) translateY(-6px); } }
/* a page opening: the whole page comes forward out of the screen (phones get the lighter version: cards still deal in) */
.bx.ar-swap > .bx-sec:not([hidden]) { animation: m3-swap .6s cubic-bezier(.16, .84, .3, 1) both; transform-origin: 50% 0; }
@keyframes m3-swap { from { opacity: 0; transform: perspective(1600px) translate3d(0, 40px, -160px) rotateX(7deg); } to { opacity: 1; transform: none; } }
@media (max-width: 760px), (pointer: coarse) {
  .bx.ar-swap > .bx-sec:not([hidden]) { animation: m3-swap-lite .45s ease-out both; }
  .ar-js .ar-reveal.is-in, .ar-js .bx-card.is-in, .ar-js .bx-findings li.is-in { animation-duration: .8s; }
}
@keyframes m3-swap-lite { from { opacity: 0; transform: translateY(18px); } }
/* scrolling away: in its last 260px on screen a card leans back and shrinks a little as it leaves the top
   (browsers with scroll-linked animation; tall tables stay flat while they are being read) */
.a7-grid, .bx-grid, .ar-lb, .tg-grid, .rc-ml, .bx-awards, .ob-grid { perspective: 1400px; }
@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    .ar-js .ar-reveal.is-in, .ar-js .bx-card.is-in {
      animation: m3-deal .95s cubic-bezier(.2, .8, .25, 1) var(--d, 0ms) backwards, m3-away linear both;
      animation-timeline: auto, view(); animation-range: normal, exit-crossing calc(100% - 260px) exit-crossing 100%; }
    @media (max-width: 760px), (pointer: coarse) {
      .ar-js .ar-reveal.is-in, .ar-js .bx-card.is-in { animation-duration: .8s, auto; }
    }
  }
}
@keyframes m3-away { from { scale: 1; rotate: x 0deg; translate: 0 0; } to { scale: .9; rotate: x 16deg; translate: 0 -18px; } }
@media (prefers-reduced-motion: reduce) {
  .ar-js .ar-reveal.is-in, .ar-js .bx-card.is-in, .ar-js .bx-findings li.is-in, .bx.ar-swap > .bx-sec:not([hidden]), .bx.ar-swap > .bx-sec:not([hidden]) > h2 { animation: none !important; }
}
""" + M3_PAGE_CSS

M3_JS = r"""
(() => {
if (matchMedia('(prefers-reduced-motion: reduce)').matches || !('IntersectionObserver' in window)) return;
// Every time a page (a group of [data-panel] sections) opens, its cards play the 3D entrance again as they
// scroll into view, not only the first time the page was seen.
const SEL = '.ar-reveal, .bx-card, .bx-findings li';
let k = 0, kT = 0;
const io = new IntersectionObserver((es) => {
  for (const e of es) {
    if (!e.isIntersecting) continue;
    const el = e.target; io.unobserve(el);
    el.style.setProperty('--d', (k++ % 6) * 70 + 'ms');
    clearTimeout(kT); kT = setTimeout(() => { k = 0; }, 200);
    // which side it swings in from: the half of the screen it sits in
    const r = e.boundingClientRect;
    el.classList.toggle('sr-r', r.left + r.width / 2 > innerWidth / 2);
    el.classList.add('is-in');
    el.dispatchEvent(new CustomEvent('ar:reveal', { bubbles: true }));
  }
}, { rootMargin: '0px 0px -6% 0px', threshold: 0.06 });
const rearm = (sec) => {
  sec.querySelectorAll(SEL).forEach((el) => {
    if (!el.classList.contains('is-in')) return;   // never shown yet: the page's own reveal handles it
    el.classList.remove('is-in'); io.observe(el);
  });
};
const main = document.querySelector('.bx') || document.body;
new MutationObserver((ms) => {
  for (const m of ms) {
    const s = m.target;
    if (s.hidden || !(s instanceof Element) || !s.matches('[data-panel]')) continue;
    rearm(s);
  }
}).observe(main, { subtree: true, attributes: true, attributeFilter: ['hidden'], attributeOldValue: false });
// the awards and other late blocks join the page's reveal list
document.querySelectorAll('.a7, .a7-roll').forEach((el) => el.classList.add('ar-reveal'));
})();
"""


def md_css():
    return r"""
/* 3D entrance for Match Day's cards (each plays once, not on every re-render) */
.m3w { opacity: 0; }
.m3i { animation: m3-deal .85s cubic-bezier(.2, .8, .25, 1) var(--d, 0ms) backwards; transform-origin: 50% 100%; }
.m3i.m3r { --sr-x: 1; }
""" + _DEAL + r"""
@media (prefers-reduced-motion: reduce) { .m3w { opacity: 1; } .m3i { animation: none; } }
""" + M3_PAGE_CSS + SR_CSS


def md_js():
    return SR_JS + r"""
(() => {
const app = document.getElementById('md-app');
if (!app || matchMedia('(prefers-reduced-motion: reduce)').matches || !('IntersectionObserver' in window)) return;
// a card's identity across re-renders: the match it shows, else its heading
const keyOf = (el) => el.dataset.now || el.dataset.card || (el.className.split(' ')[0] + '|' + (el.querySelector('h1, h2')?.textContent || '').trim().slice(0, 40));
const done = new Set();
let k = 0, kT = 0;
const play = (el) => {
  done.add(el.dataset.m3k);
  el.style.setProperty('--d', (k++ % 5) * 80 + 'ms');
  clearTimeout(kT); kT = setTimeout(() => { k = 0; }, 200);
  el.classList.remove('m3w'); el.classList.add('m3i');
  window.srFx?.(el);   // the shuttle, its landing and the IN call, as on the Arena page
  el.addEventListener('animationend', () => el.classList.remove('m3i'), { once: true });
};
const io = new IntersectionObserver((es) => {
  for (const e of es) {
    if (!e.isIntersecting) continue;
    io.unobserve(e.target);
    if (!done.has(e.target.dataset.m3k)) { const r = e.boundingClientRect; e.target.classList.toggle('m3r', r.left + r.width / 2 > innerWidth / 2); play(e.target); }
    else e.target.classList.remove('m3w');
  }
}, { rootMargin: '0px 0px -4% 0px', threshold: 0.05 });
const scan = () => {
  app.querySelectorAll('.md-hero, section.md-card, .md-now, .md-champ').forEach((el) => {
    if (el.dataset.m3k) return;
    const key = keyOf(el); el.dataset.m3k = key;
    if (done.has(key)) return;
    el.classList.add('m3w'); io.observe(el);
  });
};
let t = 0;
new MutationObserver(() => { if (!t) t = requestAnimationFrame(() => { t = 0; scan(); }); }).observe(app, { childList: true, subtree: true });
scan();
})();
"""
>>>>>>> b8e4f2d55cd180a8699998f5c5288ec8bc085cdf
