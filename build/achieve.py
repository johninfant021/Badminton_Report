"""Achievements: 16 badges per player, each with a Bronze, Silver and Gold level.

Every count is run through the season match by match (tables.json), so each level also knows the day it was unlocked, and a
new match day unlocks levels by itself. Counts only grow, so a level stays unlocked (except 'Beat ...' if another player
takes over the most titles: it then counts wins against that player).
- home page: one row per player with all 16 badges, the closest next level and anything unlocked on the latest day;
- player report: the full badge wall with progress to the next level.
"""
from html import escape
from collections import defaultdict
import season_data as SD

LEVELS = [('Bronze', '#E0965A'), ('Silver', '#CFD8E6'), ('Gold', '#FFD23F')]

_I = {
    'trophy': '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/>',
    'flag': '<path d="M5 21V4"/><path d="M5 4h13l-2.5 4.5L18 13H5"/>',
    'sword': '<path d="m14.5 17.5 6-6V4h-7.5l-6 6"/><path d="m13 19 6-6M16 16l4 4"/><path d="M9.5 17.5 3.5 11.5V4H11l6 6"/><path d="m11 19-6-6M8 16l-4 4"/>',
    'fire': '<path d="M12 22c4 0 7-3 7-7 0-5-5-7-5-12-3 2-4 5-4 7-1-1-2-2-2-4-2 2-3 5-3 9 0 4 3 7 7 7z"/>',
    'crown': '<path d="M3 18h18l-1.5-9-4.5 4-3-7-3 7-4.5-4z"/><path d="M4 21h16"/>',
    'star': '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.8l6.1-.9z"/>',
    'skull': '<path d="M5 11a7 7 0 1 1 14 0c0 2.5-1 4-2.5 5v3h-9v-3C6 15 5 13.5 5 11z"/><circle cx="9.3" cy="11.5" r="1.3"/><circle cx="14.7" cy="11.5" r="1.3"/><path d="M10.5 19v-2M13.5 19v-2"/>',
    'bolt': '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
    'wall': '<path d="M4 5h16v14H4zM4 9.7h16M4 14.4h16M10 5v4.7M15 9.7v4.7M9 14.4V19"/>',
    'heart': '<path d="M3 12h4l2-6 4 13 3-9 1.5 2H21"/>',
    'clock': '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2M9 2h6"/>',
    'list': '<path d="M9 6h11M9 12h11M9 18h11"/><path d="m3.5 6 1 1L6 5"/><path d="M4 12h1M4 18h1"/>',
    'door': '<path d="M14 4h5v16h-5"/><path d="M3 12h11"/><path d="m10 8 4 4-4 4"/>',
    'hands': '<circle cx="8" cy="8" r="3.2"/><circle cx="16.5" cy="9" r="2.6"/><path d="M2.5 20a5.5 5.5 0 0 1 11 0M14.5 15a4.6 4.6 0 0 1 7 4"/>',
    'day': '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/><path d="m9 15 2 2 4-4"/>',
    'sum': '<path d="M4 20V11M10 20V5M16 20v-7M21 20H3"/>',
    'lock': '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
}


def ic(n, cls='ac-i'):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_I[n]}</svg>')


