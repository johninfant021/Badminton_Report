"""Next-day ratings (1-5), set the way the workbook's Season tab describes them ("How ratings are set").

1. Strength: every recorded match margin, qualifier and knockout alike, is split between the four players
   (team margin = sum of the two players' strengths minus the other two), fitted by weighted least squares.
   Recent days count most: a match's weight halves every HALF_LIFE session days, so the latest day decides
   most of it. Strengths are centred on the group average. This reproduces the Season tab's published
   figures (after W10 D2 Anto +4.70 and Bhanu -6.07; after W11 D1 Anto +3.13 and Bhanu -4.82; after W11 D2
   Jothi Sai +3.45 and Anto +3.27; prediction error 4.6 and 5.0 points per game).
2. Scale: strengths are mapped onto 1-5 across the group, lowest 1 and highest 5.
3. Step: a rating moves one step towards that level only when the level is more than STEP_GAP away, and
   never more than one step a day; it moves even for a player who did not play, because the field moves.
   Inferred from the Season tab's W11 D2 and W11 D3 ratings (both reproduced exactly).
"""
import json, os
import numpy as np

HALF_LIFE = 2.05
STEP_GAP = 0.55
HERE = os.path.dirname(os.path.abspath(__file__))


def strengths(upto=None):
    """({player: points per game above the group average}, weighted mean abs error, matches) after day upto."""
    pz = json.load(open(os.path.join(HERE, 'parsed.json'), encoding='utf-8'))
    days = pz['days']; di = {d: i for i, d in enumerate(days)}
    last = di[upto] if upto else len(days) - 1
    rows = [m for m in pz['matches'] if m['sa'] is not None and m['sb'] is not None and di[m['day']] <= last]
    P = sorted({p for m in rows for p in (m['a1'], m['a2'], m['b1'], m['b2'])}); ix = {p: i for i, p in enumerate(P)}
    X = np.zeros((len(rows), len(P))); y = np.zeros(len(rows)); w = np.zeros(len(rows))
    for k, m in enumerate(rows):
        for p in (m['a1'], m['a2']): X[k, ix[p]] += 1
        for p in (m['b1'], m['b2']): X[k, ix[p]] -= 1
        y[k] = m['sa'] - m['sb']
        w[k] = 0.5 ** ((last - di[m['day']]) / HALF_LIFE)
    s = np.linalg.lstsq(X.T @ (w[:, None] * X), X.T @ (w * y), rcond=None)[0]
    s -= s.mean()
    err = float(np.sum(w * np.abs(X @ s - y)) / np.sum(w))
    return {p: float(s[ix[p]]) for p in P}, err, len(rows)


def last_used(upto=None):
    """Each player's rating on the last day they played (up to day upto)."""
    pz = json.load(open(os.path.join(HERE, 'parsed.json'), encoding='utf-8'))
    out = {}
    for d in pz['days']:
        out.update(pz['ratings'].get(d) or {})
        if d == upto:
            break
    return out


def next_ratings(upto=None):
    """(ratings for the next day, last ratings used, strengths, error, matches)."""
    s, err, n = strengths(upto)
    prev = last_used(upto)
    lo, hi = min(s.values()), max(s.values())
    out = {}
    for p, v in s.items():
        level = 1 + 4 * (v - lo) / (hi - lo) if hi > lo else 3
        r = prev.get(p, round(level))
        if level > r + STEP_GAP:
            r += 1
        elif level < r - STEP_GAP:
            r -= 1
        out[p] = int(min(5, max(1, r)))
    return out, prev, s, err, n


if __name__ == '__main__':
    pz = json.load(open(os.path.join(HERE, 'parsed.json'), encoding='utf-8'))
    days = pz['days']
    # check against the ratings the workbook actually used after the method was introduced
    for d, nx in zip(days[-3:-1], days[-2:]):
        got = next_ratings(d)[0]; used = pz['ratings'][nx]
        print(nx, 'reproduced' if all(got[p] == used[p] for p in used) else f'differs: {got} vs {used}')
    r, prev, s, err, n = next_ratings()
    print('next day:', r)
    print('strength:', {p: round(v, 2) for p, v in sorted(s.items(), key=lambda x: -x[1])}, f'error {err:.2f} on {n} matches')
