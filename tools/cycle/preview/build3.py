#!/usr/bin/env python3
"""Assemble data3.json for review page v3: monthly arrays, scorecard rows, Western metro table and cards."""
import csv, json, statistics as st

HB = '/home/claude/housing-board/cycle/'
old = json.load(open('/home/claude/cyclepreview/data2.json'))
E = json.load(open(HB + 'extra.json'))
NAT = E['national']

M = ['%d-%02d' % (y, m) for y in range(2000, 2027) for m in range(1, 13)]
M = M[:M.index('2026-11') + 1]
N = len(M)
IX = {m: i for i, m in enumerate(M)}

def blank(): return [None] * N
def from_old(k):
    a = blank()
    for i, v in enumerate(old[k][:len(old['months'])]):
        a[IX[old['months'][i]]] = v
    return a
def from_obs(obs, scale=1.0, shift_q=False):
    a = blank()
    for d, v in obs:
        if shift_q:  # quarterly value: plot at the quarter's middle month
            y, m = int(d[:4]), int(d[5:7]); d = '%d-%02d' % (y, m + 1)
        if d in IX: a[IX[d]] = v * scale
    return a
def ma(a, k=3):
    out = blank()
    for i in range(N):
        s = [x for x in a[max(0, i - k + 1):i + 1] if x is not None]
        out[i] = sum(s) / len(s) if s and a[i] is not None else None
    return out
def lastv(a):
    i = max(j for j in range(N) if a[j] is not None); return i, a[i]

D = {'months': M}
for k in ('HSN1F', 'MSPNHSUS', 'CPIAUCSL', 'MSACSR', 'HNFSEPUSSA', 'NHFSEPCS', 'NHFSEPUCS', 'NHFSEPNTS', 'PERMIT1', 'HOUST1F',
          'UNDCON1USA', 'NHSDPNSS', 'NHSDPUCS', 'NHSDPCS', 'income'):
    D[k] = from_old(k)
D['income_est'] = [bool(x) for x in old['income_est']] + [True] * (N - len(old['income_est']))
ser = json.load(open(HB + 'series.json'))['series']
D['MORTGAGE30US'] = from_obs(ser['MORTGAGE30US']['obs'])
D['USREC'] = from_obs(ser['USREC']['obs'])
D['CPIAUCSL'][IX['2026-11']] = dict(ser['CPIAUCSL']['obs']).get('2026-11')
for k in ('UNRATE', 'T10Y3M', 'DGS10', 'FEDFUNDS', 'UMCSENT'):
    D[k] = from_obs(NAT[k]['obs'])
D['ICSA'] = from_obs(NAT['ICSA']['obs'], 1 / 1000)
pay = from_obs(NAT['PAYEMS']['obs'])
D['JOBS3'] = ma([None if i == 0 or pay[i] is None or pay[i - 1] is None else pay[i] - pay[i - 1] for i in range(N)])
D['CLAIMS3'] = ma(D['ICSA'])
D['DELINQ'] = from_obs(NAT['DRSFRMACBS']['obs'], shift_q=True)
lst = from_obs(NAT['ACTLISCOUUS']['obs'], 1 / 1000)
prr = from_obs(NAT['PRIREDCOUUS']['obs'], 1 / 1000)
D['LISTINGS'] = lst
D['PRICECUT_SHARE'] = [None if a is None or b is None else b / a * 100 for a, b in zip(lst, prr)]
base19 = st.mean(lst[IX['2019-01']:IX['2019-12'] + 1])
D['LISTINGS_VS19'] = [None if v is None else (v / base19 - 1) * 100 for v in lst]
D['DOM'] = from_obs(NAT['MEDDAYONMARUS']['obs'])