# key, name, icon, goals for Bronze / Silver / Gold, what counts ({n} = goal, {boss} = the player with the most titles)
DEFS = [
    ('titles', 'Champion', 'trophy', (1, 10, 25), 'Titles won'),
    ('finals', 'Finalist', 'flag', (5, 15, 30), 'Finals reached'),
    ('dynasty', 'Dynasty', 'crown', (2, 3, 5), 'Finals won in a row'),
    ('mates', 'Any partner', 'hands', (2, 4, 6), 'Different partners you won a title with'),
    ('wins', 'Win machine', 'sword', (25, 75, 150), 'Matches won'),
    ('run', 'On fire', 'fire', (3, 5, 10), 'Matches won in a row'),
    ('perfect', 'Perfect day', 'star', (1, 3, 5), 'Days with every match won (3 or more played)'),
    ('boss', 'Beat {boss}', 'skull', (5, 15, 30), 'Wins with {boss} on the other side'),
    ('demo', 'Demolition', 'bolt', (5, 15, 30), 'Wins by 10 points or more'),
    ('wall', 'Great wall', 'wall', (5, 15, 25), 'Wins letting in 10 points or fewer'),
    ('nerve', 'Nerves of steel', 'heart', (10, 25, 50), 'Wins by 3 points or fewer'),
    ('extra', 'Overtime', 'clock', (3, 6, 10), 'Wins that went past 21'),
    ('top', 'Table topper', 'list', (1, 5, 15), 'Days first in the qualifier table'),
    ('elim', 'Survivor', 'door', (5, 10, 20), 'Eliminators won'),
    ('days', 'Always there', 'day', (20, 35, 50), 'Match days played'),
    ('points', 'Point bank', 'sum', (2500, 4000, 5000), 'Points scored by your side'),
]
TOTAL = len(DEFS) * len(LEVELS)


def compute(T, P):
    """{player: [dict(key, name, icon, goals, what, cur, level 0-3, days [day each level was unlocked])]}"""
    MM = SD.matches(T)
    order = list(dict.fromkeys(m['day'] for m in MM))
    titles = {p: sum(1 for m in MM if m['stage'] == 'Final' and p in m['win']) for p in P}
    ranked = sorted(P, key=lambda p: -titles[p])
    seed = {(r['player'], r['day']): r['seed'] for r in T['daily'] if r['played']}
    out = {}
    for p in P:
        boss = next(q for q in ranked if q != p)   # the player with the most titles; that player chases the next one
        c = defaultdict(int); got = defaultdict(list); run = frun = 0; mates = set()

        def mark(day):
            for k, _n, _i, goals, _w in DEFS:
                while len(got[k]) < len(goals) and c[k] >= goals[len(got[k])]:
                    got[k].append(day)
        for d in order:
            mine = [m for m in MM if m['day'] == d and (p in m['win'] or p in m['lose'])]
            for m in mine:
                won = p in m['win']
                c['points'] += m['ws'] if won else m['ls']
                run = run + 1 if won else 0
                c['run'] = max(c['run'], run)
                if m['stage'] == 'Final':
                    c['finals'] += 1
                    frun = frun + 1 if won else 0
                    c['dynasty'] = max(c['dynasty'], frun)
                if not won:
                    continue
                gap = m['ws'] - m['ls']
                c['wins'] += 1
                c['boss'] += boss in m['lose']
                c['demo'] += gap >= 10
                c['wall'] += m['ls'] <= 10
                c['nerve'] += gap <= 3
                c['extra'] += m['ws'] > 21
                c['elim'] += m['stage'] == 'Eliminator'
                if m['stage'] == 'Final':
                    c['titles'] += 1
                    mates |= {q for q in m['win'] if q != p}
                    c['mates'] = len(mates)
            if mine:
                c['days'] += 1
                c['top'] += seed.get((p, d)) == 1
                c['perfect'] += len(mine) >= 3 and all(p in m['win'] for m in mine)
            mark(d)
        out[p] = [dict(key=k, name=n.format(boss=boss), icon=i, goals=g, what=w.format(boss=boss), cur=int(c[k]), level=len(got[k]), days=got[k]) for k, n, i, g, w in DEFS]
    return out


def _next(a):
    """(goal, left, share done between the last level and the next one) or None when Gold is reached."""
    if a['level'] >= len(LEVELS):
        return None
    goal = a['goals'][a['level']]
    return goal, goal - a['cur'], a['cur'] / goal


def _lv(a):
    return f'l{a["level"]}'


def _medal(a, new=False, title='', i=0):
    return f'<span class="ac-m {_lv(a)}{" new" if new else ""}" style="--i:{i}"{title}>{ic(a["icon"])}</span>'


