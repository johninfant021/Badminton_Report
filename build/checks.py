"""Automatic data checks, run on every rebuild before any page is written.

The workbook is read again here on its own (not through parse.py), so a slip in either place shows up as a difference.
A check that fails stops the build: the site never goes out with numbers that do not add up. Things the workbook itself
records oddly, but that change no total, are notes. The results go to datachecks.json and the Data checks page shows them.

    python -P build/checks.py
"""
import json, os, sys
from collections import Counter, defaultdict

import openpyxl

import ranking as RK

HERE = os.path.dirname(os.path.abspath(__file__))
XLSX = os.path.join(HERE, '..', 'badminton-scores.xlsx')
P = ['Anto', 'Jothi Sai', 'John', 'Pawan', 'Dinesh', 'Pratap', 'Bhanu']
KO = ('Eliminator', 'Final', 'Semi')


def short(day):
    """'Day 1' -> 'W1 D1', 'W13 Day 1' -> 'W13 D1'."""
    w, d = (day.split(' ', 1) if day.startswith('W') else ('W1', day))
    return f'{w} {d.replace("Day ", "D")}'


def _rows(wb):
    """Every match row of the day tabs: (day, row number, label, [4 names], score, score, winner). A row counts as soon as anything is filled in."""
    out = []
    for name in wb.sheetnames:
        if 'Day' not in name:
            continue
        for i, r in enumerate(wb[name].iter_rows(values_only=True), 1):
            r = list(r) + [None] * 8
            if not isinstance(r[0], str) or not r[0].startswith(('Round ',) + KO) or len(r[0]) > 24:
                continue
            cells = r[1:7]
            if any(c not in (None, '') for c in cells):
                out.append((name, i, r[0], [cells[0], cells[1], cells[4], cells[5]], cells[2], cells[3], r[7]))
    return out


