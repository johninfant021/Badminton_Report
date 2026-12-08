<<<<<<< HEAD
"""Season history numbers: milestones, roll of honour, rivalries, records, week-by-week story.

One place for every calculation behind the season-history sections (season.py draws them).
Everything is worked out from tables.json, the same match list and tables every other section uses:
nothing is typed in by hand, so all of it follows the workbook on every rebuild.

    python -P build/season_data.py    prints everything and checks it against the season tables
"""
import json, os
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load():
    return json.load(open(os.path.join(HERE, 'tables.json'), encoding='utf-8'))


def team(s):
    return [x.strip() for x in s.split('+')]


def matches(T):
    """Every recorded match in play order: dict(n, day, week, stage, label, A, B, sa, sb, win (team list), lose, ws, ls)."""
    out = []
    for m in T['matches']:
        A, B = team(m['team_a']), team(m['team_b'])
        a_won = m['score_a'] > m['score_b']
        out.append(dict(n=m['n'], day=m['day'], week=m['week'], stage=m['stage'], label=m['label'], A=A, B=B,
                        sa=m['score_a'], sb=m['score_b'], win=A if a_won else B, lose=B if a_won else A,
                        ws=max(m['score_a'], m['score_b']), ls=min(m['score_a'], m['score_b'])))
    return sorted(out, key=lambda m: m['n'])


def days(T):
    """Session days in order ('W1 D1', ...)."""
    seen = []
    for m in matches(T):
        if m['day'] not in seen:
            seen.append(m['day'])
    return seen


def day_name(d):
    """'W3 D2' -> 'Week 3 · Day 2'."""
    w, x = d.split()
    return f'Week {w[1:]} · Day {x[1:]}'


# ------------------------------------------------------------------ career totals
def career(T, P):
    """{player: dict(P, W, L, PF, titles, finals)} counted straight from the match list."""
    c = {p: Counter() for p in P}
    for m in matches(T):
        for side, f, a in ((m['A'], m['sa'], m['sb']), (m['B'], m['sb'], m['sa'])):
            for p in side:
                c[p]['P'] += 1; c[p]['W'] += f > a; c[p]['L'] += f < a; c[p]['PF'] += f
                if m['stage'] == 'Final':
                    c[p]['finals'] += 1; c[p]['titles'] += f > a
    return {p: dict(c[p]) for p in P}


# ------------------------------------------------------------------ milestones
LADDERS = {
    'P': ('Career matches', 'matches', 'match', lambda v: _next(v, 50)),
    'W': ('Career wins', 'wins', 'win', lambda v: _next(v, 10 if v < 50 else 25)),
    'titles': ('Titles', 'titles', 'title', lambda v: _next(v, 5)),
    'PF': ('Career points', 'points', 'point', lambda v: _next(v, 500)),
}