# FHFA National Mortgage Database, outstanding mortgages (all), quarterly
rows = [r for r in csv.DictReader(open(HB + 'nmdb_outstanding_national.csv')) if r['MARKET'] == 'All Mortgages']
def nm(sid):
    out = blank()
    for r in rows:
        if r['SERIESID'] == sid and r['VALUE1'] not in ('', 'NA'):
            y, q = int(r['YEAR']), int(r['QUARTER']); d = '%d-%02d' % (y, q * 3 - 1)
            if d in IX: out[IX[d]] = float(r['VALUE1'])
    return out
D['OUT_RATE'] = nm('AVE_INTRATE')
lt3, r34 = nm('PCT_INTRATE_LT_3'), nm('PCT_INTRATE_3_4')
D['OUT_LT4'] = [None if a is None else a + b for a, b in zip(lt3, r34)]
D['OUT_GE6'] = nm('PCT_INTRATE_GE_6')
D['UNDERWATER'] = nm('PCT_MTMLTV_GT100')
D['OUT_LTV'] = nm('AVE_MTMLTV')
mq = ma(D['MORTGAGE30US'])
_ff, _last = [], None
for v in D['OUT_RATE']:
    _last = v if v is not None else _last; _ff.append(_last)
D['LOCK_GAP'] = [None if _ff[i] is None or mq[i] is None else mq[i] - _ff[i] for i in range(N)]

# NAHB HMI special questions: price-cut share and incentive use. History tables from the June 2026 report,
# July to November 2026 from NAHB's monthly releases.
cut = {'2005-09': 19, '2006-01': 18, '2006-06': 41, '2006-07': 37, '2006-09': 44, '2006-11': 48,
       '2007-01': 45, '2007-03': 39, '2007-04': 42, '2007-05': 52, '2007-06': 56, '2007-08': 52, '2007-10': 59, '2007-11': 58,
       '2008-01': 48, '2008-02': 52, '2008-03': 49, '2020-05': 22,
       '2022-06': 15, '2022-07': 13, '2022-08': 19, '2022-09': 26, '2022-11': 36, '2022-12': 35}
for mon, v in zip(['2023-%02d' % m for m in range(2, 12)], [31, 31, 30, 27, 25, 22, 25, 32, 32, 36]): cut[mon] = v
for mon, v in zip(['2023-12'] + ['2024-%02d' % m for m in range(1, 10)], [36, 31, 25, 24, 22, 25, 29, 31, 33, 32]): cut[mon] = v
for mon, v in zip(['2024-10', '2024-11', '2024-12'] + ['2025-%02d' % m for m in range(1, 8)], [32, 31, 31, 30, 26, 29, 29, 34, 37, 38]): cut[mon] = v
for mon, v in zip(['2025-%02d' % m for m in range(8, 13)], [37, 39, 38, 41, 40]): cut[mon] = v
for mon, v in zip(['2026-%02d' % m for m in range(1, 7)], [40, 36, 37, 36, 32, 35]): cut[mon] = v
cut.update({'2026-07': 37, '2026-08': 35, '2026-09': 38, '2026-10': 43, '2026-11': 46})
none1 = [38, 39, 40, 36, 35, 35, 33, 35, 35, 35, 34, 38, 38, 39, 39, 41, 41, 39]   # Jun 2026 back to Jan 2025
none2 = [40, 40, 38, 39, 36, 39, 39, 41, 43, 41, 42, 38, 40, 40, 38, 41, 45, 48]   # Dec 2024 back to Jul 2023
none3 = [44, 46, 41, 42, 43, 38, 41, 47, 57, 48, 36, 35, 36, 30, 21, 15]           # Jun 2023 ... Feb 2009
m1 = ['2026-%02d' % m for m in range(6, 0, -1)] + ['2025-%02d' % m for m in range(12, 0, -1)]
m2 = ['2024-%02d' % m for m in range(12, 0, -1)] + ['2023-%02d' % m for m in range(12, 6, -1)]
m3 = ['2023-06', '2023-05', '2023-04', '2023-03', '2023-02', '2022-12', '2022-11', '2022-09', '2022-07', '2020-05', '2019-04',
      '2014-11', '2013-10', '2012-11', '2009-06', '2009-02']