def achieve_html(T, P, slug, col):
    """Home page: a row for every player, most levels first."""
    A = compute(T, P); last = T['matches'][-1]['day']
    n = {p: sum(a['level'] for a in A[p]) for p in P}
    gold = {p: sum(a['level'] == 3 for a in A[p]) for p in P}
    rows = []
    for p in sorted(P, key=lambda p: (-n[p], -gold[p], P.index(p))):
        med = ''.join(_medal(a, last in a['days'], f' title="{escape(a["name"])}: {LEVELS[a["level"] - 1][0] if a["level"] else "locked"} · {a["what"]}: {a["cur"]:,}"', i) for i, a in enumerate(A[p]))
        near = max((a for a in A[p] if _next(a)), key=lambda a: _next(a)[2], default=None)
        fresh = [f'{a["name"]} ({LEVELS[i][0]})' for a in A[p] for i, d in enumerate(a['days']) if d == last]
        nx = (f'<span class="ac-nx"><small>Closest</small><b>{escape(near["name"])} · {LEVELS[near["level"]][0]}</b><em>{near["cur"]:,} / {_next(near)[0]:,}</em></span>' if near else '')
        rows.append(
            f'<button type="button" class="ac-row" data-goto-player="{slug[p]}" data-goto-el="ach-{slug[p]}" style="--pc:{col(p)}" aria-label="{escape(p)}: {n[p]} of {TOTAL} levels unlocked. Open the badge wall">'
            f'<span class="ac-who"><img data-ph-avatar="{escape(p)}" alt=""><span><b>{escape(p)}</b><small>{n[p]} / {TOTAL} unlocked</small></span></span>'
            f'<span class="ac-bar"><u style="width:{100 * n[p] / TOTAL:.1f}%"></u></span>'
            f'<span class="ac-ms">{med}</span>{nx}'
            + (f'<span class="ac-new">New on {escape(last)}: {escape(", ".join(fresh))}</span>' if fresh else '') + '</button>')
    return (f'<section class="ar-block ac" id="achievements"><div class="ar-head"><p class="ar-eyebrow">{len(DEFS)} badges · 3 levels each</p><h2 class="ar-h">Achievements</h2></div>'
            f'<p class="ar-story">Every badge starts locked, then goes Bronze, Silver and Gold. Tap a player for the full badge wall.</p>'
            f'<div class="ac-key" aria-hidden="true"><span><i class="l0"></i>Locked</span>' + ''.join(f'<span><i class="l{i + 1}"></i>{t}</span>' for i, (t, _c) in enumerate(LEVELS)) + '</div>'
            f'<div class="ac-rows">{"".join(rows)}</div></section>')


def wall_html(T, P, p, slug):
    """Player report: all 16 badges with progress."""
    A = compute(T, P); last = T['matches'][-1]['day']
    n = sum(a['level'] for a in A[p])
    tiles = []
    for k, a in enumerate(A[p]):
        nx = _next(a); new = last in a['days']
        have = sum(1 for q in P if A[q][k]['level'] >= max(1, a['level']))
        pips = ''.join(f'<i class="{"on l" + str(i + 1) if a["level"] > i else ""}"></i>' for i in range(3))
        state = f'{LEVELS[a["level"] - 1][0]} since {a["days"][-1]}' if a['level'] else 'Locked'
        share = (f'{have} of {len(P)} players have {"this level" if a["level"] else "unlocked it"}')
        prog = (f'<span class="ac-p"><span><u style="width:{100 * nx[2]:.0f}%"></u></span><small><b>{a["cur"]:,}</b> / {nx[0]:,} for {LEVELS[a["level"]][0]}</small></span>' if nx
                else f'<span class="ac-p max"><span><u style="width:100%"></u></span><small><b>{a["cur"]:,}</b> · all levels done</small></span>')
        tiles.append(f'<li class="ac-t {_lv(a)}" title="{share}">{"<em class=ac-n>New</em>" if new else ""}{_medal(a)}'
                     f'<span class="ac-tx"><b>{escape(a["name"])}</b><small class="ac-st">{state}</small><small>{escape(a["what"])}</small></span><span class="ac-pips" aria-hidden="true">{pips}</span>{prog}</li>')
    return (f'<div class="ac-wall" id="ach-{slug[p]}"><div class="ac-wh"><h3>Achievements</h3><span><b>{n}</b> / {TOTAL} levels unlocked</span></div><ul>{"".join(tiles)}</ul></div>')