def _next(v, step):
    return (v // step + 1) * step


def milestones(T, P, horizon=3.0, limit=8):
    """Milestones within reach, closest first.

    For each player and measure: the next round number (matches every 50; wins every 10 up to 50, then every 25;
    titles every 5; points every 500), how many are left, and how many match days that takes at the player's
    season pace (per day played). Kept when it is within `horizon` match days; at most `limit`, at most two per player.
    """
    C = career(T, P)
    played = Counter(r['player'] for r in T['daily'] if r['played'])
    rows = []
    for p in P:
        for k, (label, unit, unit1, nxt) in LADDERS.items():
            cur = C[p].get(k, 0)
            if cur <= 0:
                continue
            tgt = nxt(cur)
            prev = tgt - (tgt - (_prev_step(k, tgt)))
            left = tgt - cur
            pace = cur / max(1, played[p])            # per match day played
            eta = left / pace if pace else 99
            rows.append(dict(player=p, key=k, label=label, unit=unit if left != 1 else unit1, cur=cur, target=tgt, left=left,
                             prev=prev, pct=max(0.0, min(1.0, (cur - prev) / (tgt - prev))), pace=pace, eta=eta))
    rows = [r for r in rows if r['eta'] <= horizon]
    # matches, wins and titles first; points milestones fill the rest (at most two of those)
    rows.sort(key=lambda r: (r['key'] == 'PF', r['eta'], r['left']))
    out, per, pts = [], Counter(), 0
    for r in rows:
        if per[r['player']] < 2 and (r['key'] != 'PF' or pts < 2):
            out.append(r); per[r['player']] += 1; pts += r['key'] == 'PF'
        if len(out) == limit:
            break
    return out


def milestones_each(T, P):
    """One milestone for every player: the nearest round number at the player's season pace (points milestones
    only when nothing else is nearer). Soonest first, so the home page has a card for everyone."""
    C = career(T, P)
    played = Counter(r['player'] for r in T['daily'] if r['played'])
    allr = []
    for p in P:
        for k, (label, unit, unit1, nxt) in LADDERS.items():
            cur = C[p].get(k, 0)
            if cur <= 0:
                continue
            tgt = nxt(cur); prev = _prev_step(k, tgt); left = tgt - cur
            pace = cur / max(1, played[p]); eta = left / pace if pace else 99
            allr.append(dict(player=p, key=k, label=label, unit=unit if left != 1 else unit1, cur=cur, target=tgt, left=left,
                             prev=prev, pct=max(0.0, min(1.0, (cur - prev) / (tgt - prev))), pace=pace, eta=eta))
    best = {}
    for r in sorted(allr, key=lambda r: (r['key'] == 'PF', r['eta'], r['left'])):
        best.setdefault(r['player'], r)
    return sorted(best.values(), key=lambda r: (r['eta'], r['left']))


def _prev_step(k, tgt):
    step = {'P': 50, 'titles': 5, 'PF': 500}.get(k)
    if k == 'W':
        step = 10 if tgt <= 50 else 25
    return tgt - step


# ------------------------------------------------------------------ roll of honour
def honours(T, P):
    """Every final in order: dict(day, week, champs, runners, score, note) + title counts and pairs."""
    finals = [m for m in matches(T) if m['stage'] == 'Final']
    roll = []
    for m in finals:
        note = ''
        if m['day'] == 'W1 D1':
            note = 'Game 1 of the final only: the decider was not recorded.'
        roll.append(dict(day=m['day'], week=m['week'], champs=m['win'], runners=m['lose'], score=f"{m['ws']}–{m['ls']}", note=note))
    titles = Counter(p for r in roll for p in r['champs'])
    runner = Counter(p for r in roll for p in r['runners'])
    pairs = Counter(' + '.join(sorted(r['champs'], key=P.index)) for r in roll)
    first = {}
    for r in roll:
        for p in r['champs']:
            first.setdefault(p, r['day'])
    return dict(roll=roll, titles={p: titles.get(p, 0) for p in P}, runner_up={p: runner.get(p, 0) for p in P},
                pairs=pairs.most_common(), first=first)


# ------------------------------------------------------------------ rivalries
PARTNER_MIN = 8      # matches together before a partnership counts
OPP_MIN = 20         # matches against before an opponent counts


def rivalries(T, P):
    """Per player: best partner, nemesis (with head-to-head), plus the season's best pair and closest rivalry."""
    part = defaultdict(list); opp = defaultdict(list)
    for r in T['partners']:
        part[r['player']].append(r)
    for r in T['opponents']:
        opp[r['player']].append(r)
    per = {}
    for p in P:
        ps = [r for r in part[p] if r['P'] >= PARTNER_MIN]
        best = max(ps, key=lambda r: (r['win_pct'], r['dpm'], r['P'])) if ps else None
        os_ = [r for r in opp[p] if r['P'] >= OPP_MIN]
        nem = min(os_, key=lambda r: (r['win_pct'], r['dpm'], -r['P'])) if os_ else None
        fav = max(os_, key=lambda r: (r['win_pct'], r['dpm'], r['P'])) if os_ else None
        # bogey: the opponent p wins fewest against compared with what partners and ratings predict (wins below expected)
        bog = min(os_, key=lambda r: r['vs_exp']) if os_ else None
        per[p] = dict(best=best, nemesis=nem, favourite=fav, bogey=bog if bog and bog['vs_exp'] <= -2 else None)
    pairs = [r for r in T['pairs'] if r['P'] >= PARTNER_MIN]
    best_pair = max(pairs, key=lambda r: (r['win_pct'], r['dpm'], r['P'])) if pairs else None
    # closest rivalry: two players on opposite sides most often with the record nearest level, then the points
    seen, riv = set(), []
    for r in T['opponents']:
        k = tuple(sorted((r['player'], r['opponent']), key=P.index))
        if k in seen or r['P'] < OPP_MIN:
            continue
        seen.add(k)
        a = r if r['player'] == k[0] else next(x for x in T['opponents'] if x['player'] == k[0] and x['opponent'] == k[1])
        riv.append(dict(a=k[0], b=k[1], P=a['P'], W=a['W'], L=a['L'], gap=abs(a['W'] - a['L']), dpm=a['dpm']))
    riv.sort(key=lambda r: (r['gap'] / r['P'], abs(r['dpm']), -r['P']))
    return dict(per=per, best_pair=best_pair, closest=riv[:3])


# ------------------------------------------------------------------ records
def _ties(rows, key):
    best = max(key(r) for r in rows)
    return best, [r for r in rows if key(r) == best]


def records(T, P):
    """The season's records, each with every holder (ties included) and where it happened."""
    M = matches(T)
    rec = {}
    v, hs = _ties(M, lambda m: m['ws'] - m['ls'])
    rec['margin'] = dict(value=v, items=hs)
    v, hs = _ties(M, lambda m: m['ls'])
    rec['lose_high'] = dict(value=v, items=hs)
    deuce = [m for m in M if m['ls'] >= 20]
    if deuce:
        v, hs = _ties(deuce, lambda m: m['ws'] + m['ls'])
        rec['deuce'] = dict(value=v, items=hs, count=len(deuce))
    # winning streak: consecutive matches won, in play order
    best = {}
    for p in P:
        run, start, top = 0, None, (0, None, None)
        for m in M:
            if p not in m['A'] and p not in m['B']:
                continue
            if p in m['win']:
                run += 1; start = start or m['day']
                if run > top[0]:
                    top = (run, start, m['day'])
            else:
                run, start = 0, None
        best[p] = top
    v = max(b[0] for b in best.values())
    rec['streak'] = dict(value=v, items=[dict(player=p, start=best[p][1], end=best[p][2]) for p in P if best[p][0] == v], per=best)
    # one day: points for and wins
    pts, wins = Counter(), Counter()
    for m in M:
        for side, f in ((m['A'], m['sa']), (m['B'], m['sb'])):
            for p in side:
                pts[(p, m['day'])] += f
        for p in m['win']:
            wins[(p, m['day'])] += 1
    v = max(pts.values()); rec['day_points'] = dict(value=v, items=[dict(player=p, day=d) for (p, d), x in pts.items() if x == v])
    v = max(wins.values()); rec['day_wins'] = dict(value=v, items=[dict(player=p, day=d) for (p, d), x in wins.items() if x == v])
    H = honours(T, P)
    v = max(H['titles'].values()); rec['titles'] = dict(value=v, items=[p for p in P if H['titles'][p] == v])
    return rec


# ------------------------------------------------------------------ season story
def story(T, P):
    """One entry per week: days, champions per day, best player of the week, biggest upset, table changes."""
    M = matches(T)
    D = days(T)
    rating = {(r['player'], r['day']): r['wb_rating'] for r in T['daily'] if r['played']}
    rank = {e['player']: e['rank_hist'] for e in T['estimates']}
    wk = defaultdict(list)
    for r in T['weekly']:
        wk[r['week']].append(r)
    out = []
    for w in sorted({m['week'] for m in M}):
        wd = [d for d in D if any(m['day'] == d and m['week'] == w for m in M)]
        fin = [m for m in M if m['week'] == w and m['stage'] == 'Final']
        champs = [(m['day'], m['win'], f"{m['ws']}–{m['ls']}") for m in fin]
        ranked = sorted(wk[w], key=lambda r: (-r['diff'], -r['W']))
        top = ranked[0] if ranked else None
        second = ranked[1] if len(ranked) > 1 else None
        # upset: the winning side's workbook ratings add up to at least 2 less than the losers'
        ups = []
        for m in M:
            if m['week'] != w:
                continue
            try:
                rw = sum(rating[(p, m['day'])] for p in m['win']); rl = sum(rating[(p, m['day'])] for p in m['lose'])
            except (KeyError, TypeError):
                continue
            if rl - rw >= 2:
                ups.append((rl - rw, m['ws'] - m['ls'], m, rw, rl))
        up = max(ups, key=lambda x: (x[0], x[1])) if ups else None
        # overall-rank moves over the week (official ranking after each day)
        i1 = D.index(wd[-1]); i0 = D.index(wd[0]) - 1
        moves = []
        if i0 >= 0:
            for p in P:
                a, b = rank[p][i0], rank[p][i1]
                if a != b:
                    moves.append((p, a, b))
        leader = next(p for p in P if rank[p][i1] == 1)
        lead_was = next((p for p in P if rank[p][i0] == 1), None) if i0 >= 0 else None
        out.append(dict(week=w, days=wd, champs=champs, top=top, second=second, upset=up and dict(gap=up[0], m=up[2], rw=up[3], rl=up[4]),
                        moves=moves, leader=leader, lead_was=lead_was))
    return out


# ------------------------------------------------------------------ bios
BIO_FILE = os.path.join(ROOT, 'player-bios.json')
BIO_FIELDS = (('nickname', 'Nickname'), ('style', 'Playing style'), ('shot', 'Favourite shot'), ('intro', 'About'))


def bios(P):
    """Bios typed in by hand in player-bios.json (in the project folder). Empty fields are left out."""
    try:
        raw = json.load(open(BIO_FILE, encoding='utf-8')).get('players', {})
    except (OSError, ValueError):
        raw = {}
    return {p: {k: str(raw.get(p, {}).get(k, '')).strip() for k, _ in BIO_FIELDS} for p in P}


def ensure_bio_file(P):
    """Create player-bios.json with empty entries the first time, so it is ready to fill in."""
    if os.path.exists(BIO_FILE):
        return
    data = {'_about': 'Optional player bios, shown on the site exactly as typed here. Fill in any field, leave the rest empty, '
                      'then rebuild (python -P build/run.py). Only write what the player is happy to share.',
            'players': {p: {k: '' for k, _ in BIO_FIELDS} for p in P}}
    json.dump(data, open(BIO_FILE, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)


# ------------------------------------------------------------------ self-check
if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    T = load()
    P = [r['player'] for r in T['players']]
    C = career(T, P)
    PL = {r['player']: r for r in T['players']}
    bad = []
    for p in P:
        for k, t in (('P', 'P'), ('W', 'W'), ('L', 'L'), ('PF', 'PF'), ('titles', 'titles')):
            if C[p].get(k, 0) != PL[p][t]:
                bad.append(f'{p} {k}: {C[p].get(k, 0)} vs table {PL[p][t]}')
    H = honours(T, P)
    if len(H['roll']) != len(days(T)):
        bad.append(f'finals {len(H["roll"])} vs days {len(days(T))}')
    R = records(T, P)
    for p in P:
        if R['streak']['per'][p][0] != PL[p]['best_win_streak']:
            bad.append(f'{p} streak {R["streak"]["per"][p][0]} vs table {PL[p]["best_win_streak"]}')
    print('CHECK:', 'all agree with the season tables' if not bad else bad)
    print('career', C)
    print('milestones'); [print(' ', r['player'], r['label'], r['cur'], '->', r['target'], 'left', r['left'], f"eta {r['eta']:.1f} days") for r in milestones(T, P)]
    print('titles', H['titles'], 'pairs', H['pairs'][:3])
    for r in H['roll'][:3] + H['roll'][-2:]:
        print(' ', r)
    RV = rivalries(T, P)
    for p in P:
        b, n = RV['per'][p]['best'], RV['per'][p]['nemesis']
        g = RV['per'][p]['bogey']
        print(' ', p, 'best partner', b and (b['partner'], b['record']), 'nemesis', n and (n['opponent'], n['record']), 'bogey', g and (g['opponent'], g['record'], g['vs_exp']))
    print('best pair', RV['best_pair']['key'], RV['best_pair']['record'], 'closest', RV['closest'])
    for k, v in R.items():
        print('record', k, v['value'], [(i if not isinstance(i, dict) or 'A' not in i else (i['day'], i['stage'], i['win'], f"{i['ws']}-{i['ls']}")) for i in v['items']][:4])
    for s in story(T, P)[:3] + story(T, P)[-1:]:
        print('week', s['week'], s['champs'], s['top'] and (s['top']['player'], s['top']['diff']), s['upset'] and (s['upset']['m']['day'], s['upset']['m']['win'], s['upset']['rw'], s['upset']['rl']), s['moves'], s['leader'], s['lead_was'])
=======
"""Season history numbers: milestones, roll of honour, rivalries, records, week-by-week story.

One place for every calculation behind the season-history sections (season.py draws them).
Everything is worked out from tables.json, the same match list and tables every other section uses:
nothing is typed in by hand, so all of it follows the workbook on every rebuild.

    python -P build/season_data.py    prints everything and checks it against the season tables
"""
import json, os
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load():
    return json.load(open(os.path.join(HERE, 'tables.json'), encoding='utf-8'))


def team(s):
    return [x.strip() for x in s.split('+')]


def matches(T):
    """Every recorded match in play order: dict(n, day, week, stage, label, A, B, sa, sb, win (team list), lose, ws, ls)."""
    out = []
    for m in T['matches']:
        A, B = team(m['team_a']), team(m['team_b'])
        a_won = m['score_a'] > m['score_b']
        out.append(dict(n=m['n'], day=m['day'], week=m['week'], stage=m['stage'], label=m['label'], A=A, B=B,
                        sa=m['score_a'], sb=m['score_b'], win=A if a_won else B, lose=B if a_won else A,
                        ws=max(m['score_a'], m['score_b']), ls=min(m['score_a'], m['score_b'])))
    return sorted(out, key=lambda m: m['n'])


def days(T):
    """Session days in order ('W1 D1', ...)."""
    seen = []
    for m in matches(T):
        if m['day'] not in seen:
            seen.append(m['day'])
    return seen


def day_name(d):
    """'W3 D2' -> 'Week 3 · Day 2'."""
    w, x = d.split()
    return f'Week {w[1:]} · Day {x[1:]}'


# ------------------------------------------------------------------ career totals
def career(T, P):
    """{player: dict(P, W, L, PF, titles, finals)} counted straight from the match list."""
    c = {p: Counter() for p in P}
    for m in matches(T):
        for side, f, a in ((m['A'], m['sa'], m['sb']), (m['B'], m['sb'], m['sa'])):
            for p in side:
                c[p]['P'] += 1; c[p]['W'] += f > a; c[p]['L'] += f < a; c[p]['PF'] += f
                if m['stage'] == 'Final':
                    c[p]['finals'] += 1; c[p]['titles'] += f > a
    return {p: dict(c[p]) for p in P}


# ------------------------------------------------------------------ milestones
LADDERS = {
    'P': ('Career matches', 'matches', 'match', lambda v: _next(v, 50)),
    'W': ('Career wins', 'wins', 'win', lambda v: _next(v, 10 if v < 50 else 25)),
    'titles': ('Titles', 'titles', 'title', lambda v: _next(v, 5)),
    'PF': ('Career points', 'points', 'point', lambda v: _next(v, 500)),
}


def _next(v, step):
    return (v // step + 1) * step


def milestones(T, P, horizon=3.0, limit=8):
    """Milestones within reach, closest first.

    For each player and measure: the next round number (matches every 50; wins every 10 up to 50, then every 25;
    titles every 5; points every 500), how many are left, and how many match days that takes at the player's
    season pace (per day played). Kept when it is within `horizon` match days; at most `limit`, at most two per player.
    """
    C = career(T, P)
    played = Counter(r['player'] for r in T['daily'] if r['played'])
    rows = []
    for p in P:
        for k, (label, unit, unit1, nxt) in LADDERS.items():
            cur = C[p].get(k, 0)
            if cur <= 0:
                continue
            tgt = nxt(cur)
            prev = tgt - (tgt - (_prev_step(k, tgt)))
            left = tgt - cur
            pace = cur / max(1, played[p])            # per match day played
            eta = left / pace if pace else 99
            rows.append(dict(player=p, key=k, label=label, unit=unit if left != 1 else unit1, cur=cur, target=tgt, left=left,
                             prev=prev, pct=max(0.0, min(1.0, (cur - prev) / (tgt - prev))), pace=pace, eta=eta))
    rows = [r for r in rows if r['eta'] <= horizon]
    # matches, wins and titles first; points milestones fill the rest (at most two of those)
    rows.sort(key=lambda r: (r['key'] == 'PF', r['eta'], r['left']))
    out, per, pts = [], Counter(), 0
    for r in rows:
        if per[r['player']] < 2 and (r['key'] != 'PF' or pts < 2):
            out.append(r); per[r['player']] += 1; pts += r['key'] == 'PF'
        if len(out) == limit:
            break
    return out


def _prev_step(k, tgt):
    step = {'P': 50, 'titles': 5, 'PF': 500}.get(k)
    if k == 'W':
        step = 10 if tgt <= 50 else 25
    return tgt - step


# ------------------------------------------------------------------ roll of honour
def honours(T, P):
    """Every final in order: dict(day, week, champs, runners, score, note) + title counts and pairs."""
    finals = [m for m in matches(T) if m['stage'] == 'Final']
    roll = []
    for m in finals:
        note = ''
        if m['day'] == 'W1 D1':
            note = 'Game 1 of the final only: the decider was not recorded.'
        roll.append(dict(day=m['day'], week=m['week'], champs=m['win'], runners=m['lose'], score=f"{m['ws']}–{m['ls']}", note=note))
    titles = Counter(p for r in roll for p in r['champs'])
    runner = Counter(p for r in roll for p in r['runners'])
    pairs = Counter(' + '.join(sorted(r['champs'], key=P.index)) for r in roll)
    first = {}
    for r in roll:
        for p in r['champs']:
            first.setdefault(p, r['day'])
    return dict(roll=roll, titles={p: titles.get(p, 0) for p in P}, runner_up={p: runner.get(p, 0) for p in P},
                pairs=pairs.most_common(), first=first)


# ------------------------------------------------------------------ rivalries
PARTNER_MIN = 8      # matches together before a partnership counts
OPP_MIN = 20         # matches against before an opponent counts


def rivalries(T, P):
    """Per player: best partner, nemesis (with head-to-head), plus the season's best pair and closest rivalry."""
    part = defaultdict(list); opp = defaultdict(list)
    for r in T['partners']:
        part[r['player']].append(r)
    for r in T['opponents']:
        opp[r['player']].append(r)
    per = {}
    for p in P:
        ps = [r for r in part[p] if r['P'] >= PARTNER_MIN]
        best = max(ps, key=lambda r: (r['win_pct'], r['dpm'], r['P'])) if ps else None
        os_ = [r for r in opp[p] if r['P'] >= OPP_MIN]
        nem = min(os_, key=lambda r: (r['win_pct'], r['dpm'], -r['P'])) if os_ else None
        fav = max(os_, key=lambda r: (r['win_pct'], r['dpm'], r['P'])) if os_ else None
        # bogey: the opponent p wins fewest against compared with what partners and ratings predict (wins below expected)
        bog = min(os_, key=lambda r: r['vs_exp']) if os_ else None
        per[p] = dict(best=best, nemesis=nem, favourite=fav, bogey=bog if bog and bog['vs_exp'] <= -2 else None)
    pairs = [r for r in T['pairs'] if r['P'] >= PARTNER_MIN]
    best_pair = max(pairs, key=lambda r: (r['win_pct'], r['dpm'], r['P'])) if pairs else None
    # closest rivalry: two players on opposite sides most often with the record nearest level, then the points
    seen, riv = set(), []
    for r in T['opponents']:
        k = tuple(sorted((r['player'], r['opponent']), key=P.index))
        if k in seen or r['P'] < OPP_MIN:
            continue
        seen.add(k)
        a = r if r['player'] == k[0] else next(x for x in T['opponents'] if x['player'] == k[0] and x['opponent'] == k[1])
        riv.append(dict(a=k[0], b=k[1], P=a['P'], W=a['W'], L=a['L'], gap=abs(a['W'] - a['L']), dpm=a['dpm']))
    riv.sort(key=lambda r: (r['gap'] / r['P'], abs(r['dpm']), -r['P']))
    return dict(per=per, best_pair=best_pair, closest=riv[:3])


# ------------------------------------------------------------------ records
def _ties(rows, key):
    best = max(key(r) for r in rows)
    return best, [r for r in rows if key(r) == best]


def records(T, P):
    """The season's records, each with every holder (ties included) and where it happened."""
    M = matches(T)
    rec = {}
    v, hs = _ties(M, lambda m: m['ws'] - m['ls'])
    rec['margin'] = dict(value=v, items=hs)
    v, hs = _ties(M, lambda m: m['ls'])
    rec['lose_high'] = dict(value=v, items=hs)
    deuce = [m for m in M if m['ls'] >= 20]
    if deuce:
        v, hs = _ties(deuce, lambda m: m['ws'] + m['ls'])
        rec['deuce'] = dict(value=v, items=hs, count=len(deuce))
    # winning streak: consecutive matches won, in play order
    best = {}
    for p in P:
        run, start, top = 0, None, (0, None, None)
        for m in M:
            if p not in m['A'] and p not in m['B']:
                continue
            if p in m['win']:
                run += 1; start = start or m['day']
                if run > top[0]:
                    top = (run, start, m['day'])
            else:
                run, start = 0, None
        best[p] = top
    v = max(b[0] for b in best.values())
    rec['streak'] = dict(value=v, items=[dict(player=p, start=best[p][1], end=best[p][2]) for p in P if best[p][0] == v], per=best)
    # one day: points for and wins
    pts, wins = Counter(), Counter()
    for m in M:
        for side, f in ((m['A'], m['sa']), (m['B'], m['sb'])):
            for p in side:
                pts[(p, m['day'])] += f
        for p in m['win']:
            wins[(p, m['day'])] += 1
    v = max(pts.values()); rec['day_points'] = dict(value=v, items=[dict(player=p, day=d) for (p, d), x in pts.items() if x == v])
    v = max(wins.values()); rec['day_wins'] = dict(value=v, items=[dict(player=p, day=d) for (p, d), x in wins.items() if x == v])
    H = honours(T, P)
    v = max(H['titles'].values()); rec['titles'] = dict(value=v, items=[p for p in P if H['titles'][p] == v])
    return rec


# ------------------------------------------------------------------ season story
def story(T, P):
    """One entry per week: days, champions per day, best player of the week, biggest upset, table changes."""
    M = matches(T)
    D = days(T)
    rating = {(r['player'], r['day']): r['wb_rating'] for r in T['daily'] if r['played']}
    rank = {e['player']: e['rank_hist'] for e in T['estimates']}
    wk = defaultdict(list)
    for r in T['weekly']:
        wk[r['week']].append(r)
    out = []
    for w in sorted({m['week'] for m in M}):
        wd = [d for d in D if any(m['day'] == d and m['week'] == w for m in M)]
        fin = [m for m in M if m['week'] == w and m['stage'] == 'Final']
        champs = [(m['day'], m['win'], f"{m['ws']}–{m['ls']}") for m in fin]
        ranked = sorted(wk[w], key=lambda r: (-r['diff'], -r['W']))
        top = ranked[0] if ranked else None
        second = ranked[1] if len(ranked) > 1 else None
        # upset: the winning side's workbook ratings add up to at least 2 less than the losers'
        ups = []
        for m in M:
            if m['week'] != w:
                continue
            try:
                rw = sum(rating[(p, m['day'])] for p in m['win']); rl = sum(rating[(p, m['day'])] for p in m['lose'])
            except (KeyError, TypeError):
                continue
            if rl - rw >= 2:
                ups.append((rl - rw, m['ws'] - m['ls'], m, rw, rl))
        up = max(ups, key=lambda x: (x[0], x[1])) if ups else None
        # overall-rank moves over the week (official ranking after each day)
        i1 = D.index(wd[-1]); i0 = D.index(wd[0]) - 1
        moves = []
        if i0 >= 0:
            for p in P:
                a, b = rank[p][i0], rank[p][i1]
                if a != b:
                    moves.append((p, a, b))
        leader = next(p for p in P if rank[p][i1] == 1)
        lead_was = next((p for p in P if rank[p][i0] == 1), None) if i0 >= 0 else None
        out.append(dict(week=w, days=wd, champs=champs, top=top, second=second, upset=up and dict(gap=up[0], m=up[2], rw=up[3], rl=up[4]),
                        moves=moves, leader=leader, lead_was=lead_was))
    return out


# ------------------------------------------------------------------ bios
BIO_FILE = os.path.join(ROOT, 'player-bios.json')
BIO_FIELDS = (('nickname', 'Nickname'), ('style', 'Playing style'), ('shot', 'Favourite shot'), ('intro', 'About'))


def bios(P):
    """Bios typed in by hand in player-bios.json (in the project folder). Empty fields are left out."""
    try:
        raw = json.load(open(BIO_FILE, encoding='utf-8')).get('players', {})
    except (OSError, ValueError):
        raw = {}
    return {p: {k: str(raw.get(p, {}).get(k, '')).strip() for k, _ in BIO_FIELDS} for p in P}


def ensure_bio_file(P):
    """Create player-bios.json with empty entries the first time, so it is ready to fill in."""
    if os.path.exists(BIO_FILE):
        return
    data = {'_about': 'Optional player bios, shown on the site exactly as typed here. Fill in any field, leave the rest empty, '
                      'then rebuild (python -P build/run.py). Only write what the player is happy to share.',
            'players': {p: {k: '' for k, _ in BIO_FIELDS} for p in P}}
    json.dump(data, open(BIO_FILE, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)


# ------------------------------------------------------------------ self-check
if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    T = load()
    P = [r['player'] for r in T['players']]
    C = career(T, P)
    PL = {r['player']: r for r in T['players']}
    bad = []
    for p in P:
        for k, t in (('P', 'P'), ('W', 'W'), ('L', 'L'), ('PF', 'PF'), ('titles', 'titles')):
            if C[p].get(k, 0) != PL[p][t]:
                bad.append(f'{p} {k}: {C[p].get(k, 0)} vs table {PL[p][t]}')
    H = honours(T, P)
    if len(H['roll']) != len(days(T)):
        bad.append(f'finals {len(H["roll"])} vs days {len(days(T))}')
    R = records(T, P)
    for p in P:
        if R['streak']['per'][p][0] != PL[p]['best_win_streak']:
            bad.append(f'{p} streak {R["streak"]["per"][p][0]} vs table {PL[p]["best_win_streak"]}')
    print('CHECK:', 'all agree with the season tables' if not bad else bad)
    print('career', C)
    print('milestones'); [print(' ', r['player'], r['label'], r['cur'], '->', r['target'], 'left', r['left'], f"eta {r['eta']:.1f} days") for r in milestones(T, P)]
    print('titles', H['titles'], 'pairs', H['pairs'][:3])
    for r in H['roll'][:3] + H['roll'][-2:]:
        print(' ', r)
    RV = rivalries(T, P)
    for p in P:
        b, n = RV['per'][p]['best'], RV['per'][p]['nemesis']
        g = RV['per'][p]['bogey']
        print(' ', p, 'best partner', b and (b['partner'], b['record']), 'nemesis', n and (n['opponent'], n['record']), 'bogey', g and (g['opponent'], g['record'], g['vs_exp']))
    print('best pair', RV['best_pair']['key'], RV['best_pair']['record'], 'closest', RV['closest'])
    for k, v in R.items():
        print('record', k, v['value'], [(i if not isinstance(i, dict) or 'A' not in i else (i['day'], i['stage'], i['win'], f"{i['ws']}-{i['ls']}")) for i in v['items']][:4])
    for s in story(T, P)[:3] + story(T, P)[-1:]:
        print('week', s['week'], s['champs'], s['top'] and (s['top']['player'], s['top']['diff']), s['upset'] and (s['upset']['m']['day'], s['upset']['m']['win'], s['upset']['rw'], s['upset']['rl']), s['moves'], s['leader'], s['lead_was'])
>>>>>>> b8e4f2d55cd180a8699998f5c5288ec8bc085cdf
