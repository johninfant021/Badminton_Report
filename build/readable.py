<<<<<<< HEAD
"""Readable layer, loaded last: minimum text sizes and phone-sized tap targets.

- all-caps labels (table headers, tags, small captions) at least 11px: capitals read about as large as
  12px lower case, and 11px keeps the tables from getting much wider on phones;
- ordinary small text at least 12px;
- on touch screens, buttons that were 24-34px tall are at least 40px (44px for the menu button).
Only the specific small elements found by measuring the page are named, so nothing larger shrinks.
"""

READ_CSS = r"""
/* =====================================================================
   READABLE — minimum text sizes and tap targets
   ===================================================================== */
/* all-caps labels: at least 11px */
/* "html body" makes these win over the more specific rules in earlier layers */
html body .bx-sort,
html body .bx-table thead th,
html body .bx-table thead th .bx-sort,
html body .bx-table th,
html body .rc-t th,
html body .rc-m-l,
html body .rc-res,
html body .ar-card-g small,
html body .bx-card-head .bx-tag,
html body .es-chip small,
html body .bx-sw dt,
html body .bx-stats dt,
html body .bx-awards dt,
html body .af-stats small,
html body .jb-in button,
html body .ar-aw-l,
html body .fold-b,
html body .rc-hl-i small,
html body .ar-id small,
html body .sk-tabs button,
html body .rc-pi small,
html body .ar-ovr small,
html body .wp-fab small,
html body .ar-form10 i,
html body .bx-callout span,
html body .pr-actions button,
html body .ar-topcard-tx span,
html body .bx-pn-b span,
html body .vs-pick small,
html body .pr-team small { font-size: 11px !important; }
/* ordinary small text: at least 12px */
html body .sk-tot small,
html body .sk-n small,
html body .es-who small,
html body .ar-bdg,
html body .bx-pk-stat b,
html body .ar-aw-why,
html body .es-key,
html body .es-tile small,
html body .vs-meets { font-size: 12px !important; }

/* touch screens: comfortable tap targets */
@media (pointer: coarse), (max-width: 760px) {
  .bx-sort { min-height: 40px; }
  .ar-seg-ctl button, .fold-b, .jb-in button { min-height: 40px; }
  .rc-pl button { min-height: 36px; }
  .pr-mode button, .vs-swap { min-height: 40px; }
  .bx-jump { display: inline-flex; align-items: center; min-height: 36px; }
  .sk-more > summary { min-height: 40px; display: flex; align-items: center; }
  .ar-burger { width: 44px !important; height: 44px !important; }
  .ar-nav-in > .ar-mdlink { min-width: 40px; height: 40px !important; }
}
/* phones: the menu button never shrinks; the logo gives way instead, so all three fit on narrow screens */
.ar-burger, .ar-nav-in > .ar-mdlink { flex: none; }
@media (max-width: 520px) {
  .ar-nav-in { gap: 10px; }
  .ar-logo { flex: 0 1 auto; min-width: 0; overflow: hidden; }
}
@media (max-width: 380px) {
  .ar-logo { letter-spacing: .08em; gap: 8px; }
}
@media (max-width: 340px) {
  .ar-logo { font-size: 12.5px; letter-spacing: .05em; }
}
"""
=======
"""Readable layer, loaded last: minimum text sizes and phone-sized tap targets.

- all-caps labels (table headers, tags, small captions) at least 11px: capitals read about as large as
  12px lower case, and 11px keeps the tables from getting much wider on phones;
- ordinary small text at least 12px;
- on touch screens, buttons that were 24-34px tall are at least 40px (44px for the menu button).
Only the specific small elements found by measuring the page are named, so nothing larger shrinks.
"""

READ_CSS = r"""
/* =====================================================================
   READABLE — minimum text sizes and tap targets
   ===================================================================== */
/* all-caps labels: at least 11px */
/* "html body" makes these win over the more specific rules in earlier layers */
html body .bx-sort,
html body .bx-table thead th,
html body .bx-table thead th .bx-sort,
html body .bx-table th,
html body .rc-t th,
html body .rc-m-l,
html body .rc-res,
html body .ar-card-g small,
html body .bx-card-head .bx-tag,
html body .es-chip small,
html body .bx-sw dt,
html body .bx-stats dt,
html body .bx-awards dt,
html body .af-stats small,
html body .jb-in button,
html body .ar-aw-l,
html body .fold-b,
html body .rc-hl-i small,
html body .ar-id small,
html body .sk-tabs button,
html body .rc-pi small,
html body .ar-ovr small,
html body .wp-fab small,
html body .ar-form10 i,
html body .bx-callout span,
html body .pr-actions button,
html body .ar-topcard-tx span,
html body .bx-pn-b span,
html body .vs-pick small,
html body .pr-team small { font-size: 11px !important; }
/* ordinary small text: at least 12px */
html body .sk-tot small,
html body .sk-n small,
html body .es-who small,
html body .ar-bdg,
html body .bx-pk-stat b,
html body .ar-aw-why,
html body .es-key,
html body .es-tile small,
html body .vs-meets { font-size: 12px !important; }

/* touch screens: comfortable tap targets */
@media (pointer: coarse), (max-width: 760px) {
  .bx-sort { min-height: 40px; }
  .ar-seg-ctl button, .fold-b, .jb-in button { min-height: 40px; }
  .rc-pl button { min-height: 36px; }
  .pr-mode button, .vs-swap { min-height: 40px; }
  .bx-jump { display: inline-flex; align-items: center; min-height: 36px; }
  .sk-more > summary { min-height: 40px; display: flex; align-items: center; }
  .ar-burger { width: 44px !important; height: 44px !important; }
  .ar-nav-in > .ar-mdlink { min-width: 40px; height: 40px !important; }
}
/* phones: the menu button never shrinks; the logo gives way instead, so all three fit on narrow screens */
.ar-burger, .ar-nav-in > .ar-mdlink { flex: none; }
@media (max-width: 520px) {
  .ar-nav-in { gap: 10px; }
  .ar-logo { flex: 0 1 auto; min-width: 0; overflow: hidden; }
}
@media (max-width: 380px) {
  .ar-logo { letter-spacing: .08em; gap: 8px; }
}
@media (max-width: 340px) {
  .ar-logo { font-size: 12.5px; letter-spacing: .05em; }
}
"""
>>>>>>> b8e4f2d55cd180a8699998f5c5288ec8bc085cdf