ACH_CSS = r"""
/* ================= achievements ================= */
.ac, .ac-wall { --l1: #E0965A; --l2: #CFD8E6; --l3: #FFD23F; }
.ac-m { --mc: #566074; position: relative; display: grid; place-items: center; width: 34px; height: 38px; flex: none; color: var(--mc); background: var(--mc); clip-path: polygon(50% 0, 100% 25%, 100% 75%, 50% 100%, 0 75%, 0 25%); }
.ac-m::before { content: ""; position: absolute; inset: 2px; clip-path: inherit; background: linear-gradient(160deg, color-mix(in srgb, var(--mc) 34%, #0B0F17), #0B0F17 75%); }
.ac-m .ac-i { position: relative; width: 52%; height: 52%; }
.ac-m.l0 { background: #2A3242; } .ac-m.l0::before { background: #0D121B; }
.l1 { --mc: var(--l1); } .l2 { --mc: var(--l2); } .l3 { --mc: var(--l3); }
.ac-key { display: flex; flex-wrap: wrap; gap: 6px 18px; font-size: 13px; color: var(--ar-mut); }
.ac-key span { display: inline-flex; align-items: center; gap: 7px; }
.ac-key i { width: 11px; height: 12px; background: var(--mc, #2A3242); clip-path: polygon(50% 0, 100% 25%, 100% 75%, 50% 100%, 0 75%, 0 25%); }
.ac-rows { display: grid; gap: 10px; }
.ac-row { display: grid; grid-template-columns: 190px minmax(0, 1fr) 210px; align-items: center; gap: 8px 20px; width: 100%; margin: 0; padding: 12px 18px; text-align: left; cursor: pointer; font: inherit; color: var(--ar-fg);
  border-radius: 18px; border: 1px solid var(--ar-line2); background: linear-gradient(90deg, color-mix(in srgb, var(--pc) 13%, #111722), #0D121B 42%); transition: transform .2s ease, border-color .2s ease; }
.ac-row:hover { transform: translateY(-2px); border-color: color-mix(in srgb, var(--pc) 60%, transparent); }
.ac-row:focus-visible { outline: 3px solid var(--ar-cyan); outline-offset: 2px; }
.ac-who { display: flex; align-items: center; gap: 12px; min-width: 0; }
.ac-who img { width: 46px; height: 46px; border-radius: 50%; object-fit: cover; border: 2px solid var(--pc); flex: none; }
.ac-who span { display: grid; gap: 3px; }
.ac-who b { font: 700 15px/1.1 var(--ar-h); }
.ac-who small, .ac-nx small { font-size: 12px; color: #A9B3C3; }
.ac-bar { grid-column: 1; height: 5px; border-radius: 9px; overflow: hidden; background: rgba(255, 255, 255, .1); }
.ac-bar u { display: block; height: 100%; border-radius: 9px; background: var(--pc); }
.ac-ms { grid-column: 2; grid-row: 1 / span 2; display: flex; flex-wrap: wrap; gap: 6px; }
.ac-m.new { animation: ac-pop 2.4s ease-in-out infinite; }
@keyframes ac-pop { 50% { transform: scale(1.14); } }
.ac-nx { grid-column: 3; grid-row: 1 / span 2; display: grid; gap: 2px; }
.ac-nx b { font-size: 13.5px; }
.ac-nx em { font-style: normal; font-size: 13px; color: var(--ar-lime); font-variant-numeric: tabular-nums; }
.ac-new { grid-column: 1 / -1; font-size: 13px; font-weight: 600; color: var(--ar-lime); }
.ac-wall { display: grid; gap: 14px; margin: 22px 0; scroll-margin-top: 150px; }
.ac-wh { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 6px 16px; }
.ac-wh h3 { margin: 0; font: 800 22px/1.1 var(--ar-h); }
.ac-wh span { font-size: 14px; color: #A9B3C3; } .ac-wh span b { color: var(--ar-lime); }
.ac-wall ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.ac-t { position: relative; display: grid; grid-template-columns: 52px minmax(0, 1fr); align-content: start; gap: 10px 12px; margin: 0; padding: 14px; border-radius: 18px; border: 1px solid color-mix(in srgb, var(--mc, #566074) 38%, transparent);
  background: linear-gradient(165deg, color-mix(in srgb, var(--mc, #566074) 12%, #111722), #0D121B 60%); }
.ac-t::before { content: none !important; }
.ac-t.l3 { box-shadow: 0 0 26px -10px var(--l3); }
.ac-t .ac-m { width: 52px; height: 58px; }
.ac-tx { display: grid; gap: 3px; align-content: start; }
.ac-tx b { font: 700 14px/1.2 var(--ar-h); padding-right: 34px; }
.ac-tx small { font-size: 12.5px; line-height: 1.35; color: #A9B3C3; }
.ac-tx .ac-st { font-weight: 700; color: var(--mc, #8993A4); }
.ac-t.l0 .ac-tx b { color: #C3CBD8; }
.ac-pips { position: absolute; right: 13px; top: 16px; display: flex; gap: 4px; }
.ac-pips i { width: 8px; height: 8px; border-radius: 50%; background: rgba(255, 255, 255, .14); } .ac-pips i.on { background: var(--mc); }
.ac-p { grid-column: 1 / -1; align-self: end; display: grid; gap: 5px; }
.ac-p > span { height: 6px; border-radius: 9px; overflow: hidden; background: rgba(255, 255, 255, .1); }
.ac-p u { display: block; height: 100%; border-radius: 9px; background: var(--ar-lime); } .ac-p.max u { background: var(--l3); }
.ac-p small { font-size: 12.5px; color: #A9B3C3; font-variant-numeric: tabular-nums; } .ac-p small b { color: var(--ar-fg); }
.ac-n { position: absolute; left: 10px; top: -8px; padding: 3px 8px; border-radius: 999px; font: 800 11px/1.1 var(--m-body); color: #0A0E14; background: var(--ar-lime); z-index: 1; }
/* as a row or tile comes in, its badges pop up one after another and its bar fills */
.ar-js .ac-row.is-in .ac-m:not(.new) { animation: ac-in .45s cubic-bezier(.2, .9, .3, 1.4) calc(var(--d, 0ms) + var(--i) * 35ms + .25s) backwards; }
.ar-js .ac-row.is-in .ac-bar u, .ar-js .ac-t.is-in .ac-p u { transform-origin: 0 50%; animation: ac-fill 1s cubic-bezier(.2, .8, .25, 1) calc(var(--d, 0ms) + .3s) backwards; }
.ar-js .ac-t.is-in .ac-m { animation: ac-in .5s cubic-bezier(.2, .9, .3, 1.4) calc(var(--d, 0ms) + .3s) backwards; }
@keyframes ac-in { from { opacity: 0; transform: scale(.3) rotate(-40deg); } }
@keyframes ac-fill { from { transform: scaleX(0); } }
@media (max-width: 1100px) { .ac-wall ul { grid-template-columns: repeat(2, minmax(0, 1fr)); } .ac-row { grid-template-columns: 170px minmax(0, 1fr); } .ac-nx { grid-column: 1 / -1; grid-row: auto; display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 8px; } }
@media (max-width: 640px) {
  .ac-row { grid-template-columns: minmax(0, 1fr); gap: 10px; padding: 14px; }
  .ac-ms { grid-column: 1; grid-row: auto; display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); gap: 6px 5px; justify-items: center; }
  .ac-wall ul { gap: 10px; }
  .ac-t { grid-template-columns: minmax(0, 1fr); grid-template-rows: auto 1fr auto; gap: 8px; padding: 12px; border-radius: 16px; }
  .ac-t .ac-m { width: 38px; height: 42px; }
  .ac-tx b { padding-right: 0; }
}
@media (prefers-reduced-motion: reduce) { .ac .ac-m, .ac-wall .ac-m, .ac-bar u, .ac-p u { animation: none !important; } .ac-row { transition: none; } }
"""
