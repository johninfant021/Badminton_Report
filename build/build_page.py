XLSX = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', 'badminton-scores.xlsx')
import json, os
import numpy as np
from html import escape

T = json.load(open('tables.json'))
md = json.load(open('model.json'))
rd = json.load(open('report_data.json'))
M, days = md['M'], md['days']
P = ['Anto', 'Jothi Sai', 'John', 'Pawan', 'Dinesh', 'Pratap', 'Bhanu']
SLUG = {'Anto': 'anto', 'Jothi Sai': 'jothi', 'John': 'john', 'Pawan': 'pawan', 'Dinesh': 'dinesh', 'Pratap': 'pratap', 'Bhanu': 'bhanu'}
PL = {x['player']: x for x in T['players']}
E = {x['player']: x for x in T['estimates']}
PR = {x['player']: x for x in T['pressure']}
WK = {}
for w in T['weekly']:
    WK.setdefault(w['player'], []).append(w)
PART = {}
for x in T['partners']:
    PART.setdefault(x['player'], []).append(x)
OPP = {}
for x in T['opponents']:
    OPP.setdefault(x['player'], []).append(x)
BAND = {x['key']: x for x in T['bands']}
PAIRS = {x['key']: x for x in T['pairs']}
OUT = 'dash/data'

MINUS = '−'


def pct(x, d=1):
    return f'{x * 100:.{d}f}%'


def sg(x, d=2):
    return f'{x:+.{d}f}'.replace('-', MINUS)


def num(x, d=0):
    return (f'{x:,.{d}f}' if d else f'{int(round(x)):,}').replace('-', MINUS)


facts = {}


def _rel(p, even=False):
    """How the last 20 compare with the season, in words (0.3 points a match either way counts as level)."""
    d = PL[p]['recent_dpm'] - PL[p]['dpm']
    return ('below even' if even else 'below') if d < -0.3 else ('above' if d > 0.3 else 'in line with')


def _wdays(wk):
    return len({m['day'] for m in M if m['wk'] == wk})


def _steady():
    """Who is steadiest week to week, as a sentence or a clause after the day-to-day spread."""
    d = min(P, key=lambda q: E[q]['daily_sd']); w = sorted(P, key=lambda q: E[q]['weekly_x'])
    if w[0] == d:
        return (f'{d} is also the steadiest week to week ({E[d]["weekly_sd"]:.2f}, {w[1]} next at {E[w[1]]["weekly_sd"]:.2f}).' if E[d]['weekly_sd'] != E[w[1]]['weekly_sd']
                else f'{d} is also the steadiest week to week, by a hair over {w[1]} (both {E[d]["weekly_sd"]:.2f}).')
    return f'{w[0]} is the steadiest week to week ({E[w[0]]["weekly_sd"]:.2f}).'


def _pdays(p, wks):
    return len({m['day'] for m in M if m['wk'] in wks and (p in m['A'] or p in m['B'])})


CL = sorted(P, key=lambda p: -PR[p]['clutch_x'])   # pressure order: close-match plus knockout wins above expectation


def _vsx(v):
    return 'well above expectation' if v >= 2 else 'above expectation' if v > .3 else 'well below expectation' if v <= -2 else 'below expectation' if v < -.3 else 'as expected'


def _vs3(v):
    """A wins-against-expectation figure in words; half a win either way is 'about as expected'."""
    a = abs(v); d = 'above' if v > 0 else 'below'
    return 'about as expected' if a < .5 else f'a little {d} expectation' if a < 2 else f'{"well " if a >= 4 else ""}{d} expectation'


def _worst_full_week(p, wk):
    """True when p's week has the lowest adjusted figure of any full week (8+ matches) by anyone but Bhanu."""
    w = [x for x in T['weekly'] if x['P'] >= 8 and x['player'] != 'Bhanu']
    m = min(w, key=lambda x: x['adj'])
    return (m['player'], m['week']) == (p, wk)


def _goal(cur, base, step, fmt):
    """A target that is always beyond the season figure: starts at `base` and moves on by `step` while it is already met."""
    g = base
    while (round(cur, 3) >= round(g, 3)) if step > 0 else (round(cur, 3) <= round(g, 3)):
        g += step
    return fmt(g)


def _clpos(p):
    i = CL.index(p)
    return 'the best pressure player in the group' if i == 0 else (f'second only to {CL[0]} under pressure' if i == 1 else f'{["", "", "third", "fourth", "fifth", "sixth", "seventh"][i]} under pressure')


LW = max(m['wk'] for m in M)   # latest week
W8ON = range(8, LW + 1)


def _fin_since8(p, i=None):
    w = [wk_finals(p, k) for k in W8ON]
    return sum(sum(x) for x in w) if i is None else sum(x[i] for x in w)