def run():
    J = lambda n: json.load(open(os.path.join(HERE, n), encoding='utf-8'))
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    T, M, parsed = J('tables.json'), J('model.json')['M'], J('parsed.json')
    extra = set(parsed.get('extra_days', []))   # days typed in from the scoring app, not in the workbook yet
    res = []

    def add(name, bad, ok, note=False):
        """bad: list of problems ([] = passed); ok: what was checked, in words; note: odd in the workbook, but no total depends on it"""
        res.append(dict(name=name, status='pass' if not bad else 'note' if note else 'fail', text=ok if not bad else f'{len(bad)} found: ' + '; '.join(bad[:6]) + (' …' if len(bad) > 6 else '')))

    raw = _rows(wb)
    at = lambda r: f'{short(r[0])} {r[2].lower()}'
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and v == int(v) and v >= 0

    # ---------------------------------------------------------------- the match rows themselves
    add('Players', [f'{at(r)}: {", ".join(str(n) for n in r[3])}' for r in raw if len(set(r[3])) < 4 or any(n not in P for n in r[3])],
        f'All {len(raw)} match rows name four different known players')
    add('Scores', [f'{at(r)}: {r[4]}–{r[5]}' for r in raw if not num(r[4]) or not num(r[5]) or r[4] == r[5] or max(r[4], r[5]) < 21],
        'Every match has two whole-number scores, a winner and at least 21 points for the winner')
    good = [r for r in raw if num(r[4]) and num(r[5])]
    add('Winner column', [f'{at(r)}: {r[6]}' for r in good if isinstance(r[6], str) and r[6] and {x.strip() for x in r[6].split('+')} != set(r[3][:2] if r[4] > r[5] else r[3][2:])],
        'The winner written in each day tab is the pair with the higher score')
    add('Two-point finish', [f'{max(r[4], r[5])}–{min(r[4], r[5])} ({at(r)})' for r in good if max(r[4], r[5]) > 21 and abs(r[4] - r[5]) != 2],
        'Every game past 21 was won by two', note=True)
    seen = Counter((r[0], r[2]) for r in raw)
    # the same winners, losers and score twice in a day can really happen (short days repeat fixtures), so it is only pointed out
    same = Counter((r[0], *(frozenset(x) for x in ((r[3][:2], r[3][2:]) if r[4] > r[5] else (r[3][2:], r[3][:2]))), max(r[4], r[5]), min(r[4], r[5])) for r in good)
    numbered = [(k, n) for k, n in seen.items() if n > 1 and not k[1].startswith('Eliminator')]
    add('Duplicates', [f'{short(d)} {l.lower()} appears {n} times' for (d, l), n in numbered], 'No round or final is entered twice')
    add('Same result twice in a day', [f'{short(k[0])}: {" + ".join(sorted(k[1]))} beat {" + ".join(sorted(k[2]))} {k[3]}–{k[4]} {n} times' for k, n in same.items() if n > 1],
        'No pair beat the same pair by the same score twice in one day', note=True)
    fin = Counter(r[0] for r in raw if r[2].startswith('Final'))
    tabs = [n for n in wb.sheetnames if 'Day' in n and any(r[0] == n for r in raw)]
    add('Finals', [f'{short(d)} has {fin[d]}' for d in tabs if fin[d] != 1], f'Each of the {len(tabs)} days has exactly one final')

    # ---------------------------------------------------------------- the workbook against itself and against the site
    day = [(r[0], *r[3], r[4], r[5]) for r in raw]
    allm = [(str(r[0]), r[3], r[4], r[7], r[8], r[5], r[6]) for r in wb['All matches'].iter_rows(min_row=5, values_only=True)
            if isinstance(r[0], str) and 'Day' in r[0] and isinstance(r[5], (int, float))]
    full = {d for d, *_ in allm}                      # days the All matches tab has reached
    lag = [short(d) for d in tabs if d not in full]
    a, b = Counter(x for x in day if x[0] in full), Counter(allm)
    add('All matches tab', [f'{short(x[0])}: {x[1]} + {x[2]} {x[5]}–{x[6]} {x[3]} + {x[4]}' for x in list((a - b) + (b - a))],
        f'All {len(allm)} rows agree with the day tabs: teams, sides and scores')
    if lag:
        add('All matches tab is behind', [f'{d} is not in it yet' for d in lag], '', note=True)
    mine = Counter((m['day'], *m['A'], *m['B'], m['sa'], m['sb']) for m in M if m['day'] not in extra)
    add('Site match list', [f'{short(x[0])}: {x[1]} + {x[2]} v {x[3]} + {x[4]}' for x in list((Counter(day) - mine) + (mine - Counter(day)))],
        f'The {len(M)} matches this site uses are the matches in the workbook' + (f', plus {", ".join(short(d) for d in sorted(extra))} from the scoring app' if extra else ''))

    def totals(ms):
        t = {p: Counter() for p in P}
        for d, a1, a2, b1, b2, sa, sb, stage in ms:
            for side, f, g in (((a1, a2), sa, sb), ((b1, b2), sb, sa)):
                for p in side:
                    c = t[p]; w = f > g
                    c['P'] += 1; c['W'] += w; c['F'] += f; c['A'] += g
                    c['QW' if stage == 'Round' else 'KOW'] += w; c['KOP'] += stage != 'Round'
                    c['Fin'] += stage == 'Final'; c['T'] += stage == 'Final' and w
        return t
    stage = lambda l: l.split()[0]
    KEYS = dict(P='matches', W='wins', F='points for', A='points against', QW='qualifier wins', KOP='knockout matches', KOW='knockout wins', Fin='finals', T='titles')
    if not any(r['status'] == 'fail' for r in res):   # the counts below need clean rows
        wbt = totals([(r[0], *r[3], r[4], r[5], stage(r[2])) for r in raw if r[0] in full])
        ws = wb['Season']; head = {ws.cell(r, 1).value: r for r in range(1, 20)}
        cols = dict(P=4, W=5, F=6, A=7, QW=10, KOP=11, KOW=12, Fin=13, T=14)
        add('Season tab', [f'{p} {KEYS[k]}: {ws.cell(head[p], c).value} in the tab, {wbt[p][k]} counted' for p in P for k, c in cols.items() if ws.cell(head[p], c).value != wbt[p][k]],
            f'All {len(P) * len(cols)} player totals agree with a fresh count of the matches')

        site = totals([(m['day'], *m['A'], *m['B'], m['sa'], m['sb'], stage(m['label'])) for m in M])
        pl = {r['player']: r for r in T['players']}
        TK = dict(P='P', W='W', F='PF', A='PA', QW='q_W', KOP='ko_P', KOW='ko_W', T='titles')
        add('Player totals', [f'{p} {KEYS[k]}' for p in P for k, f in TK.items() if pl[p][f] != site[p][k]], 'Every total on the player pages equals a fresh count')
        W, L = sum(site[p]['W'] for p in P), sum(site[p]['P'] - site[p]['W'] for p in P)
        F, A = sum(site[p]['F'] for p in P), sum(site[p]['A'] for p in P)
        add('Balance', [x for x, bad in ((f'{W} wins but {L} losses', W != L), (f'{F} points for but {A} against', F != A)) if bad], f'Wins equal losses ({W:,}) and points for equal points against ({F:,})')
        part, opp = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
        for m in M:
            for x, y, w in ((m['A'], m['B'], m['sa'] > m['sb']), (m['B'], m['A'], m['sb'] > m['sa'])):
                for p in x:
                    for q in x:
                        if q != p:
                            part[p, q][0] += 1; part[p, q][1] += w
                    for q in y:
                        opp[p, q][0] += 1; opp[p, q][1] += w
        add('Partners and opponents', [f'{r["player"]} with {r["partner"]}' for r in T['partners'] if [r['P'], r['W']] != part[r['player'], r['partner']]]
            + [f'{r["player"]} v {r["opponent"]}' for r in T['opponents'] if [r['P'], r['W']] != opp[r['player'], r['opponent']]],
            f'All {len(T["partners"])} partner and {len(T["opponents"])} opponent records equal a fresh count')

        # ------------------------------------------------------------ the ratings built on top
        E = {r['player']: r for r in T['estimates']}
        s = sum(J('model.json')['elo'].values())
        add('Elo', [] if abs(s - 1500 * len(P)) < .01 else [f'the group averages {s / len(P):.1f}'], 'What one pair gains the other loses: the group still averages 1500')
        tot = {p: sum(w * E[p]['ov_' + k] for k, _, w, _ in RK.WEIGHTS) for p in P}
        add('Overall score', [f'{p}: {E[p]["overall"]} shown, {tot[p]:.1f} worked out' for p in P if abs(tot[p] - E[p]['overall']) > .11]
            + ([] if sorted(P, key=lambda p: E[p]['overall_rank']) == sorted(P, key=lambda p: -E[p]['overall']) else ['the ranking order does not follow the score']),
            'Leaderboard scores equal ' + ' + '.join(f'{l.lower()} {w:.0%}' for _, l, w, _ in RK.WEIGHTS))
    return res


if __name__ == '__main__':
    res = run()
    json.dump(res, open(os.path.join(HERE, 'datachecks.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    bad = [r for r in res if r['status'] == 'fail']
    for r in res:
        print(f'{r["status"].upper():5s} {r["name"]}: {r["text"]}')
    if bad:
        sys.exit('The data does not add up, so nothing was rebuilt:\n' + '\n'.join(f'  {r["name"]}: {r["text"]}' for r in bad))
    print(f'{len(res)} data checks: ' + ', '.join(f'{n} {s}' for s, n in Counter(r['status'] for r in res).items()))
