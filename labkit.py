"""RSI Lab toolkit — pure standard library.

Every function reads the copied sealed rows in data/ and recomputes the number; it
never calls the studies' engines. Where a published value exists, the notebooks
compare it against the recomputation.

    from labkit import rsd_summary, rsd_table, prs_contrasts, ksr34_table, ...
"""
from __future__ import annotations

import json, math, statistics
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"


def load(name):
    p = DATA / name
    if p.suffix == ".jsonl":
        return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
    return json.loads(p.read_text())


# ---------------------------------------------------------------- statistics
def _betacf(a, b, x):
    MAXIT, EPS, FPMIN = 200, 3e-12, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < FPMIN: d = FPMIN
    d = 1.0 / d; h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN: d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN: c = FPMIN
        d = 1.0 / d; h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN: d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN: c = FPMIN
        d = 1.0 / d; delta = d * c; h *= delta
        if abs(delta - 1.0) < EPS: break
    return h


def _betai(a, b, x):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(lbeta + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2): return front * _betacf(a, b, x) / a
    return 1 - front * _betacf(b, a, 1 - x) / b


def t_cdf(t, df):
    x = df / (df + t * t)
    p = 0.5 * _betai(df / 2.0, 0.5, x)
    return 1.0 - p if t > 0 else p


def t_ppf(q, df):
    lo, hi = -1e4, 1e4
    for _ in range(120):
        mid = 0.5 * (lo + hi)
        if t_cdf(mid, df) < q: lo = mid
        else: hi = mid
    return 0.5 * (lo + hi)


ALPHA, POWER, SESOI = 0.05, 0.80, 0.05


def paired(xs, ys):
    n = len(xs)
    d = [float(a) - float(b) for a, b in zip(xs, ys)]
    mean = sum(d) / n
    sd = statistics.stdev(d) if n > 1 else 0.0
    se = sd / math.sqrt(n) if n else 0.0
    df = n - 1
    if se > 0 and df > 0:
        t = mean / se
        p = 2 * (1 - t_cdf(abs(t), df))
        half = t_ppf(0.975, df) * se
        mde = (t_ppf(0.975, df) + t_ppf(POWER, df)) * se
    else:
        t, p, half, mde = 0.0, (1.0 if mean == 0 else 0.0), 0.0, 0.0
    z = 1.959963984540054 + 0.8416212335729143
    n_req = math.ceil((z * sd / SESOI) ** 2) if sd > 0 else 1
    return {"n": n, "mean_diff": mean, "sd_diff": sd, "t": t, "p": p,
            "ci95": [mean - half, mean + half], "mde80": mde, "n_required_sesoi": n_req}


def classify(s):
    p, d, mde, sd = s["p"], s["mean_diff"], s["mde80"], s["sd_diff"]
    if sd == 0 and d == 0: return "IDENTICAL_BY_CONSTRUCTION"
    if p < ALPHA and abs(d) >= SESOI: return "CONFIRMED"
    if p < ALPHA: return "SIGNIFICANT_BELOW_SESOI"
    if mde <= SESOI: return "INFORMATIVE_NULL"
    return "UNDERPOWERED"


# ---------------------------------------------------------------- RSD
def rsd_table():
    rows = load("rsd_rows.json")["contrasts"]
    out = []
    for c in rows:
        a = [p[1] for p in c["pairs"]]; b = [p[2] for p in c["pairs"]]
        s = paired(a, b)
        out.append({"id": c["id"], "study": c["study"], "contrast": c["contrast"], "salt": c["salt"][:8], **s,
                    "class": classify(s)})
    return out


def rsd_summary():
    t = rsd_table()
    n = len(t)
    mde_over = sum(1 for r in t if r["mde80"] > SESOI)
    classes = defaultdict(int)
    for r in t: classes[r["class"]] += 1
    return {"n": n, "mde_over_sesoi": mde_over, "mde_over_pct": round(100 * mde_over / n, 1),
            "median_mde": round(statistics.median(r["mde80"] for r in t), 4),
            "classes": dict(classes)}


def prs_contrasts():
    return [r for r in rsd_table() if r["study"] == "PRS-1"]


# ---------------------------------------------------------------- KSR-34
def ksr34_table(metric="primary"):
    rows = load("ksr34_rows.json")
    agg = defaultdict(list)
    for r in rows: agg[r["arm"]].append(r[metric])
    return {a: {"n": len(v), "mean": round(statistics.mean(v), 4), "median": round(statistics.median(v), 4)}
            for a, v in sorted(agg.items())}


def ksr34_paired(a, b, metric="primary"):
    rows = load("ksr34_rows.json")
    by = defaultdict(dict)
    for r in rows: by[(r["salt"], r["world_id"])][r["arm"]] = r[metric]
    xs = [v[a] for v in by.values() if a in v and b in v]
    ys = [v[b] for v in by.values() if a in v and b in v]
    return paired(xs, ys)


# ---------------------------------------------------------------- allocation
def allocation(path, regime=None):
    rows = load(path)["rows"]
    if regime: rows = [r for r in rows if r["regime"] == regime]
    agg = defaultdict(list); false = defaultdict(list); budget = defaultdict(list)
    for r in rows:
        agg[r["policy"]].append(r["true_found"]); false[r["policy"]].append(r["false_found"]); budget[r["policy"]].append(r["budget_used"])
    return {p: {"n": len(v), "true_found": round(statistics.mean(v), 3), "false_found": round(statistics.mean(false[p]), 3),
                "budget_used": round(statistics.mean(budget[p]), 1)} for p, v in sorted(agg.items())}


# ---------------------------------------------------------------- evaluator
def evaluator_table():
    d = load("sia19v_rows.json")["generations"]
    out = {}
    for g, rows in d.items():
        m = rows["mutants"]
        killed = sum(1 for x in m if x["killed"])
        fixed = sum(1 for x in m if x["killed_fixed"])
        harmful = sum(1 for x in m if x["row_harmful"])
        harmful_fixed = sum(1 for x in m if x["row_harmful"] and x["killed_fixed"])
        out[g] = {"viable": rows["viable"], "killed": killed, "score": round(killed / rows["viable"], 4),
                  "harmful_survivors": harmful - sum(1 for x in m if x["row_harmful"] and x["killed"]),
                  "fixed_killed": fixed, "fixed_score": round(fixed / rows["viable"], 4),
                  "harmful_fixed": f"{harmful_fixed}/{harmful}"}
    return out


# ---------------------------------------------------------------- XLT
def xlt_table():
    rows = load("xlt1_rows.json")["hold_rows"]
    agg = defaultdict(list)
    for r in rows: agg[r["arm"]].append(r["true_found"])
    return {a: round(statistics.mean(v), 3) for a, v in sorted(agg.items())}


# ---------------------------------------------------------------- E155
def e155_table():
    rows = load("e155_confirmation.jsonl")
    agg = defaultdict(lambda: {"n": 0, "discovery": 0, "false": 0})
    for r in rows:
        a = agg[r["arm"]]; a["n"] += 1; a["discovery"] += bool(r["discovery"]); a["false"] += bool(r["false_promotion"])
    return {k: {"n": v["n"], "discovery_rate": round(v["discovery"] / v["n"], 3), "false_promotions": v["false"]} for k, v in sorted(agg.items())}