_DLY = sorted(T['daily'], key=lambda r: r['day_index'])
_NW = {1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine', 10: 'ten'}


def _title_run(p, since):
    """(won, played, 'W8 D2 with Jothi Sai, ...', ['W9 D2', ...]) over every final from `since` on."""
    won, miss, n = {}, [], 0
    on = False
    for m in M:
        if SH(m['day']) == since:
            on = True
        if not on or m['stage'] != 'Final':
            continue
        n += 1
        side = m['A'] if m['sa'] > m['sb'] else m['B']
        if p in side:
            won.setdefault(next(q for q in side if q != p), []).append(SH(m['day']))
        else:
            miss.append(SH(m['day']))
    # dicts keep insertion order, so partners come in the order of their first title ('W10' would sort before 'W8')
    return sum(len(v) for v in won.values()), n, ', '.join(f'{_and(v)} with {q}' for q, v in won.items()), miss


def _upl(p):
    """'four of six partners; Dinesh and Bhanu the exceptions': partners who do better with p than without."""
    v = {r['partner']: r['uplift'] for r in T['partners'] if r['player'] == p}
    bad = [q for q in P if q in v and v[q] <= 0]
    up = len(v) - len(bad)
    if not up:
        return 'none of the partners'
    return (f'all {_NW[len(v)]} partners' if not bad else f'{_NW.get(up, "none")} of {_NW[len(v)]} partners; {_and(bad)} the exception{"s" if len(bad) > 1 else ""}')


# best and worst weeks count full weeks only (8+ matches), the same rule as the week-by-week list,
# so a one-day week does not top the table
def _best_wk(p):
    return max((w for w in T['weekly'] if w['player'] == p and w['P'] >= 8), key=lambda w: w['adj'])['week']


def _worst_wks(p, k=3):
    return [w['week'] for w in sorted((w for w in T['weekly'] if w['player'] == p and w['P'] >= 8), key=lambda w: w['adj'])[:k]]


def _c3z(p):
    return PR[p]['c3_vs'] / PR[p]['c3_sd']


_NUMW = {0: 'no', 1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine', 10: 'ten'}


def _and(xs):
    xs = [str(v) for v in xs]
    return xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' and ' + xs[-1]


_ORDW = {8: 'eighth', 9: 'ninth', 10: 'tenth', 11: 'eleventh', 12: 'twelfth', 13: 'thirteenth', 14: 'fourteenth', 15: 'fifteenth'}


def _finals(p, wk_from=1):
    """Every final p played, week wk_from on, oldest first: (day 'W11 D1', won, partner, 'a–b' from p's side, opponents)."""
    out = []
    for m in M:
        if m['stage'] != 'Final' or m['wk'] < wk_from or not (p in m['A'] or p in m['B']):
            continue
        mine, other = (m['A'], m['B']) if p in m['A'] else (m['B'], m['A'])
        f, a = (m['sa'], m['sb']) if p in m['A'] else (m['sb'], m['sa'])
        out.append((SH(m['day']), f > a, next(q for q in mine if q != p), f'{f}–{a}', ' + '.join(other)))
    return out


def _fin_won(p, wk_from=1):
    return [d for d, won, *_ in _finals(p, wk_from) if won]


def _grouped(p, ds):
    """'W9 D2 with Jothi Sai and W10 D2 and W11 D1 with Anto' for finals p won on days ds."""
    part = {d: q for d, won, q, *_ in _finals(p) if won}
    out = []
    for d in ds:
        if out and out[-1][1] == part[d]:
            out[-1][0].append(d)
        else:
            out.append([[d], part[d]])
    return _and(f'{_and(g)} with {q}' for g, q in out)


def _fins_after(p, after):
    """', then lost the W11 D1 final with Pratap (17–21)' for each final after day `after` (SH form)."""
    ds = [SH(d) for d in days]
    return ''.join(f', then {"won" if won else "lost"} the {d} final with {q} ({sc})' for d, won, q, sc, _ in _finals(p) if ds.index(d) > ds.index(after))


def _lvl(rec):
    """'9–11' -> 'just below level'."""
    w, l = (int(v) for v in rec.split('–'))
    return 'level' if w == l else ('just below level' if l - w <= 2 else 'below level') if l > w else ('just above level' if w - l <= 2 else 'above level')


def _trend_word(p):
    t = E[p]['trend21']
    return 'flat' if abs(t) < 0.5 else ('slightly falling' if t < 0 else 'slightly rising')


def _absent(d):
    return [q for q in P if not any(q in m['A'] or q in m['B'] for m in M if m['day'] == d)]


def _db_since(after='W10 Day 2'):
    """Dinesh + Bhanu as partners after `after`: '; W11 D1 brought the pair’s first win, ...'."""
    out, wins_before = [], sum(1 for m in M if days.index(m['day']) <= days.index(after) and ({'Dinesh', 'Bhanu'} <= set(m['A']) and m['sa'] > m['sb'] or {'Dinesh', 'Bhanu'} <= set(m['B']) and m['sb'] > m['sa']))
    for m in M:
        if days.index(m['day']) <= days.index(after):
            continue
        for mine, other, f, a in ((m['A'], m['B'], m['sa'], m['sb']), (m['B'], m['A'], m['sb'], m['sa'])):
            if {'Dinesh', 'Bhanu'} <= set(mine):
                what = f'the {SH(m["day"])} eliminator' if m['stage'] == 'Eliminator' else (f'the {SH(m["day"])} final' if m['stage'] == 'Final' else f'{m["label"].lower()} of {SH(m["day"])}')
                first = f > a and wins_before == 0 and not any('won' in o for o in out)
                out.append(f'{"won" if f > a else "lost"} {what} {f}–{a} {"over" if f > a else "to"} {" + ".join(other)}{", the pair’s first win" if first else ""}')
    return ('; since then the pair ' + ', then '.join(out)) if out else ''


def _cur_ahead(a, b):
    a, b = sorted([a, b], key=lambda q: -E[q]['recent_adj'])
    return f'{a} is ahead on current level ({PF_[a]["radj"]} against {PF_[b]["radj"]}).'


def _pr_since():
    """Pratap after the W9 D4 title: finals since, and a qualifier topped on the latest day."""
    later = [(d, won, q, sc) for d, won, q, sc, _ in _finals('Pratap', 10)]
    bits = [f'{"won" if won else "lost"} the {d} final with {q} ({sc})' for d, won, q, sc in later]
    for i, (d, won, q, sc) in enumerate(later):
        if _seed('Pratap', d) == 1:
            bits[i] = f'topped the {d} qualifier before {"winning" if won else "losing"} the final with {q} ({sc})'
    return ('; since then Pratap ' + _and(bits)) if bits else ''


def _dayline(p, d):
    """'topped the qualifier and lost the final with Pawan (19–21)' / 'went 2–3 without reaching the final': p on day d."""
    rr = next((x for x in _DLY if x['player'] == p and SH(x['day']) == SH(d) and x['played']), None)
    if not rr:
        return ''
    f = [x for x in _finals(p) if x[0] == SH(d)]; parts = []
    if rr['seed'] == 1:
        parts.append('topped the qualifier')
    if f:
        parts.append(f'{"won" if f[0][1] else "lost"} the final with {f[0][2]} ({f[0][3]})')
    else:
        parts.append(f'went {rr["W"]}–{rr["L"]} without reaching the final')
    return _and(parts)


def _wrate(p, w):
    rows = [x for x in _DLY if x['player'] == p and x['played'] and x['week'] == w]
    n = sum(x['W'] + x['L'] for x in rows)
    return sum(x['W'] for x in rows) / n if n else None


def _later_weeks(p, w0):
    """', and Week 10 (6–4) was better still, though Week 11 so far (4–6) dropped back': p's weeks after w0 against w0's win rate."""
    base = _wrate(p, w0); up, down = [], []
    for w in range(w0 + 1, LW + 1):
        if _wrate(p, w) is None:
            continue
        lab = f"Week {w}{' so far' if w == LW and _wdays(w) < 3 else ''} ({week_fact(p, w, 'rec')})"
        (up if _wrate(p, w) > base else down).append(lab)
    out = ''
    if up:
        out += f', and {_and(up)} {"were" if len(up) > 1 else "was"} better still'
    if down:
        out += f'{", though " if up else ", but "}{_and(down)} dropped back'
    return out


def _half(p):
    """1 / -1 / 0: the second-half estimate is clearly above, clearly below or about level with the first (0.25 a match)."""
    c = E[p]['change']
    return 1 if c >= 0.25 else -1 if c <= -0.25 else 0


def _half_word(p, up='rose', down='fell', flat='is about level'):
    return {1: up, -1: down, 0: flat}[_half(p)]


def _titles_last(p, n=20):
    """Titles p won within p's last n matches."""
    mine = [m for m in M if p in m['A'] or p in m['B']][-n:]
    return sum(m['stage'] == 'Final' and (m['sa'] > m['sb']) == (p in m['A']) for m in mine)


def _gain_word(p):
    """'by far the largest gain' / 'the largest gain' / 'the second-largest gain, just behind Jothi Sai (+0.61)'."""
    order = sorted(P, key=lambda q: -E[q]['change'])
    if order[0] == p:
        return 'by far the largest gain' if E[p]['change'] - E[order[1]]['change'] > .3 else 'the largest gain'
    if order.index(p) < 3:
        return f'the {"second" if order[1] == p else "third"}-largest gain, just behind {order[0]} ({sg(E[order[0]]["change"])})'
    return 'a gain'


def _perfect_line(p):
    """'W10 D2 was a perfect day: five wins from five.' while it is p's latest day; later: what has followed it."""
    rows = [x for x in _DLY if x['player'] == p and x['played']]
    pf = [x for x in rows if x['P'] >= 4 and x['W'] == x['P']]
    if not pf:
        return ''
    d = pf[-1]; nw = lambda n: _NW.get(n, str(n))
    later = [x for x in rows if x['day_index'] > d['day_index']]
    if not later:
        return f'{SH(d["day"])} was a perfect day: {nw(d["W"])} wins from {nw(d["P"])}. '
    W, L, T = sum(x['W'] for x in later), sum(x['L'] for x in later), sum(1 for x in later if x['title'])
    tt = ('' if not T else f', with {"both" if T == len(later) == 2 else "all " + nw(T) if T == len(later) else nw(T)} title{"s" if T > 1 else ""}' if len(later) > 1
          else ', with the title' if T else '')
    return (f'After a perfect {SH(d["day"])} ({nw(d["W"])} from {nw(d["P"])}), Anto went {W}–{L} on '
            f'{_and([SH(x["day"]) for x in later])}{tt}. ').replace('Anto', p)


# Pratap or Dinesh away for several match days (the Offline tag): the lines about the two must not say both are reaching finals
import season_data as _SD
_AWAY_T = ' and '.join(f'{q} has not played since {o[0]}' for q, o in _SD.offline(T).items() if q in ('Pratap', 'Dinesh'))


def _fifth_li(x):
    """Prediction for fifth place between Pratap and Dinesh, from the resampled rank chances."""
    c = {q: md['rankprob'][q][4] for q in ('Pratap', 'Dinesh')}
    lead, other = sorted(c, key=lambda q: -c[q])
    head = 'Fifth is a coin flip' if c[lead] < .65 else f'{lead} is favourite for fifth'
    gap = E['Pratap']['adj'] - E['Dinesh']['adj']
    seas = ('Pratap and Dinesh are level on season estimate' if abs(gap) < .25 else f'{"Pratap" if gap > 0 else "Dinesh"} is ahead on season estimate') + f' ({x["Pratap"]["adj"]} against {x["Dinesh"]["adj"]})'
    rg = PL['Pratap']['recent_dpm'] - PL['Dinesh']['recent_dpm']
    rec = 'about level' if abs(rg) < .5 else f'in {"Pratap" if rg > 0 else "Dinesh"}’s favour'
    shared = [d for d, won, q, *_ in _finals('Pratap') if q == 'Dinesh' and not won]
    tog = f'; the two lost the {_and(shared)} final{"s" if len(shared) > 1 else ""} together' if shared else ''
    return (f'<li><b>{head}.</b> {seas}; {_cur_ahead("Dinesh", "Pratap")[:-1]}, the last {K("recentN")} are {rec} '
            f'(Pratap {x["Pratap"]["rrec"]} at {x["Pratap"]["rdpm"]} per match, Dinesh {x["Dinesh"]["rrec"]} at {x["Dinesh"]["rdpm"]})'
            + (f'. {_AWAY_T}. Titles since Week 9: Pratap' if _AWAY_T else ', and both are reaching finals again (Pratap won')
            + f' {_and(_fin_won("Pratap", 9))}, Dinesh {_and(_fin_won("Dinesh", 9))}{tog}{"" if _AWAY_T else ")"}. '
            f'The simulated seasons give {lead} {pct(c[lead], 0)} and {other} {pct(c[other], 0)} of finishing fifth.</li>')


def _days_after(p, d0):
    """Days after d0 that p played, oldest first."""
    i0 = next(x['day_index'] for x in _DLY if SH(x['day']) == SH(d0))
    return [x['day'] for x in _DLY if x['player'] == p and x['played'] and x['day_index'] > i0]


def _wk_story(p, w):
    """'Week 11 so far (3–3) brought a W11 D2 final lost with Jothi Sai (19–21)' for p's week w."""
    fs = [x for x in _finals(p) if x[0].startswith(f'W{w} ')]
    so = ' so far' if w == LW and _wdays(w) < 3 else ''
    bits = [f'the {d} title with {q} ({sc})' if won else f'a {d} final lost with {q} ({sc})' for d, won, q, sc, _ in fs]
    return f'Week {w}{so} ({week_fact(p, w, "rec")}) ' + (f'brought {_and(bits)}' if bits else 'brought no final')


def _seed(p, d):
    return next((r['seed'] for r in _DLY if r['player'] == p and r['day'] == d and r['played']), None)


def F(key, text, kind, basis):
    text = str(text)
    if key in facts and facts[key]['text'] != text:
        raise ValueError(f'fact {key} redefined: {facts[key]["text"]} vs {text}')
    facts[key] = dict(key=key, text=text, kind=kind, basis=basis)
    return f'<b data-draw="f" data-source="facts" data-field="text" data-where="key={key}">—</b>'


def fm(key, text, basis):
    return F(key, text, 'measured', basis)


def fe(key, text, basis):
    return F(key, text, 'estimate', basis)


def K(name):
    return f'<b data-draw="k" data-k="{name}">—</b>'


def V(src, field, where, fmt):
    return f'<span class="n" data-draw="v" data-source="{src}" data-field="{field}" data-where="{escape(where)}" data-fmt="{fmt}">—</span>'


def tag(kind):
    return f'<span class="bx-tag bx-tag-{kind}">{"Measured" if kind == "m" else "Estimate"}</span>'


# ---------------------------------------------------------------- global facts
N = len(M)
nd = len(days)
NWK = len({m['wk'] for m in M})
H1N = nd // 2
SH = lambda d: ('W1 ' + d.replace('Day ', 'D')) if not d.startswith('W') else d.replace('Day ', 'D')
_ODD = [m for m in M if max(m['sa'], m['sb']) > 21 and abs(m['sa'] - m['sb']) != 2]
ODDT = _and(f"{max(m['sa'], m['sb'])}–{min(m['sa'], m['sb'])} ({SH(m['day'])} {m['label'].lower()})" for m in _ODD)
_AT = _title_run('Anto', 'W8 D2')
_DAYOF = {SH(d): d for d in days}; N_DAYS = len(days)   # 'W14 D1' -> the tab name
_cur3 = max(('John', 'Pawan'), key=lambda q: E[q]['recent_adj'])   # third on current level
_SLUMP = max(P, key=lambda q: PL[q]['dpm'] - PL[q]['recent_dpm'])   # biggest drop of the last matches against the season
_days_idx = lambda d: next(x['day_index'] for x in _DLY if SH(x['day']) == SH(d))
# Dinesh's latest run of finals (two or more days in a row); _DS_END = the day it stopped, if it has
_rows = [r for r in _DLY if r['player'] == 'Dinesh' and r['played']]
_runs, _cur = [], []
for _i, _r in enumerate(_rows):
    if _r['final']:
        _cur.append(_i)
    elif _cur:
        _runs.append(_cur); _cur = []
if _cur:
    _runs.append(_cur)
_won_d = set(_fin_won('Dinesh'))   # the run told is the latest one of two or more finals with a title in it
# the text is written around the six-final run from W9 D2 (2026-12-23: W14 D1-D2 began a new two-final run, which then
# took over and broke it); later finals are told after it as "back in the final on ..."
_run = next((x for x in _runs if any(SH(_rows[i]['day']) == 'W9 D2' for i in x)), None) or \
    next((x for x in reversed(_runs) if len(x) >= 2 and any(SH(_rows[i]['day']) in _won_d for i in x)),
         next((x for x in reversed(_runs) if len(x) >= 2), _runs[-1] if _runs else []))
_DS = [_rows[i]['day'] for i in _run]
_DS_END = _rows[_run[-1] + 1] if _run and _run[-1] + 1 < len(_rows) else None
_DS_BACK = [f for f in _finals('Dinesh') if _DS_END and _days_idx(f[0]) > _days_idx(_DS_END['day'])]
_DS_STOP = f', a run that ended on {SH(_DS_END["day"])} ({_DS_END["W"]}–{_DS_END["L"]}, no final)' if _DS_END else ''
_DS_BACKT = ''.join(f'; back in the final on {d}, Dinesh {"won" if w else "lost"} it with {q} ({sc})' for d, w, q, sc, _ in _DS_BACK)
_JS_DIP = PL['Jothi Sai']['dpm'] - PL['Jothi Sai']['recent_dpm'] > 1   # last matches a full point a match below the season
_PW_T = [d for d in _fin_won('Pawan', 11)]   # Pawan titles after the slow Week 10
_DS_T = [d for d in _DS if d in _fin_won('Dinesh')]
_PW_D = PL['Pawan']['recent_dpm'] - PL['Pawan']['dpm']
_JO_LBL = 'Cooling' if PL['John']['recent_dpm'] - PL['John']['dpm'] < -.3 else {1: 'Rising', -1: 'Down between halves, steadier lately', 0: 'Level'}[_half('John')]   # same rule as Pawan's
_PW_LBL = 'Cooling' if _PW_D < -.3 else {1: 'Rising', -1: 'Down between halves, steadier lately', 0: 'Level'}[_half('Pawan')]
_RISE = max(P, key=lambda q: PL[q]['recent_dpm'] - PL[q]['dpm'])   # biggest rise of the last matches against the season


def _since(p, wk):
    """'; since then the W11 D4 title and lost finals on W11 D2 and W12 D3' from week wk on, or ''."""
    f = _finals(p, wk)
    won, lost = [d for d, w, *_ in f if w], [d for d, w, *_ in f if not w]
    bits = ([f'the {_and(won)} title{"s" if len(won) > 1 else ""}'] if won else []) + ([f'{"lost finals" if len(lost) > 1 else "a lost final"} on {_and(lost)}'] if lost else [])
    return f'; since then {" and ".join(bits)}' if bits else ''


def _flop(p):
    """', then 0–4 (−27) on W11 D4 as seed 7' when p played the latest day and missed its final, else ''."""
    r = next((r for r in _DLY if r['player'] == p and r['played'] and SH(r['day']) == SH(LAST)), None)
    if not r or r['final']:
        return ''
    return f', then went {r["W"]}–{r["L"]} ({r["diff"]:+d}'.replace('-', '−') + f') on {SH(LAST)} as seed {r["seed"]}'
# improved: up between halves without a clearly falling daily trend, biggest rise first
_IMPR = [q for q in sorted(P, key=lambda q: -E[q]['change']) if E[q]['change'] >= 0.25 and E[q]['trend21'] > -1] or [max(P, key=lambda q: E[q]['change'])]   # titles within Dinesh's current run of finals
import openpyxl as _ox, re
_am = _ox.load_workbook(XLSX, data_only=True)['All matches']
AM_DAYS = {r[0] for r in _am.iter_rows(min_row=4, values_only=True) if isinstance(r[0], str) and 'Day' in r[0] and isinstance(r[5], (int, float))}
N_AM = sum(1 for r in _am.iter_rows(min_row=4, values_only=True) if isinstance(r[0], str) and 'Day' in r[0] and isinstance(r[5], (int, float)))
NOT_IN_AM = [d for d in days if d not in AM_DAYS]
EXTRA = json.load(open('parsed.json', encoding='utf-8')).get('extra_days', [])
IN_WB_NOT_AM = [d for d in NOT_IN_AM if d not in EXTRA]
AM_LAST = SH(sorted(AM_DAYS, key=days.index)[-1])
# the workbook's own note on its rating fit (Season tab, column A): what it was fitted on and Anto's value
_sn = [c for (c,) in _ox.load_workbook(XLSX, data_only=True)['Season'].iter_rows(min_row=1, max_row=24, max_col=1, values_only=True) if isinstance(c, str)]
_fit = next((c for c in _sn if c.startswith('Fitted on')), '')
_ANTO_RE = r'Anto (?:is at|\w+ from [+\-−]?\d+\.\d+ a game to) ([+\-−]?\d+\.\d+)'   # 'Anto is at +4.70 a game' / 'Anto falls from +4.70 a game to +3.13'
_an = next((re.search(_ANTO_RE, c) for c in _sn if re.search(_ANTO_RE, c)), None)
# 'Jothi Sai returns to 5 and passes Anto on raw strength, +3.45 a game to +3.27'
_PASS_RE = r'([A-Z][a-z]+(?: [A-Z][a-z]+)?) (?:returns to \d+ and )?passes ([A-Z][a-z]+(?: [A-Z][a-z]+)?) on raw strength, ([+\-−]?\d+\.\d+) a game to ([+\-−]?\d+\.\d+)'
WB_PASS = next((re.search(_PASS_RE, c) for c in _sn if re.search(_PASS_RE, c)), None)
_err = re.search(r'error is (\d+(?:\.\d+)?) points', _fit)
WB_NOTE = dict(anto=(('+' if _an and not _an.group(1).startswith(('-', '−', '+')) else '') + _an.group(1).replace('-', '−')) if _an else '—',
               err=_err.group(1) if _err else None, n=(re.search(r'Fitted on (\d+) matches', _fit) or [None, None])[1])
LAST = days[-1]
# whole-number ratings to compare with the model: the workbook's ratings for the next day, else each player's latest
RATE = {q: PL[q]['wb_now'] for q in P}   # the Excel's last-day rating (Season tab "Rating now"), as on the site and Match Day (user, 2026-12-08)


def _bhanu_rating_txt():
    # Bhanu sat on the workbook's bottom rating (1) until W13 D5, when it was 2 for the first time (user's Excel, 2026-12-19)
    _s0, _s1, _lo, _hi = wb_path('Bhanu')
    if _hi == _lo:
        return 'has held the bottom workbook rating all season'
    h = md['wbrating']['Bhanu']
    k = next(i for i, v in enumerate(h) if v not in (None, _lo))
    first = re.sub(r'^W(\d+) Day (\d+)$', r'W\1 D\2', md['days'][k])
    return (f'held the bottom workbook rating ({_lo}) on every day until {first}, when it went up to {h[k]} for the first time'
            + (f'; it is {RATE["Bhanu"]} again now' if RATE['Bhanu'] == _lo else ''))


def _rate_groups():
    """'Pratap, Pawan, Dinesh and John share 3 although their season estimates span 1.78 points per match'."""
    out = []
    for v in sorted(set(RATE.values()), reverse=True):
        g = sorted((q for q in P if RATE[q] == v), key=lambda q: -E[q]['adj'])
        if len(g) > 1:
            out.append(f'{_and(g)} share {v} although their season estimates are {E[g[0]]["adj"] - E[g[-1]]["adj"]:.2f} points per match apart')
    return '; '.join(out)
def wk_finals(p, wk):
    w = l = 0
    for m in M:
        if m['stage'] == 'Final' and m['wk'] == wk:
            if p in m['A']: w += m['sa'] > m['sb']; l += m['sa'] < m['sb']
            elif p in m['B']: w += m['sb'] > m['sa']; l += m['sb'] < m['sa']
    return w, l
allm = [abs(m['sa'] - m['sb']) for m in M]
le3 = sum(x <= 3 for x in allm); le5 = sum(x <= 5 for x in allm)
deuce = sum(max(m['sa'], m['sb']) > 21 for m in M)
stage_mean = {st: np.mean([abs(m['sa'] - m['sb']) for m in M if m['stage'] == st]) for st in ('Qualifier', 'Eliminator', 'Final')}
stage_n = {st: sum(1 for m in M if m['stage'] == st) for st in ('Qualifier', 'Eliminator', 'Final')}
g = dict(
    n=fm('g.n', num(N), f'Matches with both scores entered: the day tabs plus {len(EXTRA)} day(s) from extra-days.json. The All matches tab lists {N_AM} of them.'),
    days=fm('g.days', num(nd), 'Session days with scores: ' + ', '.join(f'{_NUMW.get(_wdays(w), _wdays(w))} in week {w}' for w in range(1, LW + 1)) + '.'),
    weeks=fm('g.weeks', num(NWK), f'Week labels in the day names (Day 1–5 is week 1, W2–W{LW} follow).'),
    players=fm('g.players', num(7), 'Distinct names across all matches.'),
    pm=fm('g.pm', num(N * 4), 'Player-matches: four players in every match.'),
    pts=fm('g.pts', num(sum(m['sa'] + m['sb'] for m in M)), 'Total points scored in all matches.'),
    q=fm('g.q', num(stage_n['Qualifier']), 'Matches labelled Round 1–7.'),
    el=fm('g.el', num(stage_n['Eliminator']), 'Matches labelled Eliminator.'),
    fi=fm('g.fi', num(stage_n['Final']), 'Matches labelled Final; the Day 1 final is game 1 only.'),
    mm=fm('g.mm', f'{np.mean(allm):.1f}', 'Mean winning margin over all matches, in points.'),
    mq=fm('g.mq', f'{stage_mean["Qualifier"]:.1f}', 'Mean winning margin in qualifier rounds.'),
    me=fm('g.me', f'{stage_mean["Eliminator"]:.1f}', 'Mean winning margin in eliminators.'),
    mf=fm('g.mf', f'{stage_mean["Final"]:.1f}', 'Mean winning margin in finals.'),
    le3=fm('g.le3', num(le3), 'Matches won by three points or fewer.'),
    le3p=fm('g.le3p', pct(le3 / N, 0), 'Share of matches won by three points or fewer.'),
    le5=fm('g.le5', num(le5), 'Matches won by five points or fewer.'),
    le5p=fm('g.le5p', pct(le5 / N, 0), 'Share of matches won by five points or fewer.'),
    deuce=fm('g.deuce', num(deuce), 'Matches where the winner scored more than 21.'),
    wkrange=fm('g.wkrange', f'{min(_wdays(w) for w in range(1, LW + 1))}–{max(_wdays(w) for w in range(1, LW + 1))}', 'Fewest and most session days in any one week, the latest week included.'),
    half=fm('g.half', num(H1N), 'Session days in the first half of the season for the half-season comparison (W1 D1–' + SH(days[H1N - 1]) + ').'),
    half2=fm('g.half2', num(nd - H1N), 'Session days in the second half of the season (' + SH(days[H1N]) + '–' + SH(days[-1]) + ').'),
    other=fm('g.other', num(nd - 1), 'Days used to predict each held-out day.'),
    odd=fm('g.odd', '23–20', 'Score recorded in three matches that went past 21 with a three-point margin.'),
    oddn=fm('g.oddn', num(sum(1 for m in M if max(m['sa'], m['sb']) > 21 and abs(m['sa'] - m['sb']) != 2)), 'Matches past 21 that did not end on a two-point lead.'),
    d1=fm('g.d1', '21–19', 'Score of the only recorded game of the W1 D1 final.'),
    wban=fm('g.wban', WB_NOTE['anto'], 'Anto’s fitted value quoted in the Season tab note.'),
    dnnow=fm('g.dnnow', num(md['season_sheet']['Dinesh']['now']), 'Season tab “Rating now” for Dinesh.'),
    dnnote=fm('g.dnnote', '3', 'Dinesh’s rating as listed in the Season tab note (row 18).'),
    jsnow=fm('g.jsnow', num(md['season_sheet']['Jothi Sai']['now']), 'Season tab “Rating now” for Jothi Sai.'),
    jsnote=fm('g.jsnote', '5', 'Jothi Sai’s rating after the latest refit, per the Season tab note (row 18).'),
    wbscale=fm('g.wbscale', '1–5', 'Lowest and highest workbook rating used on court.'),
    ciw=fe('g.ciw', f"±{min((E[p]['adj_hi'] - E[p]['adj_lo']) / 2 for p in P):.1f}–{max((E[p]['adj_hi'] - E[p]['adj_lo']) / 2 for p in P):.1f}", 'Smallest and largest half-width of the players’ 90% intervals.'),
)
meta = rd['meta']
cvl = md['cvres'][str(md['best_lam'])]
gm = dict(
    sigma=fe('m.sigma', f'{md["sigma"]:.1f}', 'Standard deviation of the match margin left unexplained by the season model.'),
    cvmae=fe('m.cvmae', f'{cvl[0]:.1f}', f'Mean absolute error of predicted margins when each day is predicted from the other {nd - 1} days.'),
    cvrmse=fe('m.cvrmse', f'{cvl[1]:.1f}', 'Root-mean-square error of the same out-of-sample predictions.'),
    base=fe('m.base', f'{md["base_mae"]:.1f}', 'Mean absolute error of predicting every match as level (the average winning margin).'),
    acc=fe('m.acc', pct(cvl[2], 0), 'Share of matches where the out-of-sample predicted winner won.'),
    r2=fe('m.r2', pct(1 - (cvl[1] / md['base_rmse']) ** 2, 0), 'Share of match-margin variance explained out of sample: 1 − (model RMSE ÷ no-model RMSE)².'),
    insmae=fe('m.insmae', f'{md["insample_mae"]:.1f}', 'Mean absolute error when the model is scored on the matches it was fitted to.'),
    lam=fe('m.lam', num(md['best_lam']), 'Ridge penalty chosen by leave-one-day-out cross-validation.'),
    elo_acc=fe('m.eloacc', pct(md['elo_check'][1], 0), 'Share of matches from W1 D4 on where the Elo favourite won, using ratings from before the match.'),
    elo_brier=fe('m.elobrier', f'{md["elo_check"][0]:.3f}', 'Brier score of Elo pre-match win probabilities from W1 D4 on (0.25 is a coin flip).'),
)


def sname(p):
    return p.split()[0] if p != 'Jothi Sai' else 'Jothi Sai'


# ---------------------------------------------------------------- per-player facts
def pf(p, k, text, basis, kind='measured'):
    return F(f'{SLUG[p]}.{k}', text, kind, basis)


def best_worst_week(p):
    ws = [w for w in WK[p] if w['P'] >= 8]
    b = max(ws, key=lambda w: w['adj']); wst = min(ws, key=lambda w: w['adj'])
    return b, wst


def partner_rows(p, minn=10):
    return [x for x in PART[p] if x['P'] >= minn]


def opp_rows(p, minn=15):
    return [x for x in OPP[p] if x['P'] >= minn]


def wb_path(p):
    h = md['wbrating'][p]
    vals = [x for x in h if x is not None]
    return vals[0], vals[-1], min(vals), max(vals)


def finals_in_week(p, wk):
    w = l = 0
    for m in M:
        if m['stage'] == 'Final' and m['wk'] == wk:
            if p in m['A']:
                w += m['sa'] > m['sb']; l += m['sa'] < m['sb']
            elif p in m['B']:
                w += m['sb'] > m['sa']; l += m['sb'] < m['sa']
    return w, l


def streak_span(p, want):
    seq = []
    for m in M:
        if p in m['A']:
            seq.append((m['day'], m['sa'] > m['sb']))
        elif p in m['B']:
            seq.append((m['day'], m['sb'] > m['sa']))
    best = (0, None, None); cur = 0; start = None; prev = None
    for day, w in seq:
        if w == prev:
            cur += 1
        else:
            cur = 1; start = day
        prev = w
        if w == want and cur > best[0]:
            best = (cur, start, day)
    sh = lambda d: ('W1 ' + d.replace('Day ', 'D')) if not d.startswith('W') else d.replace('Day ', 'D')
    return best[0], sh(best[1]), sh(best[2])


def base_facts(p):
    x = PL[p]; e = E[p]; r = PR[p]
    d = {}
    d['days'] = pf(p, 'days', num(x['days']), 'Day tabs on which the player appears in at least one match.')
    d['P'] = pf(p, 'P', num(x['P']), 'Matches played, qualifier and knockout.')
    d['rec'] = pf(p, 'rec', x['record'], 'Wins–losses in all matches.')
    d['pct'] = pf(p, 'pct', pct(x['win_pct']), 'Wins ÷ matches.')
    d['ci'] = pf(p, 'ci', f'{pct(x["win_lo"], 0)}–{pct(x["win_hi"], 0)}', 'Wilson 90% interval for the win rate, from the record alone.', 'estimate')
    d['diff'] = pf(p, 'diff', sg(x['diff'], 0), 'Points scored minus points conceded, all matches.')
    d['dpm'] = pf(p, 'dpm', sg(x['dpm']), 'Points difference ÷ matches played.')
    d['PF'] = pf(p, 'PF', num(x['PF']), 'Points scored, all matches.')
    d['PA'] = pf(p, 'PA', num(x['PA']), 'Points conceded, all matches.')
    d['aw'] = pf(p, 'aw', f'{x["avg_win_margin"]:.1f}', 'Average margin in matches won.')
    d['al'] = pf(p, 'al', f'{x["avg_loss_margin"]:.1f}', 'Average margin in matches lost.')
    d['q'] = pf(p, 'q', x['q_record'], 'Qualifier-round wins–losses.')
    d['qp'] = pf(p, 'qp', pct(x['q_pct']), 'Qualifier win rate.')
    d['qd'] = pf(p, 'qd', sg(x['q_dpm']), 'Qualifier points difference per match.')
    d['ko'] = pf(p, 'ko', x['ko_record'], 'Eliminator and final wins–losses.')
    d['kop'] = pf(p, 'kop', pct(x['ko_pct']), 'Knockout win rate.')
    d['kod'] = pf(p, 'kod', sg(x['ko_dpm']), 'Knockout points difference per match.')
    d['el'] = pf(p, 'el', x['el_record'], 'Eliminator wins–losses.')
    d['fin'] = pf(p, 'fin', x['fin_record'], 'Final wins–losses, including the Day 1 game-1 result.')
    d['finP'] = pf(p, 'finP', num(x['fin_P']), 'Finals played.')
    d['titles'] = pf(p, 'titles', num(x['titles']), 'Finals won, as the Season tab counts them (Day 1 game 1 counted as the title).')
    d['tconf'] = pf(p, 'tconf', num(x['titles_confirmed']), 'Finals won excluding the Day 1 final, whose deciding game was not recorded.')
    d['telim'] = pf(p, 'telim', num(x['titles_via_elim']), 'Titles won on days the player had to come through an eliminator.')
    d['top'] = pf(p, 'top', num(x['top_seeds']), 'Days finishing first in the qualifier table (diff, then points scored).')
    d['posd'] = pf(p, 'posd', num(x['pos_days']), 'Days with a positive points difference.')
    d['rrec'] = pf(p, 'rrec', x['recent_record'], 'Wins–losses in the player’s last 20 matches.')
    d['rdpm'] = pf(p, 'rdpm', sg(x['recent_dpm']), 'Points difference per match over the last 20 matches.')
    d['heavy'] = pf(p, 'heavy', num(x['heavy_losses']), 'Matches lost by eight points or more.')
    d['heavyp'] = pf(p, 'heavyp', pct(x['heavy_rate']), 'Matches lost by eight or more ÷ matches played.')
    d['big'] = pf(p, 'big', num(x['big_wins']), 'Matches won by eight points or more.')
    d['sw'] = pf(p, 'sw', num(x['best_win_streak']), 'Longest run of consecutive wins, in match order.')
    d['sl'] = pf(p, 'sl', num(x['worst_loss_streak']), 'Longest run of consecutive losses, in match order.')
    d['adj'] = pf(p, 'adj', sg(e['adj']), 'Season ridge estimate: points per match this player adds to a team’s margin versus an average player, after partners and opponents.', 'estimate')
    d['adjci'] = pf(p, 'adjci', f'{sg(e["adj_lo"])} to {sg(e["adj_hi"])}', '90% interval from resampling whole days 2,000 times.', 'estimate')
    d['radj'] = pf(p, 'radj', sg(e['recent_adj']), 'Same model with matches weighted by recency (half-life five session days).', 'estimate')
    d['h1'] = pf(p, 'h1', sg(e['h1']), f'Model fitted to W1 D1–{SH(days[H1N - 1])} only (first {H1N} days).', 'estimate')
    d['h2'] = pf(p, 'h2', sg(e['h2']), f'Model fitted to {SH(days[H1N])}–{SH(days[-1])} only (last {nd - H1N} days).', 'estimate')
    d['chg'] = pf(p, 'chg', sg(e['change']), 'Second-half estimate minus first-half estimate.', 'estimate')
    d['chgci'] = pf(p, 'chgci', f'{sg(e["change_lo"])} to {sg(e["change_hi"])}', '90% bootstrap interval for the half-season change.', 'estimate')
    d['elo'] = pf(p, 'elo', num(e['elo']), 'Final Elo (start 1500, team = mean of its two players, K 32 scaled by margin).', 'estimate')
    d['pfirst'] = pf(p, 'pfirst', pct(e['p_first'], 0), 'Share of bootstrap resamples in which this player has the highest season estimate.', 'estimate')
    d['ctx'] = pf(p, 'ctx', sg(e['draw_context']), 'Average of (partner estimate − both opponents’ estimates) over the player’s matches: what the draw alone was worth per match.', 'estimate')
    d['mate'] = pf(p, 'mate', sg(e['avg_partner']), 'Average season estimate of the player’s partners, match-weighted.', 'estimate')
    d['oppav'] = pf(p, 'oppav', sg(e['avg_opp']), 'Average combined season estimate of the opposing pair.', 'estimate')
    d['c3'] = pf(p, 'c3', r['c3_record'], 'Wins–losses in matches decided by three points or fewer.')
    d['c3e'] = pf(p, 'c3e', f'{r["c3_exp"]:.1f}', 'Expected close-game wins: for each close match, the chance of being on the winning side given it finished within three, from out-of-sample predicted margins.', 'estimate')
    d['c3v'] = pf(p, 'c3v', sg(r['c3_vs'], 1), 'Close-game wins minus expected close-game wins.', 'estimate')
    d['c3sd'] = pf(p, 'c3sd', f'{r["c3_sd"]:.1f}', 'One standard deviation of chance variation in close-game wins.', 'estimate')
    d['c5'] = pf(p, 'c5', r['c5_record'], 'Wins–losses in matches decided by five points or fewer.')
    d['deuce'] = pf(p, 'deuce', r['deuce_record'], 'Wins–losses in matches that went past 21.')
    d['koe'] = pf(p, 'koe', f'{r["ko_exp"]:.1f}', 'Expected knockout wins from out-of-sample predicted margins.', 'estimate')
    d['kov'] = pf(p, 'kov', sg(r['ko_vs'], 1), 'Knockout wins minus expected knockout wins.', 'estimate')
    d['fine'] = pf(p, 'fine', f'{r["fin_exp"]:.1f}', 'Expected final wins from out-of-sample predicted margins.', 'estimate')
    d['finv'] = pf(p, 'finv', sg(r['fin_vs'], 1), 'Final wins minus expected final wins.', 'estimate')
    d['clutch'] = pf(p, 'clutch', sg(r['clutch'], 1), 'Close-game wins above expectation plus knockout wins above expectation.', 'estimate')
    d['dsd'] = pf(p, 'dsd', f'{e["daily_sd"]:.1f}', 'Standard deviation of the player’s daily adjusted performance.', 'estimate')
    d['noise'] = pf(p, 'noise', f'{e["noise_sd"]:.1f}', 'Day-to-day standard deviation expected from match noise alone, given matches per day.', 'estimate')
    d['tr'] = pf(p, 'tr', sg(e['trend21'], 1), f'Fitted change in daily adjusted performance across the {nd - 1}-day span (least-squares slope × {nd - 1}).', 'estimate')
    d['trt'] = pf(p, 'trt', f'{e["trend_t"]:.1f}'.replace('-', MINUS), 'Slope ÷ its standard error; beyond ±2 is unlikely to be chance.', 'estimate')
    d['nw'] = pf(p, 'nw', pct(e['neutral_win_recent'], 0), 'Expected win rate with a random partner against random opponents, using the recent-form levels.', 'estimate')
    d['upl'] = pf(p, 'upl', sg(e['uplift']), 'Average over the six partners of: partner’s points difference per match with this player minus without.', 'measured')
    d['early'] = pf(p, 'early', sg(e['early_adj']), 'Adjusted performance in qualifier rounds 1–3.', 'estimate')
    d['late'] = pf(p, 'late', sg(e['late_adj']), 'Adjusted performance in qualifier rounds 4–7.', 'estimate')
    s0, s1, lo, hi = wb_path(p)
    d['wb0'] = pf(p, 'wb0', num(s0), 'First rating the workbook shows for this player (Season tab, rating history).')
    d['wb1'] = pf(p, 'wb1', num(PL[p]['wb_now']), 'Rating on the last day the player played (the scoring app’s rating for days not yet in the workbook).')
    d['wblo'] = pf(p, 'wblo', num(lo), 'Lowest workbook rating used on court.')
    d['wbhi'] = pf(p, 'wbhi', num(hi), 'Highest workbook rating used on court.')
    b, w = best_worst_week(p)
    d['bw'] = b; d['ww'] = w
    d['bwrec'] = pf(p, 'bwrec', b['record'], f'Week {b["week"]} wins–losses.')
    d['bwd'] = pf(p, 'bwd', sg(b['diff'], 0), f'Week {b["week"]} points difference.')
    d['bwa'] = pf(p, 'bwa', sg(b['adj']), f'Week {b["week"]} adjusted performance per match.', 'estimate')
    d['wwrec'] = pf(p, 'wwrec', w['record'], f'Week {w["week"]} wins–losses.')
    d['wwd'] = pf(p, 'wwd', sg(w['diff'], 0), f'Week {w["week"]} points difference.')
    d['wwa'] = pf(p, 'wwa', sg(w['adj']), f'Week {w["week"]} adjusted performance per match.', 'estimate')
    n, a, z = streak_span(p, True)
    d['swspan'] = pf(p, 'swspan', f'{a}–{z}' if a != z else a, 'Days the longest winning run started and ended.')
    n, a, z = streak_span(p, False)
    d['slspan'] = pf(p, 'slspan', f'{a}–{z}' if a != z else a, 'Days the longest losing run started and ended.')
    return d


PF_ = {p: base_facts(p) for p in P}


def partner_fact(p, q, field='rec'):
    x = next(r for r in PART[p] if r['partner'] == q)
    k = f'{SLUG[p]}.w.{SLUG[q]}'
    if field == 'rec':
        return F(k + '.rec', x['record'], 'measured', f'Wins–losses with {q} as partner.')
    if field == 'dpm':
        return F(k + '.dpm', sg(x['dpm']), 'measured', f'Points difference per match with {q} as partner.')
    if field == 'n':
        return F(k + '.n', num(x['P']), 'measured', f'Matches with {q} as partner.')
    if field == 'exp':
        return F(k + '.exp', sg(x['exp_dpm']), 'estimate', f'Expected points difference per match for this pair from the two players’ season estimates and the opponents faced.')
    if field == 'vs':
        return F(k + '.vs', sg(x['vs_exp']), 'estimate', f'Actual minus expected points difference per match with {q}.')


def opp_fact(p, q, field='rec'):
    x = next(r for r in OPP[p] if r['opponent'] == q)
    k = f'{SLUG[p]}.v.{SLUG[q]}'
    if field == 'rec':
        return F(k + '.rec', x['record'], 'measured', f'Wins–losses in matches with {q} on the other side.')
    if field == 'pct':
        return F(k + '.pct', pct(x['win_pct'], 0), 'measured', f'Win rate in matches with {q} on the other side.')
    if field == 'n':
        return F(k + '.n', num(x['P']), 'measured', f'Matches with {q} on the other side.')


def band_fact(p, b, field='rec'):
    x = BAND[f'{p}|{b}']
    k = f'{SLUG[p]}.b.{b}'
    if field == 'rec':
        return F(k + '.rec', x['record'], 'measured', f'Wins–losses against {b} opposing pairs (combined season estimate above +1.5 is strong, below −1.5 weak).')
    if field == 'exp':
        return F(k + '.exp', f'{x["exp_W"]:.1f}', 'estimate', f'Expected wins against {b} opposing pairs.')
    if field == 'dpm':
        return F(k + '.dpm', sg(x['dpm']), 'measured', f'Points difference per match against {b} opposing pairs.')


def week_fact(p, wk, field):
    x = next(w for w in WK[p] if w['week'] == wk)
    k = f'{SLUG[p]}.wk{wk}.{field}'
    if field == 'rec':
        return F(k, x['record'], 'measured', f'Week {wk} wins–losses.')
    if field == 'diff':
        return F(k, sg(x['diff'], 0), 'measured', f'Week {wk} points difference.')
    if field == 'dpm':
        return F(k, sg(x['dpm']), 'measured', f'Week {wk} points difference per match.')
    if field == 'adj':
        return F(k, sg(x['adj']), 'estimate', f'Week {wk} adjusted performance per match.')


# ---------------------------------------------------------------- HTML helpers
def table(src, key, cols, cls='', where=None, sort=None, maxh=False, caption=None, rowkey_col=None):
    """cols: list of (field, label, fmt, numeric)"""
    attrs = f'data-source="{src}" data-row-key="{key}"'
    if where:
        attrs += f' data-filter="{escape(where)}"'
    if sort:
        attrs += f' data-order="{sort}"'
    ths = ''.join(
        f'<th data-field="{f}" data-fmt="{fmt}" class="{"num" if numc else ""}" aria-sort="none"><button type="button" class="bx-sort">{escape(lbl)}</button></th>'
        for f, lbl, fmt, numc in cols)
    cap = f'<caption>{caption}</caption>' if caption else ''
    return (f'<div class="bx-tw{" bx-tw-tall" if maxh else ""}"><table class="bx-table {cls}" {attrs}>{cap}<thead><tr>{ths}</tr></thead>'
            f'<tbody data-draw="t"></tbody></table></div>')


def card(title, body, kind=None, note=None, cid=None, wide=False):
    t = tag(kind) if kind else ''
    n = f'<p class="bx-note">{note}</p>' if note else ''
    i = f' id="{cid}"' if cid else ''
    return f'<div class="bx-card{" bx-wide" if wide else ""}"{i}><div class="bx-card-head"><h3>{title}</h3>{t}</div>{n}{body}</div>'


def chart(name, src, h=None, extra=''):
    style = f' style="min-height:{h}px"' if h else ''
    return f'<div class="bx-chart dash-skeleton" data-draw="{name}" data-source="{src}"{extra}{style}></div>'


html = []
A = html.append

A('<meta name="dash-one-writer">')
A('<link rel="stylesheet" href="style.css">')
A('<div class="bx">')

# ---------------------------------------------------------------- header + tabs
TABS = [('summary', 'Summary'), ('players', 'Players'), ('weekly', 'Weekly'), ('partners', 'Partnerships'),
        ('opponents', 'Opponents'), ('pressure', 'Pressure and consistency'), ('model', 'Models'),
        ('rankings', 'Rankings'), ('strengths', 'Strengths and targets'), ('outlook', 'Outlook'), ('data', 'Data checks')]
A('<header class="bx-head">')
A('<p class="bx-eyebrow">Doubles season · badminton-scores.xlsx</p>')
A('<h1 class="bx-title">Badminton season analytics</h1>')
A(f'<p class="bx-lede">{g["n"]} doubles matches over {g["days"]} session days and {g["weeks"]} weeks, all re-derived from the match records. '
  f'Anto is the strongest player by every measure, Jothi Sai is a clear second once the hardest draws in the group are accounted for, '
  f'{_and(_IMPR[:3])} {"have" if len(_IMPR[:3]) > 1 else "has"} improved the most between the two halves of the season, Pawan came back from a mid-season slump but Week 10 was slow{"" if _pdays("Pawan", [LW]) else f" and Pawan has not played in Week {LW} yet"}, '
  + (lambda q: f'and {q}’s results had dipped the most up to {q}’s last day, {_SD.offline(T)[q][0]}.</p>' if q in _SD.offline(T)
             else f'and {q}’s results have dipped the most lately.</p>')(max(P, key=lambda q: PL[q]["dpm"] - PL[q]["recent_dpm"])))
A('<nav class="bx-tabs" aria-label="Report sections">')
for i, (tid, lbl) in enumerate(TABS):
    A(f'<button type="button" class="bx-tab" data-tab="{tid}" aria-controls="{tid}" aria-selected="{"true" if i == 0 else "false"}">{lbl}</button>')
A('</nav></header>')

# ================================================================ SUMMARY
A('<section class="bx-sec" id="summary" data-panel="summary">')
A('<h2>Executive summary</h2>')
A('<div class="bx-kpis">')
kp = [('Matches analysed', g['n'], f'{g["q"]} qualifier · {g["el"]} eliminator · {g["fi"]} final'),
      ('Session days', g['days'], f'over {g["weeks"]} weeks'),
      ('Decided by ' + K('close3') + ' or fewer', g['le3p'], f'{g["le3"]} of {g["n"]} matches'),
      ('Out-of-sample winner picked', gm['acc'], f'margin error {gm["cvmae"]} points')]
for lbl, big, sub in kp:
    A(f'<div class="bx-kpi"><p class="bx-kpi-l">{lbl}</p><p class="bx-kpi-v">{big}</p><p class="bx-kpi-s">{sub}</p></div>')
A('</div>')
a, j, jo, pw, di, pt, bh = (PF_[p] for p in P)
A('<div class="bx-prose">')
A('<ol class="bx-findings">')
A(f'<li><b>Anto is the best player in the group, and it is not close.</b> {a["rec"]} ({a["pct"]}), {a["dpm"]} points per match and {a["titles"]} titles from {a["days"]} days. '
  f'After allowing for partners and opponents, Anto adds about {a["adj"]} points per match ({a["adjci"]}) and ranks first in {a["pfirst"]} of simulated seasons. '
  f'Anto has won {_NW.get(_AT[0], _AT[0])} of the last {_NW.get(_AT[1], _AT[1])} titles ({_AT[2]}); {"the miss was the " + _AT[3][0] + " final" + (" (Anto not playing)" if "Anto" in _absent(_DAYOF[_AT[3][0]]) else "") if len(_AT[3]) == 1 else "the misses were " + _and(d + (" (Anto not playing)" if "Anto" in _absent(_DAYOF[d]) else "") for d in _AT[3])}. {_perfect_line("Anto")}{"The Excel’s last-day ratings have Jothi Sai level with Anto at " + str(RATE["Anto"]) + ", but" if RATE["Jothi Sai"] == RATE["Anto"] else "The Excel’s last-day ratings have Jothi Sai at " + str(RATE["Jothi Sai"]) + " to Anto’s " + str(RATE["Anto"]) + ", and"} every model in this report puts Anto '
  f'{fe("m.ajgap", sg(E["Anto"]["adj"] - E["Jothi Sai"]["adj"]), "Anto season estimate minus Jothi Sai season estimate.")} points per match clear.</li>')
A(f'<li><b>Jothi Sai is the clear second, and the raw record undersells that.</b> {j["rec"]} ({j["pct"]}) and {j["dpm"]} per match look ordinary, but Jothi Sai’s draws were the hardest in the group: '
  f'partners and opponents were worth {j["ctx"]} points per match against Jothi Sai, who faced Anto {opp_fact("Jothi Sai", "Anto", "n")} times. Adjusted, Jothi Sai is {j["adj"]}. '
  f'Jothi Sai is still second on current level ({j["radj"]}), but the last {K("recentN")} are {j["rrec"]} ({j["rdpm"]} per match against {j["dpm"]} for the season)'
  + (', the biggest recent drop in the group: ' if _SLUMP == 'Jothi Sai' else (', well below the season level: ' if _JS_DIP else ', still below the season level: ' if PL['Jothi Sai']['recent_dpm'] < PL['Jothi Sai']['dpm'] else ', back above the season level: '))
  + 'after topping the W9 D1 and W9 D2 qualifiers and winning W9 D2 with Dinesh, Jothi Sai went 0–4 on W9 D3, finished fourth on the W9 D4 recount and lost the W10 D1 eliminator 3–21'
  + ''.join(f'; on {SH(d)} Jothi Sai {_dayline("Jothi Sai", d)}' for d in _days_after('Jothi Sai', 'W10 D1')) + '.</li>')
A(f'<li><b>John {_half_word("John", "has improved over the season", "has slipped over the season", "has held level over the season")} and is {_clpos("John").replace(" in the group", "")}.</b> John’s second-half estimate {_half_word("John", "rose", "fell", "is about level with the first")} ({jo["chg"]} points per match), Week 6 was John’s best week ({week_fact("John", 6, "rec")}, {week_fact("John", 6, "diff")}), John won the W8 D1 title, '
  f'and John won {jo["c3"]} of matches decided by {K("close3")} or fewer, {jo["c3v"]} wins against what the margins predict. The last {K("recentN")} are {_lvl(PL["John"]["recent_record"])} ({jo["rrec"]}, {jo["rdpm"]} per match against {jo["dpm"]} for the season); John lost the W9 D3 final 23–25 as seed 1, then won W10 D1 with Anto ({PL["John"]["titles"]} titles{", level with Jothi Sai" if PL["John"]["titles"] == PL["Jothi Sai"]["titles"] else ""}) and lost the W10 D2 final with Pawan{_fins_after("John", "W10 D2")}.</li>')
A(f'<li><b>Pawan is {["", "first", "second", "third", "fourth", "fifth", "sixth", "seventh"][E["Pawan"]["overall_rank"]]} overall; the recovery from Week 7 stalled in Week 10{f" before the {_and(_PW_T)} title{'s' if len(_PW_T) > 1 else ''}" if _PW_T else " and has not picked up since" if LW > 10 else ""}{_flop("Pawan")}.</b> Week 7 ({week_fact("Pawan", 7, "rec")}, {week_fact("Pawan", 7, "diff")}) was Pawan’s worst week, '
  f'but Weeks 8 and 9 ({week_fact("Pawan", 8, "rec")}, {week_fact("Pawan", 9, "rec")}) turned it round before Week 10 ({week_fact("Pawan", 10, "rec")}) slipped again: the recent-form level is {pw["radj"]} against {pw["adj"]} for the season, the last {K("recentN")} are {pw["rrec"]} at {pw["rdpm"]} per match, '
  f'and Pawan reached the final on {_fin_since8("Pawan")} of the {_pdays("Pawan", W8ON)} days since W8 D1, winning {fm("pawan.w89f", str(_fin_since8("Pawan", 0)), "Finals won since W8 D1.")} including W9 D1 with Anto; W10 D1 ended at seed 7, and Pawan {_and(f'{"won" if won else "lost"} the {d} final with {q} ({sc})' for d, won, q, sc, _ in _finals("Pawan", 10))}{_flop("Pawan")}{"" if _pdays("Pawan", [LW]) else f"; Pawan has not played in Week {LW} yet"}. Finals remain a weak spot overall ({pw["fin"]}, {pw["finv"]} against expectation).</li>')
# nobody away, but not both in a final within the last five match days: say when each last reached one instead
if not _AWAY_T and any(_finals(q)[-1][0] not in _SD.days(T)[-5:] for q in ('Pratap', 'Dinesh')):
    _AWAY_T = f'Pratap’s last final was {_finals("Pratap")[-1][0]}, Dinesh’s {_finals("Dinesh")[-1][0]}'
_d5, _d6 = sorted(['Dinesh', 'Pratap'], key=lambda q: E[q]['overall_rank'])
A(f'<li><b>{_d5} is {["", "first", "second", "third", "fourth", "fifth", "sixth", "seventh"][E[_d5]["overall_rank"]]} overall and {_d6} {["", "first", "second", "third", "fourth", "fifth", "sixth", "seventh"][E[_d6]["overall_rank"]]}{"; " + _AWAY_T if _AWAY_T else ", and both are reaching finals again"}.</b> '
  f'Overall scores {E[_d5]["overall"]:.1f} against {E[_d6]["overall"]:.1f}; their adjusted strengths cannot be separated ({pt["adj"]} for Pratap, {di["adj"]} for Dinesh); '
  f'{_cur_ahead("Dinesh", "Pratap")} Pratap won W9 D3 and W9 D4 with Anto (25–23, then 21–9 as seed 1), now {PL["Pratap"]["titles"]} titles, and has {"the biggest recent rise in the group" if _RISE == "Pratap" else "risen lately against the season" if PL["Pratap"]["recent_dpm"] > PL["Pratap"]["dpm"] else f"a weaker raw record lately ({PL['Pratap']['recent_record']} in the last 20), though the current level allowing for partners and opponents is above the season’s" if E["Pratap"]["recent_adj"] > E["Pratap"]["adj"] else "slipped back lately"}{_pr_since()}; '
  f'Dinesh {"reached" if _DS_END else "has reached"} {_NW.get(len(_DS), len(_DS))} finals in a row ({_DS[0]} to {_DS[-1]}){_DS_STOP}, winning {_grouped("Dinesh", _DS_T)} for {PL["Dinesh"]["titles"]} titles{_DS_BACKT}. '
  f'Dinesh’s last {K("recentN")} are {di["rrec"]} ({di["rdpm"]} per match): Week 8 ({week_fact("Dinesh", 8, "rec")}) included an {fm("dinesh.lstreak", num(PL["Dinesh"]["worst_loss_streak"]), "Longest losing run of Dinesh’s season.")}-match losing run; Week 9 ({week_fact("Dinesh", 9, "rec")}) steadied it{_later_weeks("Dinesh", 9)}. '
  f'Dinesh is still the furthest above expectation in knockouts ({di["ko"]}, {di["kov"]}).</li>')
A(f'<li><b>Bhanu’s results are the weakest by a wide margin{", and heavy defeats hurt most" if PL["Bhanu"]["heavy_rate"] == max(PL[q]["heavy_rate"] for q in P) else ""}.</b> {bh["rec"]}, {bh["dpm"]} per match, adjusted {bh["adj"]}. '
  f'Bhanu lost {bh["heavy"]} matches by {K("heavy")} or more ({bh["heavyp"]}), and is {bh["c3"]} in matches decided by {K("close3")} or fewer ({bh["c3v"]} wins against expectation, {"within" if abs(_c3z("Bhanu")) < 2 else "beyond"} the range of luck). The last {K("recentN")} matches ({bh["rrec"]}, {bh["rdpm"]} per match) are {_rel("Bhanu", True)} the season average.</li>')
# each finding: text block plus a footer naming its player(s) with rank, season estimate and current form
def _ffoot(ps):
    out = []
    for q in ps:
        e = E[q]
        out.append(f'<span class="bx-ff-p" style="--pc:var(--series-{P.index(q) + 1})"><img class="bx-ff-av" data-ph-avatar="{q}" alt="">'
                   f'<span class="bx-ff-t"><b>{q}</b><small><i>#{e["overall_rank"]}</i> · season {sg(e["adj"])} · last 10 {e["form10_record"]}</small></span></span>')
    return '<span class="bx-ff" aria-label="Players in this finding">' + ''.join(out) + '</span>'
_FP = [['Anto'], ['Jothi Sai'], ['John'], ['Pawan'], ['Dinesh', 'Pratap'], ['Bhanu']]
_k = len(html) - len(_FP)
for _i, _ps in enumerate(_FP):
    _li = html[_k + _i]
    assert _li.startswith('<li>') and _li.endswith('</li>') and _ps[0] in _li[:160], _li[:80]
    html[_k + _i] = '<li><div class="bx-ft">' + _li[4:-5] + '</div>' + _ffoot(_ps) + '</li>'
A('</ol>')
A(f'<p class="bx-callout"><b>How to read this report.</b> Every figure is marked <span class="bx-tag bx-tag-m">Measured</span> (counted straight from the match records) or '
  f'<span class="bx-tag bx-tag-e">Estimate</span> (from a statistical model, with its uncertainty). Pairings in this league are deliberately balanced, strong with weak, so raw win rates '
  f'are pulled toward even and partner records reflect the draw. The adjusted strengths correct for that. A single match is noisy: after accounting for who is on court, '
  f'margins still vary by about {gm["sigma"]} points, so only the larger differences here are reliable.</p>')
A('</div>')

A('<h2 id="leaderboard">Overall leaderboard</h2>')
A('<div class="bx-grid">')
A(card('Season results', table('players', 'player', [
    ('overall_rank', '#', 'int', True), ('player', 'Player', 'text', False), ('days', 'Days', 'int', True), ('P', 'P', 'int', True), ('W', 'W', 'int', True), ('L', 'L', 'int', True),
    ('win_pct', 'Win %', 'pct', True), ('PF', 'For', 'int', True), ('PA', 'Against', 'int', True), ('diff', 'Diff', 's0', True),
    ('dpm', 'Diff / match', 's2', True), ('q_record', 'Qualifier', 'text', True), ('ko_record', 'Knockout', 'text', True),
    ('fin_record', 'Finals', 'text', True), ('titles', 'Titles', 'int', True), ('wb_start', 'Rating start', 'int', True), ('wb_now', 'Rating now', 'int', True)],
    sort='overall_rank'), 'm', '# is the overall rank. Counted from the match log. Ratings are the workbook’s own 1–5 pairing ratings.', cid='lb-measured', wide=True))
A(card('Adjusted strength and form', table('estimates', 'player', [
    ('overall_rank', '#', 'int', True), ('player', 'Player', 'text', False), ('adj', 'Season', 's2', True), ('adj_lo', 'Low', 's2', True), ('adj_hi', 'High', 's2', True),
    ('recent_adj', 'Recent', 's2', True), ('change', 'Half-season change', 's2', True), ('elo', 'Elo', 'int', True),
    ('p_first', 'Chance ranked first', 'pct0', True), ('draw_context', 'Draw worth', 's2', True), ('neutral_win_recent', 'Neutral-draw win %', 'pct0', True)],
    sort='overall_rank'), 'e', '# is the overall rank; click Season to order by adjusted strength. Points per match each player adds to a team’s margin versus an average player. Low and high mark the likely range (90%). Draw worth is what partners and opponents were worth per match.', cid='lb-model', wide=True))
A('</div>')
A('<div class="bx-grid">')
A(card('Win rate with likely range', chart('c-win', 'players', 300), 'm', 'Bars are the season win rate; whiskers show the range the true rate plausibly sits in given the number of matches.', cid='ch-win'))
A(card('Points difference per match: raw and adjusted', chart('c-dpm', 'players estimates', 300), 'e', 'Raw is the measured average; adjusted removes the effect of partners and opponents. Gaps show who the draw helped or hurt.', cid='ch-dpm'))
A('</div>')
A(card('Points difference through the season', chart('c-cum', 'daily', 340), 'm', 'Running total of points scored minus conceded after each session day. Flat stretches are days missed.', cid='ch-cum', wide=True))
A('</section>')

# ================================================================ PLAYERS
A('<section class="bx-sec" id="players" data-panel="players" hidden>')
A('<h2>Player reports</h2>')
A('<div class="bx-pick" role="group" aria-label="Choose a player">')
for i, p in enumerate(P):
    A(f'<button type="button" class="bx-pick-b" data-player="{SLUG[p]}" aria-pressed="{"true" if i == 0 else "false"}">{p}</button>')
A('</div>')

VERDICT = {}
x = PF_['Anto']
VERDICT['Anto'] = (
    f'The benchmark of the group. Anto played {"every one" if (_n := sum("Anto" not in _absent(d) for d in days)) == N_DAYS else _n} of the {g["days"]} days, won {x["rec"]} and finished first in the qualifier table on {x["top"]} days. '
    f'The record is strong despite the draw working against Anto: the pairing system gave Anto the weakest partners of anyone (average partner {x["mate"]}), '
    f'yet the adjusted strength of {x["adj"]} leads the group by more than a point a match. Anto loses rarely and narrowly — average defeat {x["al"]} points, '
    f'and only {x["heavyp"]} of Anto’s matches were lost by {K("heavy")} or more, the lowest rate in the group.')
x = PF_['Jothi Sai']
VERDICT['Jothi Sai'] = (
    f'The second-best player, hidden by a hard schedule. Jothi Sai’s {x["rec"]} and {x["dpm"]} per match are only the second-best raw numbers by a small margin, '
    f'but no one had a tougher draw: opponents averaged {x["oppav"]} combined and the draw cost {x["ctx"]} per match. The adjusted strength is {x["adj"]} ({x["adjci"]}). '
    f'Jothi Sai played {x["days"]} of {g["days"]} days, missing all of Week 4.')
x = PF_['John']
VERDICT['John'] = (
    f'{_half_word("John", "The improver", "Strong early, quieter since", "Level over the season, and a regular in finals")}. John’s season numbers ({x["rec"]}, {x["dpm"]} per match) are close to Jothi Sai’s raw line, but they combine a flat first five weeks with a strong Week 6; John played one day of Week 7, then won the W8 D1 title and reached the W8 D2 final (Week 8 {week_fact("John", 8, "rec")}); Week 9 went {week_fact("John", 9, "rec")} with one final, lost 23–25 as seed 1 on W9 D3; Week 10 brought the W10 D1 title with Anto and a lost W10 D2 final{"".join((lambda fs: "; Week " + str(w) + " " + ("so far " if w == LW and _wdays(w) < 3 else "") + "brought " + _and(f"the {d} title with {q}" if won else f"a lost {d} final" for d, won, q, *_ in fs) if fs else "")([f for f in _finals("John", 11) if f[0].split()[0] == f"W{w}"]) for w in range(11, LW + 1))}. '
    f'John’s adjusted strength moved from {x["h1"]} in the first half to {x["h2"]} in the second, and the rating has {"risen" if PL["John"]["wb_now"] > 2 else "gone"} from {x["wb0"]} to {x["wb1"]}. '
    f'John is {_clpos("John")} (close matches and knockouts together) and has won {x["telim"]} of {x["titles"]} titles after coming through an eliminator.')
x = PF_['Pawan']
VERDICT['Pawan'] = (
    f'A reliable mid-table player whose knockout results lag the qualifier form. Pawan is {x["q"]} in qualifiers ({x["qd"]} per match) but {x["ko"]} in knockouts and {x["fin"]} in finals. '
    f'Pawan’s adjusted strength ({x["adj"]}, likely range {x["adjci"]}) is clearly above Dinesh and Pratap but cannot be told apart from zero with full confidence. '
    f'Weeks 6 and 7 were the two weakest weeks of the season — Week 7 ({week_fact("Pawan", 7, "rec")}, {week_fact("Pawan", 7, "diff")}) the worst — and the workbook cut the rating to {x["wblo"]} for a spell (now {x["wb1"]}). Week 8 ({week_fact("Pawan", 8, "rec")}, adjusted {week_fact("Pawan", 8, "adj")} per match) was a clear rebound — seed 1 on W8 D2 and in both finals — and Week 9 ({week_fact("Pawan", 9, "rec")}) brought the W9 D1 title with Anto and places in the W9 D2 and W9 D4 finals; Week 10 ({week_fact("Pawan", 10, "rec")}) was below the season level, with the W10 D2 final lost{"".join("; " + _wk_story("Pawan", w) for w in range(11, LW + 1) if _pdays("Pawan", [w]))}.')
x = PF_['Dinesh']
VERDICT['Dinesh'] = (
    f'A below-average qualifier who becomes dangerous in knockouts. Dinesh’s {x["rec"]} and {x["dpm"]} per match flatter Dinesh slightly: the draw was the most favourable in the group — '
    f'strong partners (average {x["mate"]}) against weaker opponents, worth {x["ctx"]} per match — so the adjusted strength is {x["adj"]}. Against that, Dinesh is {x["ko"]} in knockouts and '
    f'{x["fin"]} in finals, the level {_half_word("Dinesh", "rose between", "fell between", "barely moved between")} the two halves of the season, and Week {_best_wk("Dinesh")} is Dinesh’s best full week. Week 8 ({week_fact("Dinesh", 8, "rec")}) was a sharp step back, with the longest losing run of Dinesh’s season; W9 D1 went 1–4, then Dinesh won the W9 D2 title with Jothi Sai (21–14 over Anto + Pawan), the eighth of the season, on a 3–3 day, and {"reached every final from there to " + _DS[-1] if _DS_END else "has been in every final since"}: {_NW.get(len(_DS), len(_DS))} in a row{"" if _DS_END else " to " + _DS[-1]}, with {_and(f"a {_ORDW.get(_fin_won('Dinesh').index(d) + 1, 'further')} title on {d}" for d in _DS_T[1:])}{" alongside " + next(q for d0, w0, q, *_ in _finals("Dinesh") if d0 in _DS_T[1:]) if len({q for d0, w0, q, *_ in _finals("Dinesh") if d0 in _DS_T[1:]}) == 1 else ""}{_DS_STOP.replace(", a run that", "; the run")}{_DS_BACKT}.')
x = PF_['Pratap']
VERDICT['Pratap'] = (
    f'{"The season’s biggest slide, now steadying" if E["Pratap"]["change"] == min(E[q]["change"] for q in P) else "A heavy Week 6 slide, since steadied"}. Pratap was level with the middle of the group early on — topping the qualifier on three of the first 13 days and winning the W4 D3 title — '
    f'{_half_word("Pratap", "and the adjusted strength rose from", "but the adjusted strength fell from", "and the adjusted strength is about level between the halves,")} {x["h1"]} to {x["h2"]}, {"but" if _half("Pratap") >= 0 else "and"} Week 6 ({week_fact("Pratap", 6, "rec")}, {week_fact("Pratap", 6, "diff")}) was {"the lowest full week (8 or more matches, adjusted for partners and opponents) of any player other than Bhanu" if _worst_full_week("Pratap", 6) else "the low point of Pratap’s season"}. '
    f'Week 7 ({week_fact("Pratap", 7, "rec")}, {week_fact("Pratap", 7, "diff")}) was back to level, Week 8 ({week_fact("Pratap", 8, "rec")}) the same, Week 9 ({week_fact("Pratap", 9, "rec")}) brought a W9 D1 final, a 0–4 W9 D2 qualifier and the W9 D3 and W9 D4 titles with Anto (25–23, then 21–9 as seed 1, topping the qualifier for a fourth time); W10 D1 brought another final, and Pratap missed W10 D2{"".join(f"; on {SH(d)} Pratap {_dayline('Pratap', d)}" for d in _days_after('Pratap', 'W10 D2'))}. Pratap is {"level with" if abs(E["Pratap"]["adj"] - E["Dinesh"]["adj"]) < .25 else "a little ahead of" if E["Pratap"]["adj"] > E["Dinesh"]["adj"] else "a little behind"} Dinesh on the season estimate ({x["adj"]} against {PF_["Dinesh"]["adj"]}), and the workbook rating is back to {x["wb1"]} after a spell at {x["wblo"]} alongside Bhanu.')
# W13 D1, Bhanu's first perfect qualifier day and first time as seed 1 (user update, 2026-12-15): the final as played
_f13 = next(m for m in M if SH(m['day']) == 'W13 D1' and m['stage'] == 'Final')
_bh_a = 'Bhanu' in _f13['A']
_bh_s = (_f13['sa'], _f13['sb']) if _bh_a else (_f13['sb'], _f13['sa'])
_bh_won = _bh_s[0] > _bh_s[1]
_bh_mate = [q for q in (_f13['A'] if _bh_a else _f13['B']) if q != 'Bhanu'][0]
_BH13 = dict(day='W13 D1', res=f"{'won' if _bh_won else 'lost'} {_bh_s[0]}–{_bh_s[1]} with {_bh_mate}")
x = PF_['Bhanu']
VERDICT['Bhanu'] = (
    f'The weakest results in the group by a distance. Bhanu is {x["rec"]} with {x["dpm"]} per match and {_bhanu_rating_txt()}. '
    f'The adjusted strength ({x["adj"]}) is what a team with Bhanu gives up per match against an average pairing. '
    f'Bright spots are few: one title (W6 D3 with John) and Week 6 ({week_fact("Bhanu", 6, "adj")}), the best full week of Bhanu’s season{" until Week " + str(_best_wk("Bhanu")) + " (" + week_fact("Bhanu", _best_wk("Bhanu"), "adj") + ")" if _best_wk("Bhanu") != 6 else ""}. {"Every full week since has been" if _best_wk("Bhanu") == 6 else "The full weeks from 7 to 12 were all"} worse, Weeks 9 and 10 ({week_fact("Bhanu", 9, "adj")}, {week_fact("Bhanu", 10, "adj")}) among the weakest of all — '
    f'until {_BH13["day"]}, when Bhanu won all four qualifier matches, was seeded first for the first time and reached the final ({_BH13["res"]}){"".join(f"; on {SH(d)} Bhanu {_dayline('Bhanu', d)}" for d in _days_after("Bhanu", "W13 D1"))}. '
    f'The last {K("recentN")} matches ({x["rrec"]}, {x["rdpm"]} per match) are {_rel("Bhanu")} the season average.')

def _move_txt(e):
    m = e.get('rank_move') or 0
    return f' · {"▲" if m > 0 else "▼"} {abs(m)} since {e["rank_prev_day"]}' if m else (f' · no change since {e["rank_prev_day"]}' if e.get('rank_prev_day') else '')


def ov_breakdown(p):
    """overall rank card: what each measure adds, the total, and the players directly above and below"""
    import ranking as RK
    e = E[p]; order = sorted(P, key=lambda q: E[q]['overall_rank']); i = order.index(p)
    raw = {'win_pct': pct(PL[p]['win_pct']), 'elo': num(e['elo']), 'adj': sg(e['adj']), 'titles': str(PL[p]['titles']),
           'form10': f'{e["form10_record"]} · {sg(e["form10"])}'}
    seg = ''.join(f'<i class="ob-s ob-{k}" style="--w:{e["oc_" + k]}%" title="{lbl}: +{e["oc_" + k]:.1f} points"></i>' for k, lbl, _, _ in RK.WEIGHTS)
    rows = ''.join(
        f'<tr><th scope="row"><span class="ob-dot ob-{k}"></span>{lbl}<small>{"Season · all " + str(N) + " matches" if sc == "season" else "Last 10 matches · " + e["form10_from"] + " to " + e["form10_to"]}</small></th>'
        f'<td>{raw[k]}</td><td><span class="ob-bar"><i style="--v:{e["ov_" + k]}%"></i></span>{e["ov_" + k]:.0f}</td><td>× {int(w * 100)}%</td><td class="ob-c">+{e["oc_" + k]:.1f}</td></tr>'
        for k, lbl, w, sc in RK.WEIGHTS)
    def nb(q, rel):
        if q is None:
            return f'<div class="ob-nb ob-none"><small>{rel}</small><b>{"No. 1" if rel == "Above" else "Last"}</b><span>{"Nobody above: top of the table" if rel == "Above" else "Nobody below: bottom of the table"}</span></div>'
        d = {k: round(e['oc_' + k] - E[q]['oc_' + k], 1) for k, _, _, _ in RK.WEIGHTS}
        gap = round(e['overall'] - E[q]['overall'], 1)
        chips = ''.join(f'<span class="{"up" if d[k] > 0 else "dn" if d[k] < 0 else ""}">{lbl} {("+" if d[k] > 0 else "−" if d[k] < 0 else "±")}{abs(d[k]):.1f}</span>' for k, lbl, _, _ in RK.WEIGHTS)
        return (f'<div class="ob-nb" style="--pc:var(--series-{P.index(q) + 1})"><small>{rel} · #{E[q]["overall_rank"]}</small><b>{q} <em>{E[q]["overall"]:.1f}</em></b>'
                f'<span>{p} is {abs(gap):.1f} {"behind" if gap < 0 else "ahead" if gap > 0 else "level"}</span><div class="ob-chips">{chips}</div></div>')
    m = e.get('rank_move') or 0
    mv = (f'<span class="ob-mv {"up" if m > 0 else "dn" if m < 0 else ""}">{"▲ " + str(m) if m > 0 else "▼ " + str(-m) if m < 0 else "="}'
          f'<small>{"since " + e["rank_prev_day"] if e.get("rank_prev_day") else ""}</small></span>')
    hist = [h for h in e.get('rank_hist', []) if h]
    spark = ''
    if len(hist) > 1:
        n = len(hist); W_, H_ = 220, 54
        pts = ' '.join(f'{k / (n - 1) * W_:.1f},{(h - 1) / 6 * (H_ - 8) + 4:.1f}' for k, h in enumerate(hist))
        spark = (f'<figure class="ob-spark"><svg viewBox="0 0 {W_} {H_}" preserveAspectRatio="none" aria-hidden="true"><polyline points="{pts}"/></svg>'
                 f'<figcaption>Overall rank after each day · best #{min(hist)}, worst #{max(hist)}</figcaption></figure>')
    return (f'<div class="bx-card ob" style="--pc:var(--series-{P.index(p) + 1})"><div class="bx-card-head"><h3>Overall ranking</h3>{tag("e")}</div>'
            f'<div class="ob-top"><div class="ob-rank"><small>Rank</small><b>#{e["overall_rank"]}</b>{mv}</div>'
            f'<div class="ob-score"><small>Overall score</small><b>{e["overall"]:.1f}<span>/100</span></b><div class="ob-stack" role="img" aria-label="Score made of: '
            + ', '.join(f'{lbl} {e["oc_" + k]:.1f}' for k, lbl, _, _ in RK.WEIGHTS) + f'">{seg}</div></div>{spark}</div>'
            f'<div class="ob-w"><table class="ob-t"><thead><tr><th>Measure</th><th>Value</th><th>0–100</th><th>Weight</th><th>Adds</th></tr></thead><tbody>{rows}</tbody>'
            f'<tfoot><tr><th scope="row">Total weighted score</th><td></td><td></td><td>100%</td><td class="ob-c">{e["overall"]:.1f}</td></tr></tfoot></table></div>'
            f'<div class="ob-nbs">{nb(order[i - 1] if i > 0 else None, "Above")}{nb(order[i + 1] if i + 1 < len(order) else None, "Below")}</div>'
            f'<p class="bx-note">Each measure is scaled across the group (lowest 0, highest 100), multiplied by its weight, and added. '
            f'Win %, Elo, adjusted strength and titles are season totals; recent form is the last 10 matches only, as points per match above what partner and opponents predict. '
            f'Neighbour chips show where {p} gains (+) or loses (−) points against that player.</p></div>')


for i, p in enumerate(P):
    x = PF_[p]; e = E[p]; sl = SLUG[p]
    A(f'<article class="bx-pr" id="p-{sl}" data-player="{sl}"{"" if i == 0 else " hidden"}>')
    A(f'<div class="bx-pr-head"><h3 class="bx-pr-name">{p}</h3>'
      f'<p class="bx-pr-sub">Overall rank <b>{e["overall_rank"]}</b> of {g["players"]} ({e["overall"]:.1f}/100){_move_txt(e)} · adjusted rank {pf(p, "rank", num(e["adj_rank"]), "Rank of the season adjusted strength.", "estimate")} · '
      f'workbook rating {x["wb0"]} → {x["wb1"]} · {x["days"]} of {g["days"]} days played</p></div>')
    A(f'<p class="bx-pr-verdict">{VERDICT[p]}</p>')
    A(ov_breakdown(p))
    # stat grid
    stats = [('Matches', x['P']), ('Won–lost', x['rec']), ('Win rate', x['pct']), ('90% range', x['ci']),
             ('Points for', x['PF']), ('Points against', x['PA']), ('Points difference', x['diff']), ('Per match', x['dpm']),
             ('Average winning margin', x['aw']), ('Average losing margin', x['al']), ('Qualifier', x['q']), ('Knockout', x['ko']),
             ('Eliminators', x['el']), ('Finals', x['fin']), ('Titles', x['titles']), ('Titles, Day 1 excluded', x['tconf']),
             ('Rating at start', x['wb0']), ('Rating now', x['wb1']), ('Rating range', f'{x["wblo"]}–{x["wbhi"]}'), ('Elo at season end', x['elo'])]
    A(f'<div class="bx-card"><div class="bx-card-head"><h3>Season line</h3>{tag("m")}</div><dl class="bx-stats">')
    for lbl, val in stats:
        A(f'<div><dt>{lbl}</dt><dd>{val}</dd></div>')
    A('</dl><p class="bx-note">Win-rate range and Elo are estimates; the rest are counts from the match log.</p></div>')
    # charts
    A('<div class="bx-grid">')
    A(card('Day by day', chart('p-daily', 'daily', 240, f' data-player="{p}"'), 'm', 'Points difference each session day. Filled dots mark titles, open dots finals lost.'))
    A(card('Week by week', table('weekly', 'key', [('label', 'Week', 'text', False), ('days', 'Days', 'int', True), ('record', 'W–L', 'text', True),
                                                   ('win_pct', 'Win %', 'pct', True), ('diff', 'Diff', 's0', True), ('dpm', 'Per match', 's2', True), ('adj', 'Adjusted', 's2', True)],
                                   where=f'player={p}', sort='week'), 'm', 'Adjusted is an estimate: the week’s margins with partners’ and opponents’ season estimates taken out.'))
    A('</div><div class="bx-grid">')
    A(card('Elo rating', chart('p-elo', 'daily', 220, f' data-player="{p}"'), 'e', f'After each match day. The dashed line at {K("elostart")} is where everyone started.'))
    A(card('Win rate trend', chart('p-wr', 'daily players', 220, f' data-player="{p}"'), 'm', f'Share of the latest {K("recentN")} matches won, after each match day. The dashed line is the season win rate.'))
    A('</div><div class="bx-grid">')
    A(card('With each partner', chart('p-partners', 'partners', 250, f' data-player="{p}"'), 'm', f'Points difference per match with each partner; label shows record and matches. Fewer than {K("regular")} matches is too few to judge.'))
    A(card('Against each opponent', chart('p-opps', 'opponents', 250, f' data-player="{p}"'), 'm', 'Win rate in matches where that player was on the other side. Each match counts against both opponents.'))
    A('</div>')
    # narrative blocks
    pr = partner_rows(p); best_p = max(pr, key=lambda r: r['dpm']); worst_p = min(pr, key=lambda r: r['dpm'])
    orr = opp_rows(p); fav = max(orr, key=lambda r: r['win_pct']); tough = min(orr, key=lambda r: r['win_pct'])
    A('<div class="bx-grid">')
    body = (f'<ul class="bx-list">'
            f'<li><b>Rating path.</b> Workbook rating {x["wb0"]} → {x["wb1"]} (range {x["wblo"]}–{x["wbhi"]}); Elo ends at {x["elo"]}. '
            f'Adjusted strength {x["h1"]} in the first half, {x["h2"]} in the second ({x["chg"]}, likely range {x["chgci"]}).</li>'
            f'<li><b>Best week.</b> Week {x["bw"]["week"]}: {x["bwrec"]}, {x["bwd"]} (adjusted {x["bwa"]} per match).</li>'
            f'<li><b>Worst week.</b> Week {x["ww"]["week"]}: {x["wwrec"]}, {x["wwd"]} (adjusted {x["wwa"]} per match).</li>'
            f'<li><b>Recent form.</b> Last {K("recentN")} matches {x["rrec"]} at {x["rdpm"]} per match, against {x["dpm"]} for the season; recent-form level {x["radj"]}.</li>'
            f'<li><b>Streaks.</b> Longest winning run {x["sw"]} ({x["swspan"]}); longest losing run {x["sl"]} ({x["slspan"]}).</li></ul>')
    A(card('Form and progression', body, 'e'))
    body = (f'<ul class="bx-list">'
            f'<li><b>Best regular partner.</b> {best_p["partner"]}: {partner_fact(p, best_p["partner"])} ({partner_fact(p, best_p["partner"], "dpm")} per match over {partner_fact(p, best_p["partner"], "n")}).</li>'
            f'<li><b>Weakest regular partner.</b> {worst_p["partner"]}: {partner_fact(p, worst_p["partner"])} ({partner_fact(p, worst_p["partner"], "dpm")} per match over {partner_fact(p, worst_p["partner"], "n")}).</li>'
            f'<li><b>Most favourable opponent.</b> {fav["opponent"]}: {opp_fact(p, fav["opponent"])} ({opp_fact(p, fav["opponent"], "pct")}).</li>'
            f'<li><b>Hardest opponent.</b> {tough["opponent"]}: {opp_fact(p, tough["opponent"])} ({opp_fact(p, tough["opponent"], "pct")}).</li>'
            f'<li><b>Against strong pairs.</b> {band_fact(p, "strong")} against opposing pairs rated above {K("band")} combined, with {band_fact(p, "strong", "exp")} wins expected.</li>'
            f'<li><b>Under pressure.</b> Close matches {x["c3"]} ({x["c3v"]} versus expectation); knockouts {x["ko"]} ({x["kov"]}); finals {x["fin"]} ({x["finv"]}).</li></ul>'
            f'<p class="bx-note">Regular partner means {K("regular")} or more matches together; opponents need {K("oppmin")} or more meetings.</p>')
    A(card('Partners, opponents and pressure', body, 'm'))
    A('</div>')
    A(f'<p class="bx-pr-foot">Strengths, weaknesses, training priorities and next-month targets for {p} are on the <a href="#sw-{sl}" class="bx-jump">Strengths and targets</a> tab.</p>')
    A('</article>')
A('</section>')

# ================================================================ WEEKLY
A('<section class="bx-sec" id="weekly" data-panel="weekly" hidden>')
A('<h2>Weekly performance</h2>')
A(f'<p class="bx-prose">Weeks are unequal — {g["wkrange"]} session days — and players missed different weeks (John Week 3, Jothi Sai Week 4, Pratap Week 5; Bhanu missed W8 D1, W9 D1 and W9 D2; {"; ".join(f"{_and(_absent(d))} missed {SH(d)}" for d in days if d.startswith('W') and int(d[1:].split()[0]) >= 10 and _absent(d))}; Week {LW} has {_NUMW.get(_wdays(LW), _wdays(LW))} day{"s" if _wdays(LW) != 1 else ""} so far), so compare rates per match, not totals. '
  f'“Adjusted” removes partners’ and opponents’ season strength from each margin; it is the fairest single number for comparing a player’s weeks.</p>')
A(card('Adjusted performance by week', chart('c-weekheat', 'weekly', 330), 'e', 'Each cell is the player’s average adjusted margin per match that week, with the week’s record. Blank cells are weeks not played.', cid='ch-weekheat', wide=True))
A(card('Every player, every week', table('weekly', 'key', [('player', 'Player', 'text', False), ('label', 'Week', 'text', False), ('days', 'Days', 'int', True),
                                                           ('P', 'P', 'int', True), ('record', 'W–L', 'text', True), ('win_pct', 'Win %', 'pct', True),
                                                           ('diff', 'Diff', 's0', True), ('dpm', 'Per match', 's2', True), ('adj', 'Adjusted', 's2', True)],
                                      sort='player,week', maxh=True), 'm', 'Sort any column. Adjusted is an estimate.', wide=True))
A('<div class="bx-grid">')
body = '<ul class="bx-list">'
for p in P:
    x = PF_[p]
    body += (f'<li><b>{p}.</b> Best Week {x["bw"]["week"]} ({x["bwrec"]}, adjusted {x["bwa"]}); worst Week {x["ww"]["week"]} ({x["wwrec"]}, adjusted {x["wwa"]}).</li>')
body += f'</ul><p class="bx-note">Weeks with fewer than {K("weekmin")} matches are not eligible.</p>'
A(card('Best and worst week', body, 'm'))
body = '<ul class="bx-list">'
for p in P:
    x = PF_[p]
    body += f'<li><b>{p}.</b> Last {K("recentN")}: {x["rrec"]}, {x["rdpm"]} per match · season {x["dpm"]} · recent-form level {x["radj"]} vs season {x["adj"]}.</li>'
body += '</ul>'
A(card('Recent form against the season', body, 'm', f'Last {K("recentN")} matches is the same sample size for everyone.'))
A('</div>')
x = PF_
A(card('Who is improving, declining or holding steady', (
    f'<ul class="bx-list">'
    f'<li><b>{_half_word("Dinesh", "Improving", "Cooling", "Level on the season")}{", but dipping now" if _SLUMP == "Dinesh" else ""} — Dinesh.</b> Dinesh {_half_word("Dinesh", "rose", "fell", "barely moved")} between halves ({x["Dinesh"]["chg"]}) with a trend of {x["Dinesh"]["tr"]}{", " + _gain_word("Dinesh") if _half("Dinesh") > 0 else ""}: after the Week 8 dip ({week_fact("Dinesh", 8, "rec")}) came {_NW.get(len(_DS), len(_DS))} finals in a row from {_DS[0]} to {_DS[-1]}, with {_NW.get(len(_DS_T), len(_DS_T))} titles{_DS_STOP.replace(", a run that", "; the run")}{_DS_BACKT}. '
    + (f'The last {K("recentN")} ({x["Dinesh"]["rrec"]}, {x["Dinesh"]["rdpm"]} per match against {x["Dinesh"]["dpm"]}) are the biggest drop against a player’s own season. ' if _SLUMP == 'Dinesh' else '')
    + f'The likely range for the change {"still includes zero, so it is a hint rather than proof" if E["Dinesh"]["change_lo"] < 0 < E["Dinesh"]["change_hi"] else "leaves out zero"}.</li>'
    f'<li><b>{_JO_LBL} — John.</b> John {_half_word("John", "rose", "fell", "barely moved")} between halves ({x["John"]["chg"]}) {_half_word("John", "on the strength of Week 6, but", "despite a strong Week 6;", "even with a strong Week 6;")} the daily trend is {_trend_word("John")} ({x["John"]["tr"]}) and the last {K("recentN")} are {x["John"]["rrec"]}, with {(lambda ws: "the " + _and(ws) + (" titles" if len(ws) > 1 else " title"))([d for d, won, *_ in _finals("John", 10) if won])} and {(lambda ls: "a lost " + ls[0] + " final" if len(ls) == 1 else "lost finals on " + _and(ls))([d for d, won, *_ in _finals("John", 10) if not won])}.</li>'
    f'<li><b>{"Dipping" if _SLUMP == "Jothi Sai" or _JS_DIP else "Recovering"} — Jothi Sai (recent).</b> Jothi Sai {_half_word("Jothi Sai", "rose", "fell", "barely moved")} between halves ({x["Jothi Sai"]["chg"]}), but the last {K("recentN")} ({x["Jothi Sai"]["rrec"]}, {x["Jothi Sai"]["rdpm"]} per match against {x["Jothi Sai"]["dpm"]}) '
    f'{"are the biggest drop against a player’s own season" if _SLUMP == "Jothi Sai" else "are well below the season level" if _JS_DIP else "are still below the season level" if PL["Jothi Sai"]["recent_dpm"] < PL["Jothi Sai"]["dpm"] else "are back above the season level after a dip"}: 0–4 on W9 D3, out on the W9 D4 recount and a 3–21 eliminator defeat on W10 D1'
    f'{"".join(f"; then on {SH(d)} Jothi Sai {_dayline('Jothi Sai', d)}" for d in _days_after("Jothi Sai", "W10 D1"))}.</li>'
    f'<li><b>{_PW_LBL} — Pawan.</b> Pawan {_half_word("Pawan", "rose", "fell", "barely moved")} between halves ({x["Pawan"]["chg"]}). Weeks 8 and 9 ({week_fact("Pawan", 8, "rec")}, {week_fact("Pawan", 9, "rec")}) repaired the Week 6–7 slump, but Week 10 was {week_fact("Pawan", 10, "rec")}{"".join(", " + _wk_story("Pawan", w) for w in range(11, LW + 1) if _pdays("Pawan", [w]))}{_flop("Pawan")}, and the last {K("recentN")} are {x["Pawan"]["rrec"]} at {x["Pawan"]["rdpm"]} per match against {x["Pawan"]["dpm"]} for the season{", the biggest drop against a player’s own season" if _SLUMP == "Pawan" else ""}.</li>'
    + (f'<li><b>Declining — Pratap (season), now turning.</b> Pratap’s trend of {x["Pratap"]["tr"]} (t = {x["Pratap"]["trt"]}) was the one clear decline after Week 6, but level Weeks 7–9 ({week_fact("Pratap", 7, "rec")}, {week_fact("Pratap", 8, "rec")}, {week_fact("Pratap", 9, "rec")}) have pulled it back inside chance, and the W9 D3 and W9 D4 titles followed. '
       if E["Pratap"]["trend21"] <= -0.5 else
       f'<li><b>Recovering — Pratap.</b> After the Week 6 slide Pratap’s season trend is back to flat ({x["Pratap"]["tr"]}, t = {x["Pratap"]["trt"]}): level Weeks 7–9 ({week_fact("Pratap", 7, "rec")}, {week_fact("Pratap", 8, "rec")}, {week_fact("Pratap", 9, "rec")}) pulled it back, the W9 D3 and W9 D4 titles followed{", and Pratap topped the " + SH(LAST) + " qualifier" if _seed("Pratap", SH(LAST)) == 1 else ""}. ')
    + f'Pratap’s last {K("recentN")} ({x["Pratap"]["rrec"]}, {x["Pratap"]["rdpm"]} per match against {x["Pratap"]["dpm"]}) {"are the biggest rise against a player’s own season" if _RISE == "Pratap" else f"are still above the season level; {_RISE} now has the biggest rise" if PL["Pratap"]["recent_dpm"] > PL["Pratap"]["dpm"] else "are below the season level again"}.</li>'
    f'<li><b>Holding steady — Anto{"" if abs(E["Bhanu"]["trend21"]) >= 1.5 else ", Bhanu"}.</b> Anto ({x["Anto"]["tr"]}) has no meaningful trend.</li>'
    + (f'<li><b>Slipping — Bhanu.</b> Bhanu dipped in Weeks 4–5, recovered in Week 6 and slipped back after it: the trend of {x["Bhanu"]["tr"]} is {"the steepest fall in the group" if E["Bhanu"]["trend21"] == min(E[q]["trend21"] for q in P) else "downward"}, though {"still within chance" if abs(E["Bhanu"]["trend_t"]) < 2 else "now beyond chance"} (t = {x["Bhanu"]["trt"]}).</li>'
       if E["Bhanu"]["trend21"] <= -1.5 else f'<li>Bhanu dipped in Weeks 4–5, recovered in Week 6 and slipped back after it{f", until Week {_best_wk('Bhanu')}, the best adjusted week of Bhanu’s season" if _best_wk("Bhanu") > 6 else ""} ({x["Bhanu"]["tr"]}, within chance).</li>') + '</ul>'
    f'<p class="bx-note">Trend is the fitted change in daily adjusted performance across the season; half-season change compares separate fits of the first {g["half"]} and last {g["half2"]} days.</p>'), 'e', wide=True))
A('</section>')

# ================================================================ PARTNERSHIPS
A('<section class="bx-sec" id="partners" data-panel="partners" hidden>')
A('<h2>Partnership analysis</h2>')
ajp = PAIRS['Anto + Jothi Sai']; jdp = PAIRS['John + Dinesh']; dbp = PAIRS['Dinesh + Bhanu']; ppp = max(T['pairs'], key=lambda q: q['P'])
nz = sum(1 for x in T['pairs'] if abs(x['z']) > 1.645)
A(f'<p class="bx-prose">Partnerships here are assigned, not chosen: the workbook builds balanced teams from its ratings, so strong players are usually paired with weak ones. '
  f'That makes a raw partnership record mostly a measure of the two players’ combined strength. To find genuine chemistry, each pair’s results are compared with what the two '
  f'players’ separate estimates predict against the opponents they actually met. Out of {fm("pr.n", num(len(T["pairs"])), "Distinct partnerships that played at least once.")} partnerships, '
  f'{fe("pr.nz", num(nz) if nz else "none", "Pairs whose result versus expectation is more than 1.645 standard errors from zero.")} {"differs" if nz <= 1 else "differ"} from expectation by more than chance would usually allow '
  f'— no more than chance alone would produce across that many pairs. In short, there is no reliable evidence of special chemistry or clashes; partnership results are explained by individual strength.</p>')
A('<div class="bx-grid">')
A(card('Partnership matrix', chart('c-pairmatrix', 'pairs', 380), 'm', f'Points difference per match for each pair, with record. Faded cells have fewer than {K("regular")} matches.', cid='ch-pairmatrix'))
A(card('Results versus expectation', chart('c-pairvs', 'pairs', 520), 'e', 'Actual minus expected points per match for each pair, with its likely range either side. Bars crossing zero mean no clear chemistry either way.', cid='ch-pairvs'))
A('</div>')
A(card('Key partnership findings', (
    f'<ul class="bx-list">'
    f'<li><b>Best record: Anto + Jothi Sai, {fm("pr.aj.rec", ajp["record"], "Wins–losses as partners.")}</b> at {fm("pr.aj.dpm", sg(ajp["dpm"]), "Points difference per match as partners.")} per match. '
    f'That is almost exactly what two of the strongest players should produce ({fe("pr.aj.exp", sg(ajp["exp_dpm"]), "Expected points difference per match for the pair.")} expected), so it is strength, not chemistry. '
    f'It is also a small sample, because the balancing draw rarely puts them together.</li>'
    f'<li><b>Strongest chemistry signal: John + Dinesh, {fm("pr.jd.rec", jdp["record"], "Wins–losses as partners.")}</b> but {fm("pr.jd.dpm", sg(jdp["dpm"]), "Points difference per match as partners.")} per match against '
    f'{fe("pr.jd.exp", sg(jdp["exp_dpm"]), "Expected points difference per match for the pair.")} expected ({fe("pr.jd.vs", sg(jdp["vs_exp"]), "Actual minus expected per match.")}). '
    f'Suggestive over {fm("pr.jd.n", num(jdp["P"]), "Matches together.")} matches, not proven.</li>'
    f'<li><b>Most frequent pair: {ppp["key"]}</b>, {fm("pr.pp.n", num(ppp["P"]), "Matches together.")} matches, {fm("pr.pp.rec", ppp["record"], "Wins–losses as partners.")} — slightly {"better" if ppp["vs_exp"] > 0 else "worse"} than expected ({fe("pr.pp.vs", sg(ppp["vs_exp"]), "Actual minus expected per match.")}).</li>'
    f'<li><b>Worst record: Dinesh + Bhanu, {fm("pr.db.rec", dbp["record"], "Wins–losses as partners.")}</b>, {fm("pr.db.dpm", sg(dbp["dpm"]), "Points difference per match as partners.")} per match over only '
    f'{fm("pr.db.n", num(dbp["P"]), "Matches together.")} matches. The workbook kept them apart from W6 D2 until W7 D3, when the five-player rotation paired them in a qualifier and the eliminator; both were lost. W8 D2 and W9 D3, with all seven players, kept them apart again; W9 D4’s three-eliminator format put them together once more, a 21–23 defeat in Eliminator 2, and the five-player W10 D2 rotation did again (12–21){_db_since()}.</li>'
    f'<li><b>Partnering Bhanu</b> costs every partner except Anto heavily. Anto + Bhanu went {partner_fact("Anto", "Bhanu")} — better than expected ({partner_fact("Anto", "Bhanu", "vs")}) — '
    f'while Pawan + Bhanu went {partner_fact("Pawan", "Bhanu")} and Pratap + Bhanu {partner_fact("Pratap", "Bhanu")}.</li></ul>'), 'm', wide=True))
body = '<ul class="bx-list">'
for p in P:
    pr = partner_rows(p); b = max(pr, key=lambda r: r['dpm']); w = min(pr, key=lambda r: r['dpm'])
    body += (f'<li><b>{p}.</b> Best {b["partner"]} ({partner_fact(p, b["partner"])}, {partner_fact(p, b["partner"], "dpm")}); '
             f'worst {w["partner"]} ({partner_fact(p, w["partner"])}, {partner_fact(p, w["partner"], "dpm")}). Partners do {PF_[p]["upl"]} points per match better with {sname(p)} than without, on average.</li>')
body += f'</ul><p class="bx-note">Only partners with {K("regular")} or more matches together are named.</p>'
A(card('Best and worst partner for each player', body, 'm', wide=True))
A(card('All partnerships', table('pairs', 'key', [('key', 'Pair', 'text', False), ('P', 'P', 'int', True), ('record', 'W–L', 'text', True), ('win_pct', 'Win %', 'pct', True),
                                                 ('ci_lo', 'Low', 'pct0', True), ('ci_hi', 'High', 'pct0', True), ('dpm', 'Per match', 's2', True),
                                                 ('exp_dpm', 'Expected', 's2', True), ('vs_exp', 'Versus expected', 's2', True), ('vs_exp_se', '± error', 'f1', True), ('sample', 'Sample', 'text', False)],
                                sort='-P', maxh=True), 'm', 'Low and high are the 90% range for the win rate. Expected and versus expected are estimates.', wide=True))
A('</section>')

# ================================================================ OPPONENTS
A('<section class="bx-sec" id="opponents" data-panel="opponents" hidden>')
A('<h2>Opponent analysis</h2>')
maxadj = max(abs(x['adj']) for x in T['opponents'] if x['P'] >= 15)
SHORT_STRONG = min(P, key=lambda p: BAND[f'{p}|strong']['vs_exp'])
A(f'<p class="bx-prose">In doubles each match puts a player against two opponents at once, and every opponent also had a partner, so a head-to-head record is shared credit. '
  f'Records against the strongest players are poor for everyone simply because those players are strong. The useful question is whether anyone does unusually well or badly '
  f'against a particular opponent once strength is accounted for. The answer is no: across all pairings with {K("oppmin")} or more meetings, the largest such deviation is '
  f'{fe("op.maxadj", f"{maxadj:.1f}", "Largest absolute difference between a player’s adjusted performance against one opponent and their overall adjusted performance (15+ meetings).")} points per match, '
  f'within normal match-to-match noise. There are no hidden “bogey” matchups in this data.</p>')
A('<div class="bx-grid">')
A(card('Head-to-head matrix', chart('c-oppmatrix', 'opponents', 380), 'm', 'Row player’s win rate in matches where the column player was on the other side, with record.', cid='ch-oppmatrix'))
A(card('Against strong, middle and weak pairs', table('bands', 'key', [('player', 'Player', 'text', False), ('band', 'Opposition', 'text', False), ('P', 'P', 'int', True),
                                                                      ('record', 'W–L', 'text', True), ('win_pct', 'Win %', 'pct', True), ('dpm', 'Per match', 's2', True),
                                                                      ('exp_W', 'Expected wins', 'f1', True), ('vs_exp', 'Versus expected', 's1', True)],
                                     sort='player,band', maxh=True), 'm', f'Opposing pairs grouped by combined season estimate: strong above {K("band")}, weak below {K("bandneg")}. Expected wins are model estimates.'))
A('</div>')
body = '<ul class="bx-list">'
for p in P:
    orr = opp_rows(p); fav = max(orr, key=lambda r: r['win_pct']); tough = min(orr, key=lambda r: r['win_pct'])
    body += (f'<li><b>{p}.</b> Most favourable {fav["opponent"]} ({opp_fact(p, fav["opponent"])}); hardest {tough["opponent"]} ({opp_fact(p, tough["opponent"])}); '
             f'against strong pairs {band_fact(p, "strong")} ({band_fact(p, "strong", "dpm")} per match, {band_fact(p, "strong", "exp")} wins expected).</li>')
body += '</ul>'
A(card('Each player’s matchups', body, 'm', f'Opponents with {K("oppmin")} or more meetings.', wide=True))
A(card('What stands out', (
    f'<ul class="bx-list"><li><b>Anto is the only player who breaks even against strong pairs</b> ({band_fact("Anto", "strong")}, {band_fact("Anto", "strong", "dpm")} per match).</li>'
    f'<li><b>{SHORT_STRONG} falls furthest short against strong pairs</b>: {band_fact(SHORT_STRONG, "strong")} with {band_fact(SHORT_STRONG, "strong", "exp")} expected.</li>'
    f'<li><b>John’s hardest opponents are Anto and Jothi Sai</b>, almost equally ({opp_fact("John", "Anto")} and {opp_fact("John", "Jothi Sai")}).</li>'
    f'<li><b>Jothi Sai met Anto {opp_fact("Jothi Sai", "Anto", "n")} times</b>, the most frequent opposing pair in the league, and won {opp_fact("Jothi Sai", "Anto", "pct")}. '
    f'The draw puts the top two on opposite sides, which is the main reason Jothi Sai’s raw record sits below the adjusted level.</li></ul>'), 'm', wide=True))
A('</section>')

# ================================================================ PRESSURE
A('<section class="bx-sec" id="pressure" data-panel="pressure" hidden>')
A('<h2>Pressure and consistency</h2>')
A(f'<p class="bx-prose">{g["le3"]} of {g["n"]} matches ({g["le3p"]}) were decided by {K("close3")} points or fewer and {g["le5"]} ({g["le5p"]}) by {K("close5")} or fewer; {g["deuce"]} went past {K("game")}. '
  f'Finals were the tightest stage (average margin {g["mf"]} against {g["mq"]} in qualifiers). Win rates in close matches mostly reflect team strength, so each player’s close-match '
  f'and knockout wins are compared with what their predicted margins imply. With these sample sizes, a gap needs to be about twice the normal luck range before it means much.</p>')
A('<div class="bx-grid">')
A(card('Wins above expectation under pressure', chart('c-clutch', 'pressure', 320), 'e', f'Close matches ({K("close3")} points or fewer) and knockout matches, actual wins minus expected. Whiskers show the normal luck range either side.', cid='ch-clutch'))
A(card('Day-to-day consistency', chart('c-consist', 'daily estimates', 320), 'e', 'Each dot is one session day’s adjusted performance. The shaded band is the spread match noise alone would produce around the player’s average.', cid='ch-consist'))
A('</div>')
A(card('Pressure record', table('pressure', 'player', [('player', 'Player', 'text', False), ('c3_record', 'Within 3', 'text', True), ('c3_exp', 'Expected', 'f1', True),
                                                      ('c3_vs', 'Above expected', 's1', True), ('c5_record', 'Within 5', 'text', True), ('deuce_record', 'Past 21', 'text', True),
                                                      ('ko_record', 'Knockout', 'text', True), ('ko_vs', 'KO above expected', 's1', True), ('fin_record', 'Finals', 'text', True),
                                                      ('fin_vs', 'Finals above expected', 's1', True), ('best_win_streak', 'Best run', 'int', True), ('worst_loss_streak', 'Worst run', 'int', True)],
                       sort='-clutch'), 'm', 'Records are measured; expected and above-expected columns are estimates.', wide=True))
x = PF_
A('<div class="bx-grid">')
A(card('Findings', (
    f'<ul class="bx-list">'
    f'<li><b>{CL[0]} is the best performer under pressure</b>: close matches {x[CL[0]]["c3"]} ({x[CL[0]]["c3v"]}, luck range ±{x[CL[0]]["c3sd"]}), knockouts {x[CL[0]]["ko"]} ({x[CL[0]]["kov"]}), finals {x[CL[0]]["fin"]}. '
    f'{CL[1]} is next: close matches {x[CL[1]]["c3"]} ({x[CL[1]]["c3v"]}), knockouts {x[CL[1]]["ko"]} ({x[CL[1]]["kov"]}), finals {x[CL[1]]["fin"]}.</li>'
    f'<li><b>Dinesh lifts in knockouts</b>: {x["Dinesh"]["ko"]} ({x["Dinesh"]["kov"]}) and {x["Dinesh"]["fin"]} in finals, despite a losing qualifier record ({x["Dinesh"]["q"]}).</li>'
    f'<li><b>Anto’s finals are {_vs3(PR["Anto"]["fin_vs"])}</b>: {x["Anto"]["fin"]} with {x["Anto"]["fine"]} wins expected. In Week 6 Anto reached every final and won {fm("anto.w6f", str(finals_in_week("Anto", 6)[0]) + " of " + str(sum(finals_in_week("Anto", 6))), "Week 6 finals won of finals played.")}.</li>'
    f'<li><b>Pawan’s finals remain a weak spot</b>: {x["Pawan"]["fin"]}, {x["Pawan"]["finv"]} wins against expectation. Since Week 8 Pawan {_and(f'{"won" if won else "lost"} the {d} final{" as seed 1" if _seed("Pawan", d) == 1 else ""} with {q} ({sc})' for d, won, q, sc, _ in _finals("Pawan", 8))}.</li>'
    f'<li><b>Bhanu loses more close matches than expected</b>: {x["Bhanu"]["c3"]} against {x["Bhanu"]["c3e"]} expected ({x["Bhanu"]["c3v"]}, {abs(_c3z("Bhanu")):.1f} times the luck range of ±{x["Bhanu"]["c3sd"]}). '
    f'The strongest close-match signal overall is {max(P, key=lambda q: abs(_c3z(q)))}’s ({sg(PR[max(P, key=lambda q: abs(_c3z(q)))]["c3_vs"], 1)}, {max(abs(_c3z(q)) for q in P):.1f} times the spread); {"none reaches twice it, so all could be chance" if round(max(abs(_c3z(q)) for q in P), 1) < 2 else "at about twice it, chance is unlikely but not ruled out"}.</li>'
    f'<li><b>Comebacks cannot be identified</b> because only final scores were recorded. The nearest measurable thing is winning a title after coming through an eliminator: '
    + ', '.join(f'{p} {x[p]["telim"]}' for p in sorted([p for p in P if PL[p]['titles_via_elim']], key=lambda p: -PL[p]['titles_via_elim'])) + '.</li></ul>'), 'e'))
CONS_OK = [q for q in P if E[q]['excess_sd'] < 0.5]
CONS_MID = [q for q in P if 0.5 <= E[q]['excess_sd'] < 1.5 and q != 'Bhanu']
A(card('Consistency', (
    f'<ul class="bx-list">'
    f'<li><b>For {_and(CONS_OK)}, day-to-day swings are no larger than chance.</b> Their daily adjusted performance varies by {_and([x[q]["dsd"] for q in CONS_OK])} points, '
    f'while a day’s handful of noisy matches would produce about {x[CONS_OK[0]]["noise"]} on their own. Good and bad days for {"these " + ["", "one", "two", "three", "four", "five", "six", "seven"][len(CONS_OK)] if len(CONS_OK) > 1 else "this player"} are mostly luck of the draw and the bounce.</li>'
    + (f'<li><b>{_and(CONS_MID)} {"varies" if len(CONS_MID) == 1 else "vary"} a little more than chance</b> ({_and([x[q]["dsd"] for q in CONS_MID])} against about {x[CONS_MID[0]]["noise"]}).</li>' if CONS_MID else '')
    + ''
    f'<li><b>Bhanu is the least consistent</b> ({x["Bhanu"]["dsd"]} against {x["Bhanu"]["noise"]}): good and bad days differ by more than the matches alone explain.</li>'
    f'<li><b>Most consistent results:</b> Anto had a positive points difference on {x["Anto"]["posd"]} of {x["Anto"]["days"]} days and lost by {K("heavy")} or more only {x["Anto"]["heavy"]} times.</li>'
    f'<li><b>Streaks:</b> Anto’s {x["Anto"]["sw"]}-match winning run ({x["Anto"]["swspan"]}) is the season’s longest; Bhanu’s {x["Bhanu"]["sl"]}-match losing run ({x["Bhanu"]["slspan"]}) and Pratap’s {x["Pratap"]["sl"]} ({x["Pratap"]["slspan"]}) the longest losing runs.</li></ul>'), 'e'))
A('</div>')
A('</section>')

# ================================================================ MODELS
A('<section class="bx-sec" id="model" data-panel="model" hidden>')
A('<h2>Advanced statistical analysis</h2>')
A('<p class="bx-plain"><b>In plain words:</b> every match result is used to work out how many points a game each player is worth on their own, after allowing for '
  'the partner and opponents they were drawn with. Because that comes from a limited number of games, each figure has a likely range, found by re-running the '
  'season thousands of times with the match days shuffled. Elo is a simpler rating that goes up with wins and down with losses. The details below are for anyone '
  'who wants the maths; the rest of the site does not need them.</p>')
A('<div class="bx-grid">')
A(card('Adjusted strength with likely ranges (90%)', chart('c-forest', 'estimates', 330), 'e', 'Points a game each player adds to a team compared with an average player. Solid dot: whole season. Hollow dot: recent form (recent days count most). The line is the likely range.', cid='ch-forest'))
A(card('Chance of each final rank', table('estimates', 'player', [('player', 'Player', 'text', False), ('overall_rank', 'Overall #', 'int', True), ('adj_rank', 'Adjusted rank', 'int', True), ('p_first', 'Ranked first', 'pct0', True),
                                                                   ('p_top3', 'Top three', 'pct0', True), ('elo', 'Elo', 'int', True), ('elo_wl', 'Elo, wins only', 'int', True),
                                                                   ('exp_wins', 'Expected wins', 'f1', True), ('wins_vs_exp', 'Wins above expected', 's1', True)], sort='overall_rank'),
           'e', f'Rank chances come from {K("boot")} simulated seasons (whole match days reshuffled). Expected wins use predictions made without each day’s own results.'))
A('</div>')
A(card('Elo rating through the season', chart('c-elo', 'daily', 360), 'e', f'Elo rating after each match day: up with wins, down with losses, more for beating stronger pairs and a little more for big wins. Everyone starts at {K("elostart")}.', cid='ch-elo', wide=True))
A('<div class="bx-grid">')
A(card('Workbook rating by day', chart('c-wbr', 'daily', 300), 'm', f'The {g["wbscale"]} rating the workbook used to make the draw each day. Blank: did not play.', cid='ch-wbr'))
A(card('Season ranking progression', chart('c-bump', 'daily', 300), 'm', 'Rank on cumulative points difference after each day.', cid='ch-bump'))
A('</div>')
A('<div class="bx-grid">')
A(card('Method', (
    f'<ol class="bx-list bx-ol">'
    f'<li><b>Adjusted plus-minus (ridge regression).</b> Each match is one equation: team A’s margin = the two A players’ values − the two B players’ values + noise. '
    f'Solving all {g["n"]} equations together separates each player from partners and opponents. A small ridge penalty (λ = {gm["lam"]}, chosen by leaving out one day at a time) '
    f'keeps estimates stable; values sum to zero, so an estimate of one point means a player adds one point per match more than the average of these {g["players"]} players.</li>'
    f'<li><b>Uncertainty.</b> Whole session days were resampled with replacement {K("boot")} times and the model refitted each time; the middle {K("ci")} of refits gives each interval '
    f'and the rank probabilities.</li>'
    f'<li><b>Form and change.</b> A recency-weighted fit (weights halve every {K("halflife")} session days) estimates current level. Separate fits of the first {g["half"]} and last {g["half2"]} days estimate change. '
    f'Daily adjusted performance — each day’s margins minus what partners and opponents predict — feeds the trend and consistency figures.</li>'
    f'<li><b>Elo.</b> Each player starts at {K("elostart")}. A team’s rating is the average of its two players; after each match both winners gain and both losers lose '
    f'{K("eloK")} × (result − expected), scaled up for wider margins. Elo depends on match order and needs time to settle, so it is a progression view, not the main estimate.</li>'
    f'<li><b>Expectations.</b> A predicted margin and the model’s leftover spread ({gm["sigma"]} points) give each team’s chance of winning. Predictions used for expected wins come from fits '
    f'that leave out the day being predicted.</li></ol>'), 'e'))
A(card('How well it works, and its limits', (
    f'<ul class="bx-list">'
    f'<li><b>Validation.</b> Predicting each day from the other {g["other"]}, the model’s average margin error is {gm["cvmae"]} points against {gm["base"]} for a no-information guess, '
    f'and it names the winner {gm["acc"]} of the time. It explains about {gm["r2"]} of the variation in margins; the rest is ordinary match-to-match variation. Elo picked {gm["elo_acc"]} of winners from W1 D4 on.</li>'
    f'<li><b>The workbook’s own rating</b> uses the same kind of fit'
    + (f' (Season tab: {WB_NOTE["n"]} matches to {AM_LAST}, average error {WB_NOTE["err"]} points a game)' if WB_NOTE['err'] and WB_NOTE['n'] else '')
    + (f' and its note puts Anto at {g["wban"]} a game; ' if _an else f' and its latest note has {WB_PASS.group(1)} passing {WB_PASS.group(2)} on raw strength ({WB_PASS.group(3)} a game to {WB_PASS.group(4)}); ' if WB_PASS else '; ')
    + ''
    f'this model has Anto first in {PF_["Anto"]["pfirst"]} of simulated seasons. The Excel’s latest ratings ({_and(f"{q} {RATE[q]}" for q in sorted(P, key=lambda q: -RATE[q]))}) mostly follow this model’s order, but the whole-number scale hides the gaps: '
    f'{_rate_groups()}. '
    f'This model separates partners and opponents across all {g["n"]} matches.</li>'
    f'<li><b>Additive assumption.</b> The model treats a pair as the sum of two players. The partnership tab checks for chemistry directly and finds none beyond chance.</li>'
    f'<li><b>Constant ability.</b> The season estimate assumes a player’s level is fixed; the recency and half-season fits relax that.</li>'
    f'<li><b>No rally data.</b> Only final scores exist, so nothing here says anything about technique, fitness or tactics.</li>'
    f'<li><b>Small samples.</b> Players have {fm("m.minP", num(min(PL[p]["P"] for p in P)), "Fewest matches played by any player.")}–{fm("m.maxP", num(max(PL[p]["P"] for p in P)), "Most matches played by any player.")} matches. '
    f'Season estimates are good to about {g["ciw"]} points; pair and head-to-head figures are much less certain.</li></ul>'), 'e'))
A('</div>')
A('</section>')

# ================================================================ RANKINGS
A('<section class="bx-sec" id="rankings" data-panel="rankings" hidden>')
A('<h2>Player rankings</h2>')
A('<p class="bx-prose">The overall ranking is the site’s one official order (win % 30%, Elo 30%, adjusted strength 20%, titles 10%, recent form 10%); the other seven rank a single measure each, on a stated basis. Where neighbours cannot be separated statistically the reason column says so. Click a heading to re-sort.</p>')
RANKCATS = [('overall', 'Overall ranking (season score)'), ('form', 'Recent form (last 10 matches)'), ('contribution', 'Individual contribution'), ('consistency', 'Consistency'),
            ('knockout', 'Knockout performance'), ('partnership', 'Partnership performance'), ('improved', 'Most improved'), ('clutch', 'Best clutch performer')]
A('<div class="bx-grid bx-grid-rank">')
for cid, lbl in RANKCATS:
    A(card(lbl, table('rankings', 'key', [('rank', '#', 'int', True), ('player', 'Player', 'text', False), ('metric', 'Measure', 'text', True), ('basis', 'Why', 'text', False)],
                      where=f'category={cid}', sort='rank'), None, None, cid=f'rk-{cid}'))
A('</div>')
A(card('Final comparison', table('comparison', 'player', [
    ('overall_rank', '#', 'int', True), ('player', 'Player', 'text', False), ('overall', 'Overall', 'f1', True), ('record', 'Season W–L', 'text', True), ('win_pct', 'Win %', 'pct', True), ('dpm', 'Diff / match', 's2', True),
    ('form10_record', 'Last 10', 'text', True), ('form10', 'Last 10 form', 's2', True), ('recent_record', 'Last 20', 'text', True), ('recent_dpm', 'Last 20 / match', 's2', True), ('adj', 'Adjusted', 's2', True), ('recent_adj', 'Recent adjusted', 's2', True),
    ('elo', 'Elo', 'int', True), ('wb_now', 'Rating', 'int', True), ('ko_record', 'Knockout', 'text', True), ('titles', 'Titles', 'int', True),
    ('consistency', 'Consistency', 'text', False), ('trend', 'Trend', 'text', False)], sort='overall_rank'), 'm',
    'Ordered by the overall ranking. Overall, last 10 form, adjusted, recent adjusted, Elo, consistency and trend are estimates; the rest are counts.', cid='cmp', wide=True))
x = PF_
HOT = max(P, key=lambda q: E[q]['recent_adj'] - E[q]['adj'])   # the measure behind the Rising Star award
A(card('Verdicts', (
    f'<dl class="bx-awards">'
    f'<div><dt>Best overall player</dt><dd><b>Anto</b> — best record, points difference, titles and adjusted strength; first in {x["Anto"]["pfirst"]} of simulated seasons.</dd></div>'
    f'<div><dt>Best current form</dt><dd><b>Anto</b> — recent form {x["Anto"]["radj"]}, last 20 {x["Anto"]["rrec"]}. {HOT} is furthest above {HOT}’s own season level (recent form {x[HOT]["radj"]} against {x[HOT]["adj"]}).</dd></div>'
    f'<div><dt>Most improved</dt><dd><b>{_IMPR[0]}</b> — {x[_IMPR[0]]["chg"]} between halves, the largest rise, {"with the steepest trend" if _IMPR[0] == max(P, key=lambda q: E[q]["trend21"]) else "trend"} ({x[_IMPR[0]]["tr"]}){f", and {_NW.get(len(_DS), len(_DS))} finals in a row to {_DS[-1]} with {_NW.get(len(_DS_T), len(_DS_T))} titles" if _IMPR[0] == "Dinesh" else ""}. {_and(f"{q} ({x[q]['chg']}, trend {x[q]['tr']})" for q in _IMPR[1:3]) + (" are" if len(_IMPR[1:3]) > 1 else " is") + " next; " if _IMPR[1:] else ""}{max(P, key=lambda q: PL[q]["dpm"] - PL[q]["recent_dpm"])} has dipped lately.</dd></div>'
    f'<div><dt>Most consistent</dt><dd><b>{min(P, key=lambda q: E[q]["daily_sd"])}</b> — the smallest day-to-day spread ({min(E[q]["daily_sd"] for q in P):.2f} points); '
    f'{_steady()} Anto’s results are the most consistent too, ahead on {PL["Anto"]["pos_days"]} of {PL["Anto"]["days"]} days.</dd></div>'
    f'<div><dt>Strongest partnership player</dt><dd><b>Anto</b> — every one of Anto’s partners does better with Anto than without (average {x["Anto"]["upl"]} per match).</dd></div>'
    f'<div><dt>Greatest improvement potential</dt><dd><b>Dinesh</b> — {_half_word("Dinesh", "still above", "below", "holding")} Dinesh’s first-half level, furthest above expectation in knockouts, and with a measurable gap between rounds 1–3 ({x["Dinesh"]["early"]}) and later rounds ({x["Dinesh"]["late"]}). '
    f'Closing that gap would help {"keep Dinesh ahead of Pratap" if E["Dinesh"]["overall_rank"] < E["Pratap"]["overall_rank"] else "Dinesh close in on Pratap"} in the race for fifth.</dd></div></dl>'), None, wide=True))
A('</section>')

# ================================================================ STRENGTHS
A('<section class="bx-sec" id="strengths" data-panel="strengths" hidden>')
A('<h2>Strengths, weaknesses and targets</h2>')
A('<p class="bx-prose">Everything here comes from scores. Training priorities name the match situations the numbers point to; they do not diagnose technique, footwork or fitness, which scores cannot show. '
  'Each target is set from the player’s own season and recent figures shown beside it.</p>')
SW = {}
x = PF_
ANTO_LOW = min(partner_rows('Anto'), key=lambda q: q['vs_exp'])['partner']
SW['Anto'] = dict(
    s=f'Dominant qualifier level: {x["Anto"]["q"]}, {x["Anto"]["qd"]} per match, top of the table on {x["Anto"]["top"]} days — and the only player who breaks even against strong pairs ({band_fact("Anto", "strong")}).',
    w=f'{"Few gaps; finals are the nearest to one" if PR["Anto"]["fin_vs"] > -2 else "Finals"}: {x["Anto"]["fin"]} against {x["Anto"]["fine"]} wins expected ({x["Anto"]["finv"]}), {_vs3(PR["Anto"]["fin_vs"])}. ' + ('That is the most finals lost by anyone in the group.' if all(PL[q]['fin_L'] < PL['Anto']['fin_L'] for q in P if q != 'Anto') else f'Only {_and(q for q in P if PL[q]["fin_L"] > PL["Anto"]["fin_L"])} has lost more.' if sum(PL[q]['fin_L'] > PL['Anto']['fin_L'] for q in P) == 1 else ''),
    imp=f'Results with {ANTO_LOW} ({partner_fact("Anto", ANTO_LOW)}) are below what the pair should produce ({partner_fact("Anto", ANTO_LOW, "vs")} per match), though that is within chance.',
    tr=f'{"Edging up from" if E["Anto"]["trend21"] >= .8 else "Flat at"} a high level: trend {x["Anto"]["tr"]}, recent form {x["Anto"]["radj"]} against {x["Anto"]["adj"]} for the season.',
    pri=['Match-play under final conditions: games started from level late scores, against the strongest available pairs.',
         'Keep partner-neutral habits: Anto’s results hold up with weak partners, so priority is maintaining that rather than changing anything.'])
SW['Jothi Sai'] = dict(
    s=f'Knockouts: eliminators {x["Jothi Sai"]["el"]} and knockouts {x["Jothi Sai"]["ko"]} ({x["Jothi Sai"]["kov"]} above expectation). Jothi Sai also faced the hardest schedule in the group.',
    w=f'Against strong pairs: {band_fact("Jothi Sai", "strong")} with {band_fact("Jothi Sai", "strong", "exp")} wins expected ({band_fact("Jothi Sai", "strong", "dpm")} per match).',
    imp=f'Heavy defeats: {x["Jothi Sai"]["heavy"]} losses by eight or more ({x["Jothi Sai"]["heavyp"]}), {PL["Jothi Sai"]["heavy_rate"] / PL["Anto"]["heavy_rate"]:.1f} times Anto’s rate. Close matches {x["Jothi Sai"]["c3"]}.',
    tr=f'{"Recent dip" if PL["Jothi Sai"]["recent_dpm"] - PL["Jothi Sai"]["dpm"] < -.3 else "Close to the season level lately" if PL["Jothi Sai"]["recent_dpm"] - PL["Jothi Sai"]["dpm"] <= .3 else "Above the season level lately"}: last 20 {x["Jothi Sai"]["rrec"]} ({x["Jothi Sai"]["rdpm"]} per match) against {x["Jothi Sai"]["dpm"]} for the season; the W9 D2 title, then 0–4 on W9 D3, out on the W9 D4 recount and a 3–21 W10 D1 eliminator{_since("Jothi Sai", 11)}.',
    pri=['Limiting runs of lost points once a game turns: practise games started from a deficit.',
         'Close-game finishing: games started level late in the game.'])
SW['John'] = dict(
    s=f'Beating lower-rated pairs: {band_fact("John", "weak")} with {band_fact("John", "weak", "exp")} wins expected{", the most above expectation in the group" if BAND["John|weak"]["vs_exp"] == max(BAND[q + "|weak"]["vs_exp"] for q in P) else ""}. Finals {x["John"]["fin"]} ({x["John"]["finv"]} versus expectation).',
    w=f'Volatility: {x["John"]["heavy"]} heavy defeats ({x["John"]["heavyp"]}) and a poor record against Jothi Sai ({opp_fact("John", "Jothi Sai")}).',
    imp=f'Results with Bhanu ({partner_fact("John", "Bhanu")}) are the worst of John’s regular partnerships.',
    tr=f'{_JO_LBL}: {x["John"]["h1"]} → {x["John"]["h2"]} between halves{" and" if _half("John") * E["John"]["trend21"] > 0 else " but" if _half("John") else ","} a {_trend_word("John")} daily trend ({x["John"]["tr"]}) and last 20 {x["John"]["rrec"]}; the peak was Week 6, {week_fact("John", 6, "rec")} at {week_fact("John", 6, "dpm")} per match.',
    pri=['Consolidate the Week 6 level before treating it as the new baseline: Weeks 7 and 8 were above John’s season level but below Week 6, and Weeks 9 and 10 were below it.',
         'Reducing heavy defeats: games started from a deficit.'])
_PWB = [r_['partner'] for r_ in sorted(PART['Pawan'], key=lambda r_: -r_['vs_exp']) if r_['P'] >= 10][:2]   # Pawan's two best pairs against expectation
SW['Pawan'] = dict(
    s=f'Partnerships: with {_PWB[0]} ({partner_fact("Pawan", _PWB[0])}) and {_PWB[1]} ({partner_fact("Pawan", _PWB[1])}) the pair does better than the two should produce ({partner_fact("Pawan", _PWB[0], "vs")} and {partner_fact("Pawan", _PWB[1], "vs")} per match), and a winning qualifier record over the season ({x["Pawan"]["q"]}).',
    w=f'Swings in form: Week 7 {week_fact("Pawan", 7, "rec")}, {week_fact("Pawan", 7, "diff")} (adjusted {week_fact("Pawan", 7, "adj")} per match) was the worst week of Pawan’s season, two weeks before the W9 D1 title; of the top four only Jothi Sai’s weeks vary more.',
    imp=f'Finals: {x["Pawan"]["fin"]} ({x["Pawan"]["finv"]} versus expectation); knockouts overall {x["Pawan"]["ko"]}.',
    tr=f'{_PW_LBL}: {x["Pawan"]["h1"]} → {x["Pawan"]["h2"]} between halves; Weeks 8–9 ({week_fact("Pawan", 8, "rec")}, {week_fact("Pawan", 9, "rec")}) repaired the Week 6–7 dip, Week 10 was {week_fact("Pawan", 10, "rec")}, and the last 20 are {x["Pawan"]["rrec"]} at {x["Pawan"]["rdpm"]} per match against {x["Pawan"]["dpm"]} for the season.',
    pri=['Final-condition match play: single games to 21 against strong pairs with a result recorded.',
         'Close-game finishing: the close-match record is {0}.'.format(x["Pawan"]["c3"])])
SW['Dinesh'] = dict(
    s=f'Knockouts: {x["Dinesh"]["ko"]} ({x["Dinesh"]["kov"]} above expectation) and finals {x["Dinesh"]["fin"]}.',
    w=f'Early rounds: adjusted {x["Dinesh"]["early"]} in rounds 1–3 against {x["Dinesh"]["late"]} later, and a losing qualifier record ({x["Dinesh"]["q"]}).',
    imp=f'Against strong pairs: {band_fact("Dinesh", "strong")} ({band_fact("Dinesh", "strong", "dpm")} per match).',
    tr=f'{_half_word("Dinesh", "Rising but noisy", "Cooling", "Level but noisy")}: {x["Dinesh"]["h1"]} → {x["Dinesh"]["h2"]} between halves{", " + _gain_word("Dinesh").replace("by far ", "") if _half("Dinesh") > 0 else ""}; trend {x["Dinesh"]["tr"]}; a sharp Week 8 dip ({week_fact("Dinesh", 8, "rec")}, adjusted {week_fact("Dinesh", 8, "adj")}), then {_NW.get(len(_DS), len(_DS))} finals in a row ({_DS[0]} to {_DS[-1]}) and {_NW.get(len(_DS_T), len(_DS_T))} titles{", a run that ended on " + SH(_DS_END["day"]) if _DS_END else ""}; week by week: {_and(f"Week {w} {week_fact('Dinesh', w, 'rec')}" for w in range(9, LW + 1) if _pdays("Dinesh", [w]))}.',
    pri=['Start-of-session readiness: the early-round gap is measured, its cause is not; a structured warm-up game before round 1 is a low-cost test.',
         'Match play against the strongest pairs.'])
SW['Pratap'] = dict(
    s=f'Close matches: {x["Pratap"]["c3"]} ({x["Pratap"]["c3v"]} versus expectation) — Pratap competes in tight games.',
    w=f'Knockouts {x["Pratap"]["ko"]} and eliminators {x["Pratap"]["el"]}; against strong pairs {band_fact("Pratap", "strong")} with {band_fact("Pratap", "strong", "exp")} expected.',
    imp=f'With Dinesh ({partner_fact("Pratap", "Dinesh")}) and Bhanu ({partner_fact("Pratap", "Bhanu")}) both pairs lose more than they win.',
    tr=f'{_half_word("Pratap", "Up on the season", "Down on the season", "Level on the season")}: {x["Pratap"]["h1"]} → {x["Pratap"]["h2"]} between halves; last 20 {x["Pratap"]["rrec"]} at {x["Pratap"]["rdpm"]} per match with {(lambda n: "no titles" if not n else "one title" if n == 1 else f"{_NW.get(n, n)} titles")(_titles_last("Pratap"))}; Week 6 {week_fact("Pratap", 6, "rec")}, {week_fact("Pratap", 6, "diff")}, including {x["Pratap"]["sl"]} straight losses; Weeks 7–9 back to level ({week_fact("Pratap", 7, "rec")}, {week_fact("Pratap", 8, "rec")}, {week_fact("Pratap", 9, "rec")}).',
    pri=[f'Find what changed after Week {_best_wk("Pratap")}, the best week of Pratap’s season; the scores show when, not why.' if _best_wk("Pratap") < max(w["week"] for w in T["weekly"] if w["player"] == "Pratap") else f'Keep what worked in Week {_best_wk("Pratap")}, the best week of Pratap’s season.',
         'Match play against strong pairs, where Pratap’s results fall short of expectation.'])
SW['Bhanu'] = dict(
    s=f'Holding up beside the strongest players: with Anto ({partner_fact("Anto", "Bhanu", "vs")} per match) and Jothi Sai ({partner_fact("Jothi Sai", "Bhanu", "vs")}) the pair beats expectation.',
    w=f'Heavy defeats: {x["Bhanu"]["heavy"]} losses by eight or more ({x["Bhanu"]["heavyp"]}).',
    imp=f'Close matches: {x["Bhanu"]["c3"]} against {x["Bhanu"]["c3e"]} expected ({x["Bhanu"]["c3v"]}).',
    tr=f'Low and variable: Weeks {_and(sorted(_worst_wks("Bhanu")))} were the worst, Week {_best_wk("Bhanu")} the best adjusted week ({week_fact("Bhanu", _best_wk("Bhanu"), "adj")}){", and every week since Week 6 has been lower" if _best_wk("Bhanu") == 6 else ", ahead of Week 6 (" + week_fact("Bhanu", 6, "adj") + ")"}; last 20 {x["Bhanu"]["rrec"]}.',
    pri=['Close-game finishing: games started level late in the game.',
         'Limiting heavy defeats: games started from a deficit.'])
TARGETS = []
def tgt(p, metric, season, recent, target):
    TARGETS.append(dict(key=f'{p}|{len([t for t in TARGETS if t["player"] == p]) + 1}', player=p, metric=metric, season=season, recent=recent, target=target))

def rr(p, n=20):
    vs = [m for m in M if p in m['A'] or p in m['B']][-n:]
    return vs


def l20(p, what, n=20):
    """A target metric over the player's last n matches (same definitions as the season figure)."""
    vs = rr(p, n)
    me = [(m['sa'], m['sb']) if p in m['A'] else (m['sb'], m['sa']) for m in vs]
    opp = [m['B'] if p in m['A'] else m['A'] for m in vs]
    won = [a > b for a, b in me]
    if what == 'final':
        f = [w for m, w in zip(vs, won) if m['stage'] == 'Final']
        return f'{sum(f)}–{len(f) - sum(f)}' if f else 'No final'
    if what in ('q_dpm', 'q_pct'):
        q = [(a, b) for m, (a, b) in zip(vs, me) if m['stage'] == 'Qualifier']
        if not q:
            return 'No qualifiers'
        return sg(sum(a - b for a, b in q) / len(q)) if what == 'q_dpm' else pct(sum(a > b for a, b in q) / len(q))
    if what == 'heavy':
        return pct(sum(b - a >= 8 for a, b in me) / len(me))
    if what in ('c3', 'c3_pct'):
        c = [a > b for a, b in me if abs(a - b) <= 3]
        if not c:
            return 'None'
        return f'{sum(c)}–{len(c) - sum(c)}' if what == 'c3' else f'{pct(sum(c) / len(c))} ({sum(c)}–{len(c) - sum(c)})'
    if what == 'strong':
        s = [w for o, w in zip(opp, won) if E[o[0]]['adj'] + E[o[1]]['adj'] > 1.5]
        return f'{pct(sum(s) / len(s))} ({sum(s)}–{len(s) - sum(s)})' if s else 'None'
    if what == 'lrun':
        run = best = 0
        for w in won:
            run = 0 if w else run + 1; best = max(best, run)
        return num(best)
    if what == 'gap':
        return 'Season only'
    raise KeyError(what)
for p in P:
    xx = PL[p]; rp = PR[p]
for p, rows in {
    'Anto': [('Finals won', xx_ := PL['Anto']['fin_record'], l20('Anto', 'final'), next((t for v, t in ((2 / 3, 'Two of every three'), (.7, 'Seven of every ten'), (.75, 'Three of every four'), (.8, 'Four of every five')) if PL['Anto']['fin_pct'] < v), 'Keep it there')),
             ('Qualifier points difference per match', sg(PL['Anto']['q_dpm']), l20('Anto', 'q_dpm'), _goal(PL['Anto']['q_dpm'], 3, 0.5, lambda v: f'At least {sg(v)}')),
             ('Share of matches lost by 8+', pct(PL['Anto']['heavy_rate']), l20('Anto', 'heavy'), _goal(PL['Anto']['heavy_rate'], 0.08, -0.01, lambda v: f'{v * 100:.0f}% or less'))],
    'Jothi Sai': [('Qualifier win rate', pct(PL['Jothi Sai']['q_pct']), l20('Jothi Sai', 'q_pct'), _goal(PL['Jothi Sai']['q_pct'], 0.58, 0.02, lambda v: f'{v * 100:.0f}% or more')),
                  ('Share of matches lost by 8+', pct(PL['Jothi Sai']['heavy_rate']), l20('Jothi Sai', 'heavy'), _goal(PL['Jothi Sai']['heavy_rate'], 0.12, -0.02, lambda v: f'{v * 100:.0f}% or less')),
                  ('Close matches won (3 or fewer)', PR['Jothi Sai']['c3_record'], l20('Jothi Sai', 'c3'), 'Half or more')],
    'John': [('Points difference per match', sg(PL['John']['dpm']), sg(PL['John']['recent_dpm']), _goal(PL['John']['dpm'], 1.5, 0.5, lambda v: f'At least {sg(v)}')),
             ('Win rate', pct(PL['John']['win_pct']), pct(PL['John']['recent_W'] / 20), _goal(PL['John']['win_pct'], 0.6, 0.05, lambda v: f'{v * 100:.0f}% or more')),
             ('Share of matches lost by 8+', pct(PL['John']['heavy_rate']), l20('John', 'heavy'), _goal(PL['John']['heavy_rate'], 0.1, -0.02, lambda v: f'{v * 100:.0f}% or less'))],
    'Pawan': [('Finals won', PL['Pawan']['fin_record'], l20('Pawan', 'final'), 'Half or more'),
              ('Points difference per match', sg(PL['Pawan']['dpm']), sg(PL['Pawan']['recent_dpm']), _goal(PL['Pawan']['dpm'], 0.5, 0.5, lambda v: f'At least {sg(v)}')),
              ('Share of matches lost by 8+', pct(PL['Pawan']['heavy_rate']), l20('Pawan', 'heavy'), _goal(PL['Pawan']['heavy_rate'], 0.12, -0.02, lambda v: f'{v * 100:.0f}% or less'))],
    'Dinesh': [('Qualifier win rate', pct(PL['Dinesh']['q_pct']), l20('Dinesh', 'q_pct'), _goal(PL['Dinesh']['q_pct'], 0.45, 0.05, lambda v: f'{v * 100:.0f}% or more')),
               ('Adjusted gap, rounds 1–3 vs later', sg(E['Dinesh']['early_adj'] - E['Dinesh']['late_adj']), l20('Dinesh', 'gap'), 'Halve it'),
               ('Win rate against strong pairs', pct(BAND['Dinesh|strong']['win_pct']), l20('Dinesh', 'strong'), _goal(BAND['Dinesh|strong']['win_pct'], 0.3, 0.05, lambda v: f'{v * 100:.0f}% or more'))],
    'Pratap': [('Points difference per match', sg(PL['Pratap']['dpm']), sg(PL['Pratap']['recent_dpm']), _goal(PL['Pratap']['dpm'], -1, 0.5, lambda v: f'At least {sg(v)}')),
               ('Longest losing run', num(PL['Pratap']['worst_loss_streak']), l20('Pratap', 'lrun'), 'Three or fewer'),
               ('Win rate against strong pairs', pct(BAND['Pratap|strong']['win_pct']), l20('Pratap', 'strong'), _goal(BAND['Pratap|strong']['win_pct'], 0.25, 0.05, lambda v: f'{v * 100:.0f}% or more'))],
    'Bhanu': [('Close matches won (3 or fewer)', pct(PR['Bhanu']['c3_pct']), l20('Bhanu', 'c3_pct'), _goal(PR['Bhanu']['c3_pct'], 0.35, 0.05, lambda v: f'{v * 100:.0f}% or more')),
              ('Share of matches lost by 8+', pct(PL['Bhanu']['heavy_rate']), l20('Bhanu', 'heavy'), _goal(PL['Bhanu']['heavy_rate'], 0.25, -0.05, lambda v: f'{v * 100:.0f}% or less')),
              ('Points difference per match', sg(PL['Bhanu']['dpm']), sg(PL['Bhanu']['recent_dpm']), _goal(PL['Bhanu']['dpm'], -3, 0.5, lambda v: f'At least {sg(v)}'))],
}.items():
    for metric, season, recent, target in rows:
        tgt(p, metric, season, recent, target)

A('<div class="bx-grid">')
for p in P:
    d = SW[p]
    pri = ''.join(f'<li>{t}</li>' for t in d['pri'])
    body = (f'<dl class="bx-sw"><div><dt>Biggest strength</dt><dd>{d["s"]}</dd></div><div><dt>Biggest weakness</dt><dd>{d["w"]}</dd></div>'
            f'<div><dt>Also worth work</dt><dd>{d["imp"]}</dd></div><div><dt>Trend</dt><dd>{d["tr"]}</dd></div>'
            f'<div><dt>Training priorities</dt><dd><ul class="bx-list">{pri}</ul></dd></div></dl>'
            + table('targets', 'key', [('metric', 'Next-month target', 'text', False), ('season', 'Season', 'text', True), ('recent', 'Last 20', 'text', True), ('target', 'Target', 'text', True)],
                    where=f'player={p}', sort='key'))
    A(card(p, body, None, cid=f'sw-{SLUG[p]}'))
A('</div>')
A('</section>')

# ================================================================ OUTLOOK
A('<section class="bx-sec" id="outlook" data-panel="outlook" hidden>')
A('<h2>Recommendations and next-season outlook</h2>')
A('<div class="bx-grid">')
A(card('Projected order next season', table('estimates', 'player', [('player', 'Player', 'text', False), ('recent_adj', 'Current level', 's2', True),
                                                                     ('recent_lo', 'Low', 's2', True), ('recent_hi', 'High', 's2', True),
                                                                     ('neutral_win_recent', 'Neutral-draw win %', 'pct0', True), ('p_top3', 'Chance of top three', 'pct0', True)], sort='-recent_adj'),
       'e', 'Current level counts recent days most. Neutral-draw win % assumes random partners and opponents; under the workbook’s balanced draw everyone’s raw win rate will sit closer to even.'))
# seventh place: the season order can differ from current level (Bhanu ahead of Dinesh on recent form after W13 D4)
_g7r = min(E[q]['recent_adj'] for q in P if q != 'Bhanu') - E['Bhanu']['recent_adj']
_g7s = min(E[q]['adj'] for q in P if q != 'Bhanu') - E['Bhanu']['adj']
_b7 = [q for q in P if q != 'Bhanu' and E[q]['recent_adj'] < E['Bhanu']['recent_adj']]
_B7_LI = (f'<li><b>Bhanu remains seventh</b> ({x["Bhanu"]["radj"]}); the gap to sixth is {_g7r:.1f} points a match on current level against {_g7s:.1f} on the season.</li>' if _g7r > 0 else
     f'<li><b>Bhanu is seventh on the season but not on current level</b> ({x["Bhanu"]["radj"]}): {_and(_b7)} {"is" if len(_b7) == 1 else "are"} below on current level, by up to {-_g7r:.1f} points a match, while the season gap to sixth is still {_g7s:.1f}.</li>')

A(card('Predictions', (
    f'<ul class="bx-list">'
    f'<li><b>Anto stays first.</b> Every model has Anto ahead, and Anto’s current level ({x["Anto"]["radj"]}) is the highest. Expect Anto to keep topping qualifier tables and to win most finals ({x["Anto"]["fin"]} so far).</li>'
    f'<li><b>Jothi Sai second, {_cur3} third.</b> Jothi Sai ({x["Jothi Sai"]["radj"]}) is ahead of {_cur3} ({x[_cur3]["radj"]}) on current level, {"and Jothi Sai’s recent dip has not closed the gap" if _SLUMP == "Jothi Sai" else f"a gap of {E['Jothi Sai']['recent_adj'] - E[_cur3]['recent_adj']:.2f} points a match against {E['Jothi Sai']['adj'] - E[_cur3]['adj']:.2f} on the season"}; the intervals still overlap, so the order is likely but not certain.</li>'
    f'<li><b>Pawan is {"third, ahead of John" if _cur3 == "Pawan" else "fourth"}.</b> Week 10 was slow ({week_fact("Pawan", 10, "rec")}){f", then came the {_and(_PW_T)} title{'s' if len(_PW_T) > 1 else ''}{_flop('Pawan')}," if _PW_T else _flop('Pawan') + ","} and strong Weeks 8 and 9 and finals on {_fin_since8("Pawan")} of the last {_pdays("Pawan", W8ON)} days Pawan played keep Pawan ({x["Pawan"]["radj"]}) clear of Dinesh ({x["Dinesh"]["radj"]}) and Pratap ({x["Pratap"]["radj"]}) on current form and on the season estimate{", where John is still ahead of Pawan" if _cur3 == "Pawan" and E["John"]["adj"] > E["Pawan"]["adj"] else ""}.</li>'
    f'{_fifth_li(x)}'
    f'{_B7_LI}'
    f'<li><b>Uncertainty.</b> These are projections from {g["n"]} matches. A month of new results will move them, and any player whose likely range overlaps a neighbour’s could swap places.</li></ul>'), 'e'))
A('</div>')
A(card('Recommendations for the group and the workbook', (
    f'<ul class="bx-list">'
    f'<li><b>Record every game of a final.</b> The Day 1 decider is missing, so that title is credited on game 1 alone.</li>'
    f'<li><b>Check the {g["oddn"]} impossible scores</b>: {ODDT}. Past deuce a game ends the moment one side leads by two, so it cannot finish three points apart above {K("game")}.</li>'
    f'<li><b>Use a finer rating scale.</b> {_rate_groups()[0].upper() + _rate_groups()[1:]}; whole-number steps also cap movement at one a day.</li>'
    f'<li><b>Keep balancing, but rotate the top two.</b> Jothi Sai faced Anto {opp_fact("Jothi Sai", "Anto", "n")} times and partnered Anto only {partner_fact("Jothi Sai", "Anto", "n")}. More Anto + Jothi Sai pairings would give information on that partnership and spread the hardest draws.</li>'
    f'<li><b>Record point-by-point scores for knockout matches</b> if anyone is willing: it is the only way to measure comebacks and late-game finishing directly.</li>'
    f'<li><b>Decide whether to keep the Bhanu–Dinesh exclusion.</b> It kept that pairing off court from W6 D2 until W7 D3, when the five-player rotation needed it; the pair lost both matches, lost again in a W9 D4 eliminator (21–23) and in round 1 of W10 D2 (12–21){_db_since()}, and is now {fm("pr.db.rec", dbp["record"], "Wins–losses as partners.")}. Either keep it on six- and seven-player days or drop it so the pairing can be measured.</li></ul>'), 'm', wide=True))
A('</section>')

# ================================================================ DATA CHECKS
A('<section class="bx-sec" id="data" data-panel="data" hidden>')
A('<h2>Data checks and issues</h2>')
A(f'<p class="bx-prose">All {g["n"]} matches were read from the {g["days"]} day tabs and compared row by row with the All matches tab. That tab lists {fm("g.nam", num(N_AM), "Matches listed in the All matches tab.")} of them'
  + (f' — it stops at {AM_LAST}, so {", ".join(SH(d) for d in NOT_IN_AM)} {"is" if len(NOT_IN_AM) == 1 else "are"} not yet in the workbook’s season totals — and for those' if NOT_IN_AM else ', every day through ' + AM_LAST + ', and') + ' every team, score and stage agrees. '
  f'Every Season-tab total was then recomputed from the same matches; all agree exactly. ' + (f'This report adds {", ".join(SH(d) for d in NOT_IN_AM)} on top. ' if NOT_IN_AM else '') + f'Note claims checked against the data (for example Anto’s unbeaten qualifier days and title count) also agree. '
  f'The issues below do not change any total but affect how some figures should be read.</p>')
A(card('Season tab against recomputed totals', table('checks', 'player', [('player', 'Player', 'text', False), ('matches', 'Matches', 'text', True), ('wins', 'Wins', 'text', True),
                                                                         ('points_for', 'For', 'text', True), ('points_against', 'Against', 'text', True), ('qual_wins', 'Qualifier wins', 'text', True),
                                                                         ('ko', 'Knockout W of P', 'text', True), ('finals', 'Finals', 'text', True), ('titles', 'Titles', 'text', True), ('result', 'Result', 'text', False)]),
       'm', f'Each cell reads workbook = recomputed, over the days the Season tab covers (W1 D1–{AM_LAST}).', wide=True))
A(card('Issues found', (
    f'<ol class="bx-list bx-ol">'
    f'<li><b>Day 1 final incomplete.</b> Only the first game (Pratap + Jothi Sai {g["d1"]}) was recorded; the decider was not. The Season tab counts that game as the title and as a final. '
    f'Jothi Sai’s titles are {PF_["Jothi Sai"]["titles"]} counted, {PF_["Jothi Sai"]["tconf"]} confirmed; Pratap’s {PF_["Pratap"]["titles"]} counted, {PF_["Pratap"]["tconf"]} confirmed.</li>'
    f'<li><b>Impossible scores.</b> {g["oddn"]} games past 21 were recorded without a two-point finish: {ODDT}. The W3 D2 note calls its 23–20 “a two-point lead”, which it is not, and the scoring app itself flags the W10 D2 one as “counted as entered”. Each is used as recorded; the effect is at most one point per match.</li>'
    + (f'<li><b>Days not in the workbook’s totals.</b> The All matches tab stops at {AM_LAST}. '
    + (f'{", ".join(SH(d) for d in IN_WB_NOT_AM)} {"has its" if len(IN_WB_NOT_AM) == 1 else "have their"} own tab with every score but {"is" if len(IN_WB_NOT_AM) == 1 else "are"} not counted by the Season tab. ' if IN_WB_NOT_AM else '')
    + (f'{", ".join(SH(d) for d in EXTRA)} {"is" if len(EXTRA) == 1 else "are"} not in the workbook at all: the scores were entered from the scoring app into extra-days.json. ' if EXTRA else '')
    + f'This report counts all of them, so its totals run {N - N_AM} matches ahead of the Season tab until the workbook catches up.</li>' if NOT_IN_AM else '')
    + f''
    f'<li><b>No starting rating for Dinesh.</b> Dinesh missed W1 D1 and W1 D2; the first rating ({PF_["Dinesh"]["wb0"]}) is from W1 D3.</li>'
    f'<li><b>Unequal attendance and weeks.</b> Matches per player range from {fm("m.minP", num(min(PL[p]["P"] for p in P)), "Fewest matches played by any player.")} to '
    f'{fm("m.maxP", num(max(PL[p]["P"] for p in P)), "Most matches played by any player.")}, and weeks run {g["wkrange"]} days. All comparisons use per-match rates.</li>'
    f'<li><b>Knockout formats changed</b> several times (one eliminator, three eliminators, recount qualification, on W7 D3 a five-player format with seed 1 going straight to the final, on W8 D2 a seven-player format with seed 1 straight to the final and three eliminators counted on a recount for the other three places, on W9 D1, W9 D2 and W11 D5 (nine rounds, six matches each) a six-player format with seeds 1 and 2 straight to the final and one eliminator deciding the recount, on W9 D3, W10 D1 (a short four-round session), W11 D2 and W11 D4 (both with Bhanu and Dinesh arriving at rounds 2 and 3) a seven-player format with seeds 1 and 2 straight to the final, seed 7 out and one eliminator for seeds 3–6, and on W9 D4 seed 1 straight to the final with the other six playing three eliminators, two games each, and the top three on the recount joining; on W10 D2, W11 D1, W12 D1, W12 D5 and W13 D2 the W7 D3 five-player format again: seed 1 straight to the final, one eliminator and the top three on the recount; on W11 D3, with six players, and W12 D2, with only four (six matches each), and W14 D1, with five, no eliminator at all: the qualifier table alone sent seeds 1 to 4 to the final, seed 1 with seed 4 against seed 2 with seed 3; and on W12 D3, for the first time with six players, seed 1 straight to the final, seed 6 out, one eliminator for seeds 2–5 and the top three on the recount joining). Eliminator wins do not always equal qualification for the final.</li>'
    f'<li><b>Non-random pairings.</b> The draw is built from ratings to balance teams. Raw partner and opponent records are therefore confounded by the draw, which is why the adjusted model is used.</li>'
    f'<li><b>Unsigned projections.</b> The workbook’s “Projected margin” column (from W2 D3, qualifier rounds only) gives size but not direction, so it cannot be checked against results.</li>'
    f'<li><b>Leftover template text.</b> Several played tabs still say “Fill in the YELLOW score cells only”, and W1 D5 carries a planning note about projected rounds. Cosmetic only.</li></ol>'
    f'<p class="bx-note">Day labels: W1 D1–W1 D5 are the workbook tabs “Day 1”–“Day 5”; later tabs keep their own names.</p>'), 'm', wide=True))
A(card('Match log', table('matches', 'n', [('n', '#', 'int', True), ('day', 'Day', 'text', False), ('stage', 'Stage', 'text', False), ('label', 'Match', 'text', False),
                                          ('team_a', 'Team A', 'text', False), ('score', 'Score', 'text', True), ('team_b', 'Team B', 'text', False),
                                          ('margin', 'Margin', 'int', True), ('pred_margin', 'Predicted', 's1', True)], sort='n', maxh=True),
       'm', 'Every match as recorded. Predicted is how much the model expected team A to win by (minus: to lose by), worked out without that day’s own results.', wide=True))
A('</section>')

A('</div>')
A('<script src="app.js"></script>')
page = '\n'.join(html)

# ---------------------------------------------------------------- rankings dataset
def rk(cat, order, metric_fn, basis_fn):
    rows = []
    for i, p in enumerate(order):
        rows.append(dict(key=f'{cat}|{i + 1}', category=cat, rank=i + 1, player=p, metric=metric_fn(p), basis=basis_fn(p, i)))
    return rows

rankings = []
import ranking as RK
_OVM = [(k, lbl) for k, lbl, _, _ in RK.WEIGHTS]


def _ov_basis(p, i, order):
    """why p sits where it does: the measures that make up the gap to the player above"""
    e = E[p]
    if i == 0:
        best = [lbl for k, lbl in _OVM if e['ov_' + k] >= 100]
        return ('Highest overall score; first on ' + (', '.join(best) if len(best) < len(_OVM) else 'all five measures') + '.')
    up = order[i - 1]; u = E[up]
    d = {k: round(u['oc_' + k] - e['oc_' + k], 1) for k, _ in _OVM}
    behind = sorted([k for k in d if d[k] > 0], key=lambda k: -d[k])[:2]
    ahead = sorted([k for k in d if d[k] < 0], key=lambda k: d[k])[:2]
    lab = dict(_OVM)
    txt = f'{u["overall"] - e["overall"]:.1f} behind {up}'
    if behind:
        txt += ': ' + up + ' gains most on ' + ' and '.join(f'{lab[k]} (+{d[k]:.1f})' for k in behind)
    if ahead:
        txt += '; ' + p + ' is ahead on ' + ' and '.join(f'{lab[k]} (+{-d[k]:.1f})' for k in ahead)
    return txt + '.'


o_overall = sorted(P, key=lambda p: E[p]['overall_rank'])
rankings += rk('overall', o_overall, lambda p: f'{E[p]["overall"]:.1f}/100 · {PL[p]["record"]} · {pct(PL[p]["win_pct"])} · {PL[p]["titles"]} title{"" if PL[p]["titles"] == 1 else "s"}',
               lambda p, i: _ov_basis(p, i, o_overall))
o_form = sorted(P, key=lambda p: (-E[p]['form10'], E[p]['overall_rank']))
rankings += rk('form', o_form, lambda p: f'last 10 {E[p]["form10_record"]} · {sg(E[p]["form10"])} per match vs expected',
               lambda p, i: f'Matches {E[p]["form10_from"]} to {E[p]["form10_to"]}; raw margin {sg(E[p]["form10_dpm"])} per match. Partner and opponent strength taken out.')
o_con = sorted(P, key=lambda p: -E[p]['adj'])
rankings += rk('contribution', o_con, lambda p: f'{sg(E[p]["adj"])} ({sg(E[p]["adj_lo"])} to {sg(E[p]["adj_hi"])})',
               lambda p, i: {
                   'Anto': f'First in {pct(E[p]["p_first"], 0)} of simulated seasons.',
                   'Jothi Sai': f'Second in {pct(md["rankprob"]["Jothi Sai"][1], 0)} of simulated seasons.',
                   'John': 'Third; likely range overlaps Pawan’s.',
                   'Pawan': 'Fourth; could still be average (range includes zero).',
                   'Dinesh': 'Statistically tied with Pratap.',
                   'Pratap': 'Statistically tied with Dinesh.',
                   'Bhanu': f'Clearly last; {min(E[q]["adj"] for q in P if q != "Bhanu") - E["Bhanu"]["adj"]:.1f} points below the next player.'}[p])
dr = {p: r_ for r_, p in enumerate(sorted(P, key=lambda p: E[p]['daily_sd']))}
wr = {p: r_ for r_, p in enumerate(sorted(P, key=lambda p: E[p]['weekly_x']))}
WST = sorted(P, key=lambda p: E[p]['weekly_x'])   # steadiest week to week first
o_cons = sorted(P, key=lambda p: (dr[p] + wr[p], -PL[p]['pos_days'] / PL[p]['days'], E[p]['excess_sd']))
rankings += rk('consistency', o_cons, lambda p: f'daily spread {E[p]["daily_sd"]:.2f} · weekly {E[p]["weekly_sd"]:.2f}',
               lambda p, i: {
                   'Jothi Sai': 'Daily swings within chance; the widest week-to-week spread comes from one short week (Week 10, three matches).' if min(WK['Jothi Sai'], key=lambda w: w['adj'])['week'] == 10 and E['Jothi Sai']['weekly_x'] == max(E[q]['weekly_x'] for q in P) else 'Daily swings within chance.',
                   'John': f'{["Steadiest", "Second steadiest", "Third steadiest"][min(WST.index("John"), 2)]} from week to week; daily swings within chance.',
                   'Pawan': 'Daily swings within chance, but the Week 6–7 slide and Week 8–9 rebound widen the weekly spread.',
                   'Anto': 'Within chance on both; also the most consistent results (positive on most days).',
                   'Dinesh': f'{"Slightly more" if E["Dinesh"]["excess_sd"] < 1.5 else "More"} variable day to day than chance alone explains.',
                   'Pratap': 'Daily swings within chance, but a wide week-to-week spread after Week 6.',
                   'Bhanu': 'Clearly more variable day to day than chance explains.'}[p])
o_ko = sorted(P, key=lambda p: -PL[p]['ko_pct'])
rankings += rk('knockout', o_ko, lambda p: f'{PL[p]["ko_record"]} · finals {PL[p]["fin_record"]} · {sg(PR[p]["ko_vs"], 1)} vs expected',
               lambda p, i: {
                   'Dinesh': 'Furthest above expectation; win rate just behind Anto and Jothi Sai.',
                   'Jothi Sai': f'Eliminators {PL["Jothi Sai"]["el_record"]}; finals {PL["Jothi Sai"]["fin_record"]}.',
                   'Anto': f'Best knockout win rate and most knockout wins; finals {_vs3(PR["Anto"]["fin_vs"])}.',
                   'John': f'About as expected; {(lambda w, l: "winning" if w > l else "level" if w == l else "losing")(*map(int, PL["John"]["fin_record"].split("–")))} finals record.',
                   'Pawan': 'Losing knockout record, finals the weakest part.',
                   'Pratap': f'{_vs3(PR["Pratap"]["ko_vs"])[0].upper() + _vs3(PR["Pratap"]["ko_vs"])[1:]}, with a losing record in eliminators and finals.',
                   'Bhanu': 'Lowest win rate, roughly what team strength predicts.'}[p])
o_part = sorted(P, key=lambda p: -E[p]['uplift'])
rankings += rk('partnership', o_part, lambda p: f'{sg(E[p]["uplift"])} partner uplift · {sum(1 for r_ in PART[p] if r_["P"] >= 10 and r_["dpm"] > 0)} of {sum(1 for r_ in PART[p] if r_["P"] >= 10)} regular pairs positive',
               lambda p, i: {
                   'Anto': 'Every partner does better with Anto than without.',
                   'Jothi Sai': f'Lifts {_upl("Jothi Sai")}.',
                   'John': f'Lifts {_upl("John")}.',
                   'Pawan': f'Lifts {_upl("Pawan")}.',
                   'Dinesh': 'Every partner does worse with Dinesh than without.' if _upl('Dinesh').startswith('none') else f'Lifts {_upl("Dinesh")}.',
                   'Pratap': 'Partners average worse with Pratap than without.',
                   'Bhanu': 'Partners do much worse with Bhanu; the pairing system offsets this with stronger partners.'}[p])
def imp_key(p):
    # the same measure as the Most Improved award and the verdict: the rise between halves, then the season trend
    return (-E[p]['change'], -E[p]['trend21'])
o_imp = sorted(P, key=imp_key)
rankings += rk('improved', o_imp, lambda p: f'{sg(E[p]["change"])} halves · {sg(E[p]["trend21"], 1)} trend',
               lambda p, i: {
                   'John': f'{_half_word("John", "Up", "Down", "About level")} between halves{" and up a rating step" if PL["John"]["wb_now"] == 3 else ""}; the daily trend is {_trend_word("John")} and the last 20 are {_lvl(PL["John"]["recent_record"])}.',
                   'Dinesh': f'{"The largest rise" if E["Dinesh"]["change"] == max(E[q]["change"] for q in P) else _half_word("Dinesh", "Up", "Down", "About level")} between halves; the daily trend is {_trend_word("Dinesh")}.',
                   'Jothi Sai': f'{"The largest rise" if E["Jothi Sai"]["change"] == max(E[q]["change"] for q in P) else _half_word("Jothi Sai", "Up", "Down", "About level")} between halves; the daily trend is {_trend_word("Jothi Sai")}.',
                   'Anto': 'Already at the top and edging up.',
                   'Pawan': f'{"The largest fall between halves" if E["Pawan"]["change"] == min(E[q]["change"] for q in P) else "Down between halves"}, but the trend is back to flat after Weeks 8–9.',
                   'Bhanu': f'{"The largest fall between halves: a" if E["Bhanu"]["change"] == min(E[q]["change"] for q in P) else "A"} mid-season dip, and the Week 6 recovery did not hold in Week 7.',
                   'Pratap': f'{"The largest fall between halves" if E["Pratap"]["change"] == min(E[q]["change"] for q in P) else _half_word("Pratap", "Up", "Down", "About level") + " between halves"}{"; " if _half("Pratap") >= 0 else ", though "}Weeks 7–9 were level and brought two titles.'}[p])
o_cl = sorted(P, key=lambda p: -PR[p]['clutch_x'])
rankings += rk('clutch', o_cl, lambda p: f'{sg(PR[p]["clutch"], 1)} wins (close {sg(PR[p]["c3_vs"], 1)}, KO {sg(PR[p]["ko_vs"], 1)})',
               lambda p, i: {
                   'John': f'Close matches {_vsx(PR["John"]["c3_vs"])}; knockouts {_vsx(PR["John"]["ko_vs"])}.',
                   'Dinesh': f'Knockouts {_vsx(PR["Dinesh"]["ko_vs"])}; close matches {_vsx(PR["Dinesh"]["c3_vs"])}.',
                   'Jothi Sai': f'Knockouts {_vsx(PR["Jothi Sai"]["ko_vs"])}; close matches {_vsx(PR["Jothi Sai"]["c3_vs"])}.',
                   'Pratap': f'Close matches {_vsx(PR["Pratap"]["c3_vs"])}; knockouts {_vsx(PR["Pratap"]["ko_vs"])}.',
                   'Anto': f'Close matches {_vsx(PR["Anto"]["c3_vs"])}, knockouts {_vsx(PR["Anto"]["ko_vs"])}{"; the two partly cancel" if PR["Anto"]["c3_vs"] * PR["Anto"]["ko_vs"] < 0 else ""}.',
                   'Pawan': 'Below in both, mainly finals.',
                   'Bhanu': f'Close matches {_vsx(PR["Bhanu"]["c3_vs"])}; knockouts {_vsx(PR["Bhanu"]["ko_vs"])}.'}[p])

# ---------------------------------------------------------------- comparison
def cons_tier(p):
    ex = E[p]['excess_sd']
    return 'Within chance' if ex < 0.5 else ('Slightly variable' if ex < 1.5 else 'Variable')
def trend_lbl(p):
    """Card label from the numbers: last 20 against the season, then the season trend."""
    d = PL[p]['recent_dpm'] - PL[p]['dpm']; t = E[p]['trend21']
    if E[p]['adj'] < -3:
        return 'Low, slipping' if t <= -1.5 else 'Steady, low'
    if d >= 1.5: return 'Rising'
    if d <= -1.4: return 'Dipping'
    if t >= 1.5 and E[p]['change'] > 0.5: return 'Improving'
    if d <= -0.8: return 'Cooling'
    return 'Steady'


comparison = [dict(player=p, record=PL[p]['record'], win_pct=PL[p]['win_pct'], dpm=PL[p]['dpm'], recent_record=PL[p]['recent_record'],
                   recent_dpm=PL[p]['recent_dpm'], adj=E[p]['adj'], recent_adj=E[p]['recent_adj'], elo=E[p]['elo'], wb_now=PL[p]['wb_now'],
                   ko_record=PL[p]['ko_record'], titles=PL[p]['titles'], consistency=cons_tier(p), trend=trend_lbl(p),
                   overall=E[p]['overall'], overall_rank=E[p]['overall_rank'], form10_record=E[p]['form10_record'], form10=E[p]['form10']) for p in P]

# ---------------------------------------------------------------- checks
ss = md['season_sheet']
checks = []
def _tot(p):
    t = dict(P=0, W=0, PF=0, PA=0, q_W=0, ko_W=0, ko_P=0, fin_P=0, titles=0)
    for m in M:
        if m['day'] not in AM_DAYS:
            continue
        if p in m['A']:
            pf_, pa_ = m['sa'], m['sb']
        elif p in m['B']:
            pf_, pa_ = m['sb'], m['sa']
        else:
            continue
        won = pf_ > pa_
        t['P'] += 1; t['W'] += won; t['PF'] += pf_; t['PA'] += pa_
        if m['stage'] == 'Qualifier':
            t['q_W'] += won
        else:
            t['ko_P'] += 1; t['ko_W'] += won
        if m['stage'] == 'Final':
            t['fin_P'] += 1; t['titles'] += won
    return t
for p in P:
    x = _tot(p); w = ss[p]
    def c(a, b):
        return f'{a} = {b}' if a == b else f'{a} ≠ {b}'
    row = dict(player=p, matches=c(w['P'], x['P']), wins=c(w['W'], x['W']), points_for=c(w['F'], x['PF']), points_against=c(w['A'], x['PA']),
               qual_wins=c(w['QW'], x['q_W']), ko=c(f'{w["KOW"]} of {w["KOP"]}', f'{x["ko_W"]} of {x["ko_P"]}'), finals=c(w['Fin'], x['fin_P']), titles=c(w['T'], x['titles']))
    row['result'] = 'All agree' if all('≠' not in v for k, v in row.items() if k != 'player') else 'Mismatch'
    checks.append(row)

# ---------------------------------------------------------------- write
for name, rows in dict(facts=list(facts.values()), rankings=rankings, comparison=comparison, checks=checks, targets=TARGETS).items():
    json.dump(rows, open(f'{OUT}/{name}.json', 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
open('dash/index.html', 'w', encoding='utf-8').write(page)
print('index.html bytes', len(page.encode('utf-8')), 'facts', len(facts))
print([ (r['category'], r['rank'], r['player']) for r in rankings if r['category'] in ('consistency', 'improved')])
print(checks[0])
