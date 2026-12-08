<<<<<<< HEAD
"""The one overall-ranking calculation every section of the site uses.

Overall score (0-100) = Win % 30% + Elo 30% + Adjusted strength 20% + Titles 10% + Recent form 10%.
Win %, Elo, adjusted strength and titles are season totals over every match of every day; recent form is the
player's latest 10 matches. Each measure is scaled across the group (lowest 0, highest 100) before weighting.

build_data.py feeds the season values in; everything else reads the results from tables.json
(estimates: overall, overall_rank, ov_<m> = 0-100 score, oc_<m> = points contributed, rank_hist, rank_move).
"""

# (key, label, weight, scope)
WEIGHTS = (
    ('win_pct', 'Win %', .30, 'season'),
    ('elo', 'Elo', .30, 'season'),
    ('adj', 'Adjusted strength', .20, 'season'),
    ('titles', 'Titles', .10, 'season'),
    ('form10', 'Recent form', .10, 'last 10'),
)
FORM_N = 10

HELP = {
    'win_pct': 'Share of all matches won, every day of the season.',
    'elo': 'Elo rating: goes up with every win and down with every loss; beating a stronger pair earns more, and a big win a little extra (everyone started at 1500).',
    'adj': 'Points a game the player adds to a team compared with an average player, after allowing for partners and opponents (whole season).',
    'titles': 'Finals won over the whole season.',
    'form10': 'Last 10 matches only: points a match better (+) or worse (−) than partner and opponents suggested.',
}


def scale(vals):
    """0-100 across the group: lowest 0, highest 100 (everyone 50 if all equal)."""
    lo, hi = min(vals.values()), max(vals.values())
    return {p: (100 * (v - lo) / (hi - lo) if hi > lo else 50.0) for p, v in vals.items()}


def score(raw):
    """raw: {metric: {player: value}} -> (scaled {metric: {player: 0-100}}, total {player: 0-100})."""
    players = list(raw[WEIGHTS[0][0]])
    sc = {k: scale(raw[k]) for k, _, _, _ in WEIGHTS}
    total = {p: 0.0 for p in players}
    for k, _, w, _ in WEIGHTS:
        for p in players:
            total[p] += w * sc[k][p]
    return sc, total


def order(total, tiebreak):
    """Highest score first; exact ties fall to tiebreak(p) (smaller first)."""
    return sorted(total, key=lambda p: (-total[p], tiebreak(p)))


def contributions(sc, p, total_1dp):
    """Points each measure adds to p's score, to 0.1, rounded so they add up exactly to the shown total."""
    exact = {k: w * sc[k][p] for k, _, w, _ in WEIGHTS}
    tenths = {k: int(v * 10) for k, v in exact.items()}
    left = round(total_1dp * 10) - sum(tenths.values())
    for k in sorted(exact, key=lambda k: -(exact[k] * 10 - tenths[k]))[:max(0, left)]:
        tenths[k] += 1
    return {k: tenths[k] / 10 for k in tenths}
=======
"""The one overall-ranking calculation every section of the site uses.

Overall score (0-100) = Win % 30% + Elo 30% + Adjusted strength 20% + Titles 10% + Recent form 10%.
Win %, Elo, adjusted strength and titles are season totals over every match of every day; recent form is the
player's latest 10 matches. Each measure is scaled across the group (lowest 0, highest 100) before weighting.

build_data.py feeds the season values in; everything else reads the results from tables.json
(estimates: overall, overall_rank, ov_<m> = 0-100 score, oc_<m> = points contributed, rank_hist, rank_move).
"""

# (key, label, weight, scope)
WEIGHTS = (
    ('win_pct', 'Win %', .30, 'season'),
    ('elo', 'Elo', .30, 'season'),
    ('adj', 'Adjusted strength', .20, 'season'),
    ('titles', 'Titles', .10, 'season'),
    ('form10', 'Recent form', .10, 'last 10'),
)
FORM_N = 10

HELP = {
    'win_pct': 'Share of all matches won, every day of the season.',
    'elo': 'Elo rating: goes up with every win and down with every loss; beating a stronger pair earns more, and a big win a little extra (everyone started at 1500).',
    'adj': 'Points a game the player adds to a team compared with an average player, after allowing for partners and opponents (whole season).',
    'titles': 'Finals won over the whole season.',
    'form10': 'Last 10 matches only: points a match better (+) or worse (−) than partner and opponents suggested.',
}


def scale(vals):
    """0-100 across the group: lowest 0, highest 100 (everyone 50 if all equal)."""
    lo, hi = min(vals.values()), max(vals.values())
    return {p: (100 * (v - lo) / (hi - lo) if hi > lo else 50.0) for p, v in vals.items()}


def score(raw):
    """raw: {metric: {player: value}} -> (scaled {metric: {player: 0-100}}, total {player: 0-100})."""
    players = list(raw[WEIGHTS[0][0]])
    sc = {k: scale(raw[k]) for k, _, _, _ in WEIGHTS}
    total = {p: 0.0 for p in players}
    for k, _, w, _ in WEIGHTS:
        for p in players:
            total[p] += w * sc[k][p]
    return sc, total


def order(total, tiebreak):
    """Highest score first; exact ties fall to tiebreak(p) (smaller first)."""
    return sorted(total, key=lambda p: (-total[p], tiebreak(p)))


def contributions(sc, p, total_1dp):
    """Points each measure adds to p's score, to 0.1, rounded so they add up exactly to the shown total."""
    exact = {k: w * sc[k][p] for k, _, w, _ in WEIGHTS}
    tenths = {k: int(v * 10) for k, v in exact.items()}
    left = round(total_1dp * 10) - sum(tenths.values())
    for k in sorted(exact, key=lambda k: -(exact[k] * 10 - tenths[k]))[:max(0, left)]:
        tenths[k] += 1
    return {k: tenths[k] / 10 for k in tenths}
>>>>>>> b8e4f2d55cd180a8699998f5c5288ec8bc085cdf