inc = {}
for ms, ns in ((m1, none1), (m2, none2), (m3, none3)):
    assert len(ms) == len(ns)
    for mon, v in zip(ms, ns): inc[mon] = 100 - v
inc.update({'2026-07': 63, '2026-08': 63, '2026-09': 66, '2026-10': 65, '2026-11': 68})
assert inc['2025-12'] == 67 and inc['2025-06'] == 62 and cut['2025-06'] == 37
D['NAHB_CUT'] = [cut.get(m) for m in M]
D['NAHB_INC'] = [inc.get(m) for m in M]

# Derived housing measures (same as v2)
p3 = ma(D['MSPNHSUS']); D['P3'] = p3
cpi_last = D['CPIAUCSL'][IX['2026-10']]
D['P3REAL'] = [None if p is None else p * cpi_last / c for p, c in zip(p3, D['CPIAUCSL'])]
D['S3'] = ma(D['HSN1F'])
D['YOY'] = [None if i < 12 or p3[i] is None or p3[i - 12] is None else (p3[i] / p3[i - 12] - 1) * 100 for i in range(N)]
D['PRE3'] = ma([None if a is None else (a + b) / (a + b + c) * 100 for a, b, c in zip(D['NHSDPNSS'], D['NHSDPUCS'], D['NHSDPCS'])])
D['PAY'] = [None if P is None or r is None else 0.8 * P * (r / 1200) / (1 - (1 + r / 1200) ** -360) for P, r in zip(p3, D['MORTGAGE30US'])]
D['BUDGET'] = [None if x is None else 0.25 * x / 12 for x in D['income']]
D['GAP'] = [None if a is None or b is None else (a / b - 1) * 100 for a, b in zip(D['PAY'], D['BUDGET'])]

# ---------------- Scorecard ----------------
G = [  # group, key, label, unit, higher_is_better, flat band, turns-better text, fmt
    ('Demand', 'JOBS3', 'Job growth, 3-month average', 'k a month', True, 25, 'Back above about 100,000 a month', '{:+,.0f}k'),
    ('Demand', 'CLAIMS3', 'Weekly jobless claims', 'k a week', False, 6, 'Holding near 200,000 or falling', '{:,.0f}k'),
    ('Demand', 'UNRATE', 'Unemployment rate', '%', False, 0.1, 'Steady or falling', '{:.1f}%'),
    ('Demand', 'MORTGAGE30US', '30-year mortgage rate', '%', False, 0.15, 'Below about 6.3%, where the payment meets the budget', '{:.2f}%'),
    ('Demand', 'GAP', 'Payment vs. median budget', '%', False, 2, 'Back to the median budget or below', '{:+.0f}%'),
    ('Demand', 'UMCSENT', 'Consumer sentiment', 'index', True, 2, 'Rising for several months', '{:.0f}'),
    ('Supply', 'MSACSR', "Months' supply of new homes", 'months', False, 0.3, 'Under 7 months', '{:.1f}'),
    ('Supply', 'NHFSEPCS', 'Finished, unsold new homes', 'k', False, 3, 'Falling steadily', '{:,.0f}k'),
    ('Supply', 'LISTINGS_VS19', 'Homes listed for sale vs. 2019', '%', False, 2, 'Steady; a jump would mean more competition for builders', '{:+.0f}%'),
    ('Supply', 'LOCK_GAP', 'Lock-in gap: market rate minus the rate owners hold', 'pts', False, 0.1, 'Narrowing, so owners can move', '{:.1f} pts'),
    ('Stress', 'NAHB_INC', 'Builders using incentives', '%', False, 2, 'Below 60%', '{:.0f}%'),
    ('Stress', 'NAHB_CUT', 'Builders cutting prices', '%', False, 2, 'Below about 30%', '{:.0f}%'),
    ('Stress', 'PRE3', 'Share of new homes sold before finished', '%', True, 2, 'Rising back toward 60%', '{:.0f}%'),
    ('Stress', 'YOY', 'New-home price change from a year ago', '%', True, 1, 'Back above zero', '{:+.1f}%'),
    ('Stress', 'DELINQ', 'Mortgage delinquency rate (banks)', '%', False, 0.05, 'Steady or falling', '{:.2f}%'),
    ('Economy', 'T10Y3M', 'Yield curve: 10-year minus 3-month', 'pts', True, 0.15, 'Staying positive', '{:+.2f} pts'),
]
def at(a, m):
    i = IX[m]
    if a[i] is not None: return a[i]
    for j in (i + 1, i - 1, i + 2):  # quarterly series sit at mid-quarter
        if 0 <= j < N and a[j] is not None: return a[j]
    return None
score = []
for grp, k, lab, unit, hib, band, turn, fmt in G:
    a = D[k]; i, v = lastv(a)
    prev = None
    for j in range(i - 3, max(-1, i - 7), -1):
        if a[j] is not None: prev = a[j]; break
    if k in ('DELINQ',):  # quarterly: compare with the previous quarter
        prev = next((a[j] for j in range(i - 1, -1, -1) if a[j] is not None), None)
    ch = None if prev is None else v - prev
    trend = 'flat' if ch is None or abs(ch) < band else ('better' if (ch > 0) == hib else 'worse')
    pand = set(range(IX['2020-03'], IX['2021-07']))
    hist = [x for j, x in enumerate(a) if x is not None and not (k in ('JOBS3', 'CLAIMS3', 'UNRATE') and j in pand)]
    first = M[next(j for j in range(N) if a[j] is not None)]
    lo, hi = min(hist), max(hist)
    pct = sum(x <= v for x in hist) / len(hist) * 100
    j07, j08 = at(a, '2007-01'), at(a, '2008-01')
    fmt_ = lambda x: fmt.format(x).replace('-0%', '0%').replace('+0%', '0%')
    asof_lab = ('Q%d %s' % ((int(M[i][5:7]) - 1) // 3 + 1, M[i][:4])) if k == 'DELINQ' else None
    score.append({'asof_lab': asof_lab, 'rng_note': 'excluding the 2020 shutdown' if k in ('JOBS3', 'CLAIMS3', 'UNRATE') else '', 'group': grp, 'key': k, 'label': lab, 'now': fmt_(v), 'nowv': v, 'asof': M[i],
                  'j07': None if j07 is None else fmt.format(j07), 'j08': None if j08 is None else fmt.format(j08),
                  'trend': trend, 'chg': None if ch is None else round(ch, 3), 'lo': lo, 'hi': hi, 'lo_s': fmt.format(lo), 'hi_s': fmt.format(hi),
                  'pos': (v - lo) / (hi - lo) * 100 if hi > lo else 50, 'pct': pct, 'since': first[:4], 'hib': hib, 'turn': turn})

# ---------------- Western metros ----------------
metros = []
for name, mm in E['metros'].items():
    S = mm['series']
    def o(k): return S[k]['obs'] if k in S else []
    hpi = o('hpi'); hd = [d for d, _ in hpi]; hv = [v for _, v in hpi]
    lastq = hv[-1]; yoy = (hv[-1] / hv[-5] - 1) * 100
    pk_i = max(range(len(hv)), key=lambda j: hv[j] if hd[j] >= '2021' else -1)
    from_pk = (hv[-1] / hv[pk_i] - 1) * 100
    b_i = max(range(len(hv)), key=lambda j: hv[j] if '2004' <= hd[j] <= '2008-12' else -1)
    t_i = min(range(len(hv)), key=lambda j: hv[j] if hd[j] > hd[b_i] and hd[j] <= '2014-12' else 1e9)
    bust = (hv[t_i] / hv[b_i] - 1) * 100
    lsd = dict(o('listings')); prd = dict(o('price_reduced')); dom = dict(o('days_on_market'))
    lm = max(lsd); l19 = st.mean(v for d, v in lsd.items() if d.startswith('2019'))
    ly = '%d-%s' % (int(lm[:4]) - 1, lm[5:])
    cutsh = prd[lm] / lsd[lm] * 100; cutsh_y = prd[ly] / lsd[ly] * 100
    d19 = st.mean(v for d, v in dom.items() if d.startswith('2019'))
    perm = o('permits_1unit')
    if perm:
        pv = [v for _, v in perm]; p12 = sum(pv[-12:]); p12p = sum(pv[-24:-12]); permch = (p12 / p12p - 1) * 100; perm_last = perm[-1][0]
    else:
        p12 = permch = perm_last = None
    un = o('unemployment'); unv = un[-1][1]; un_y = un[-13][1]
    jb = o('payrolls')
    jy = None if not jb or S['payrolls']['id'].endswith('26') else (jb[-1][1] / jb[-13][1] - 1) * 100
    metros.append({'name': name, 'hpi_q': hd[-1], 'price_yoy': yoy, 'from_peak': from_pk, 'peak_q': hd[pk_i],
                   'bust': bust, 'bust_from': hd[b_i], 'bust_to': hd[t_i],
                   'listings_vs19': (lsd[lm] / l19 - 1) * 100, 'list_month': lm, 'cut_share': cutsh, 'cut_share_y': cutsh_y,
                   'dom': dom[lm], 'dom19': d19, 'permits12': p12, 'permits_ch': permch, 'permits_month': perm_last,
                   'unemp': unv, 'unemp_ch': unv - un_y, 'unemp_month': un[-1][0], 'jobs_yoy': jy, 'jobs_month': jb[-1][0] if jb else None,
                   'hpi': [[d, round(v, 2)] for d, v in hpi if d >= '2000'],
                   'list': [[d, round(v)] for d, v in sorted(lsd.items())]})
# Rank: weakest first by an average of ranks on price change, listings vs 2019, price-cut share, unemployment change
keys = [('price_yoy', True), ('listings_vs19', False), ('cut_share', False), ('unemp_ch', False)]
for k, hib in keys:
    order = sorted(metros, key=lambda r: r[k], reverse=hib)
    for rnk, r in enumerate(order): r.setdefault('_r', []).append(rnk + 1)
for r in metros: r['score'] = st.mean(r.pop('_r'))
metros.sort(key=lambda r: r['score'])

out = {k: ([None if x is None else round(x, 3) for x in v] if isinstance(v, list) and k != 'months' and k != 'income_est' else v) for k, v in D.items()}
out['score'] = score; out['metros'] = metros
json.dump(out, open('/home/claude/cyclepreview/data3.json', 'w'), separators=(',', ':'))
for s in score:
    print('%-8s %-48s now %-10s j07 %-9s j08 %-9s %-6s chg %-8s range %s..%s since %s pct %.0f' % (s['group'], s['label'], s['now'], s['j07'], s['j08'], s['trend'], s['chg'], s['lo_s'], s['hi_s'], s['since'], s['pct']))
for r in metros:
    print('%-14s yoy %+5.1f peak %+5.1f (%s) bust %+5.1f %s-%s | list %+4.0f%% cut %4.1f%% (yr ago %4.1f) dom %3.0f (2019 %3.0f) | permits %s ch %s | unemp %.1f (%+.1f) jobs %s score %.1f' % (
        r['name'], r['price_yoy'], r['from_peak'], r['peak_q'], r['bust'], r['bust_from'], r['bust_to'], r['listings_vs19'], r['cut_share'], r['cut_share_y'], r['dom'], r['dom19'],
        r['permits12'], None if r['permits_ch'] is None else round(r['permits_ch']), r['unemp'], r['unemp_ch'], None if r['jobs_yoy'] is None else round(r['jobs_yoy'],1), r['score']))
