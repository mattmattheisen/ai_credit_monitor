"""Falsification backtest for the dashboard's automatic thresholds.

Question: when an indicator is at Watch (amber) or Stress (red), is a large
equity decline more likely over the following months than on an ordinary day,
and does it say more than free, naive signals (SPY below its 200-day average,
SPY 10% off its 1-year high)?

Only indicators with long daily histories are testable. Everything is computed
from data available on that day (trailing windows only). Forward outcomes use
the following 126/252 trading days, so the last year has no outcome.

Run:  python backtest/run_backtest.py     (needs internet: FRED + Yahoo)
Writes backtest/results.md and backtest/results.json
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import config  # noqa: E402

FRED = {"ig_oas": "BAMLC0A0CM", "hy_oas": "BAMLH0A0HYM2", "ig_yield": "BAMLC0A0CMEY"}
TICKERS = ["SPY", "QQQ", "RSP", "ORCL", "MSFT", "BIZD", "OWL"]
H6, H12 = 126, 252
N_SHIFTS = 1000
SKIP_FRED = True  # FRED blocks GitHub runners; ICE history on FRED is now 3 years
RNG = np.random.default_rng(7)


# ---------------------------------------------------------------- data
FRED_LOG: list[str] = []


def fetch_fred(sid: str) -> pd.Series:
    urls = [f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd=1996-12-31",
            f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"]
    hdrs = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
            "Accept": "text/csv,*/*"}
    last = None
    for url in urls:
        for _ in range(3):
            try:
                r = requests.get(url, timeout=90, headers=hdrs)
                FRED_LOG.append(f"{sid} {r.status_code} {len(r.text)}B {r.text[:80]!r}")
                if r.ok and r.text.lower().startswith(("observation_date", "date")):
                    break
            except Exception as e:  # noqa: BLE001
                FRED_LOG.append(f"{sid} error {e!r}"); last = e
        else:
            continue
        break
    else:
        raise RuntimeError(f"FRED {sid} failed: {last}")
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = ["date", "value"]
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.set_index("date")["value"].dropna()


def fetch_prices() -> pd.DataFrame:
    import yfinance as yf
    out = {}
    for t in TICKERS:
        for _ in range(3):
            d = yf.download(t, period="max", auto_adjust=True, progress=False, threads=False)
            if not d.empty:
                c = d["Close"]
                out[t] = (c.iloc[:, 0] if isinstance(c, pd.DataFrame) else c).rename(t)
                break
    return pd.DataFrame(out)


# ---------------------------------------------------------------- indicators (trailing only)
def widening_from_low(s):           # bp above trailing 1-yr low
    return s - s.rolling("365D").min()


def off_high(s):                    # % below trailing 1-yr high
    return (1 - s / s.rolling("365D").max()) * 100


def build_indicators(fred: dict, px: pd.DataFrame, idx: pd.DatetimeIndex) -> pd.DataFrame:
    X = pd.DataFrame(index=idx)
    def on_idx(s):
        return s.reindex(s.index.union(idx)).ffill().reindex(idx)
    # FRED spreads are in percent; the dashboard uses bp
    if "ig_oas" in fred:
        X["ig_oas_widening"] = on_idx(widening_from_low(fred["ig_oas"] * 100))
    if "hy_oas" in fred:
        X["hy_oas_widening"] = on_idx(widening_from_low(fred["hy_oas"] * 100))
    if "ig_yield" in fred:
        X["ig_effective_yield"] = on_idx(fred["ig_yield"])
    if {"ORCL", "MSFT"} <= set(px):
        X["orcl_vs_msft_dd"] = on_idx(off_high((px["ORCL"] / px["MSFT"]).dropna()))
    for k, t in [("bizd_dd", "BIZD"), ("owl_dd", "OWL")]:
        if t in px:
            X[k] = on_idx(off_high(px[t].dropna()))
    if {"SPY", "RSP"} <= set(px):
        p = px[["SPY", "RSP"]].dropna()
        X["spy_vs_rsp_gap"] = on_idx(((p["SPY"] / p["SPY"].shift(252)) - (p["RSP"] / p["RSP"].shift(252))) * 100)
    if "QQQ" in px:
        q = px["QQQ"].dropna()
        X["qqq_vs_200d"] = on_idx((q / q.rolling(200).mean() - 1) * 100)
    # Naive baselines anyone has for free
    s = px["SPY"].dropna()
    X["base_spy_below_200d"] = on_idx((s / s.rolling(200).mean() - 1) * 100)
    X["base_spy_off_high"] = on_idx(off_high(s))
    return X


# ---------------------------------------------------------------- outcomes
def forward_loss(p: pd.Series, h: int) -> pd.Series:
    """Worst close over the next h trading days vs today's close, in % (positive = loss)."""
    a = p.to_numpy()
    out = np.full(len(a), np.nan)
    for i in range(len(a) - h):
        out[i] = (1 - a[i + 1:i + 1 + h].min() / a[i]) * 100
    return pd.Series(out, index=p.index)


def forward_return(p: pd.Series, h: int) -> pd.Series:
    return (p.shift(-h) / p - 1) * 100


def bear_markets(p: pd.Series, depth=20.0):
    """Peak-to-trough declines of at least `depth` %."""
    eps, peak_v, peak_d, in_bear, trough_v, trough_d = [], p.iloc[0], p.index[0], False, None, None
    for d, v in p.items():
        if not in_bear:
            if v > peak_v:
                peak_v, peak_d = v, d
            elif (1 - v / peak_v) * 100 >= depth:
                in_bear, trough_v, trough_d = True, v, d
        else:
            if v < trough_v:
                trough_v, trough_d = v, d
            if v >= peak_v:   # recovered
                eps.append((peak_d, trough_d, (1 - trough_v / peak_v) * 100))
                in_bear, peak_v, peak_d = False, v, d
    if in_bear:
        eps.append((peak_d, trough_d, (1 - trough_v / peak_v) * 100))
    return eps


# ---------------------------------------------------------------- scoring
def state(x: pd.Series, direction: str, amber, red) -> pd.Series:
    s = pd.Series("green", index=x.index)
    if direction == "high_bad":
        s[x >= amber] = "amber"; s[x >= red] = "red"
    else:
        s[x <= amber] = "amber"; s[x <= red] = "red"
    s[x.isna()] = np.nan
    return s


def lift_red(flag: np.ndarray, event: np.ndarray) -> float:
    m = ~np.isnan(event)
    f, e = flag[m], event[m]
    if f.sum() == 0 or e.mean() == 0:
        return np.nan
    return e[f].mean() / e.mean()


def shift_pvalue(flag: np.ndarray, event: np.ndarray, observed: float) -> float:
    """Circular-shift null: same signal shape, random timing. Preserves persistence."""
    n = len(flag)
    if np.isnan(observed) or n < 3 * H12:
        return np.nan
    hits = 0
    for _ in range(N_SHIFTS):
        k = RNG.integers(H12, n - H12)
        if lift_red(np.roll(flag, k), event) >= observed:
            hits += 1
    return (hits + 1) / (N_SHIFTS + 1)


def episodes(flag: pd.Series, gap_days=60):
    """Distinct alarm episodes: red days merged when gaps are under gap_days."""
    d = flag[flag].index
    if len(d) == 0:
        return []
    eps, start, last = [], d[0], d[0]
    for x in d[1:]:
        if (x - last).days > gap_days:
            eps.append((start, last)); start = x
        last = x
    eps.append((start, last))
    return eps


def evaluate(key, x, direction, amber, red, spy, loss12, loss6, ret12, bears):
    x = x.dropna()
    if len(x) < 2 * H12:
        return None
    st = state(x, direction, amber, red)
    l12, l6, r12 = loss12.reindex(x.index), loss6.reindex(x.index), ret12.reindex(x.index)
    ev12 = (l12 >= 20).astype(float).where(l12.notna())
    ev6 = (l6 >= 10).astype(float).where(l6.notna())
    res = {"key": key, "start": str(x.index[0].date()), "years": round(len(x) / 252, 1),
           "amber": amber, "red": red, "direction": direction, "states": {}}
    for s_ in ["green", "amber", "red"]:
        m = st == s_
        res["states"][s_] = dict(
            pct_days=round(100 * m.mean(), 1),
            p_loss20_12m=None if ev12[m].dropna().empty else round(100 * ev12[m].mean(), 1),
            p_loss10_6m=None if ev6[m].dropna().empty else round(100 * ev6[m].mean(), 1),
            median_ret_12m=None if r12[m].dropna().empty else round(float(r12[m].median()), 1))
    res["base_p_loss20_12m"] = round(100 * ev12.mean(), 1)
    res["base_p_loss10_6m"] = round(100 * ev6.mean(), 1)
    red_flag = (st == "red").to_numpy()
    e12 = ev12.to_numpy()
    lift = lift_red(red_flag, e12)
    res["red_lift_12m"] = None if np.isnan(lift) else round(float(lift), 2)
    p = shift_pvalue(red_flag, e12, lift)
    res["red_lift_pvalue"] = None if np.isnan(p) else round(float(p), 3)
    # Alarm episodes and whether each was followed by a 20% loss within 12m of its first day
    eps = episodes(st == "red")
    ep_rows = []
    for a, b in eps:
        l = l12.get(a, np.nan)
        ep_rows.append(dict(start=str(a.date()), end=str(b.date()),
                            loss_next_12m=None if pd.isna(l) else round(float(l), 1)))
    res["red_episodes"] = ep_rows
    judged = [e for e in ep_rows if e["loss_next_12m"] is not None]
    res["red_episodes_followed_by_20pct"] = f"{sum(e['loss_next_12m'] >= 20 for e in judged)} of {len(judged)}"
    # Lead/lag by episode ONSET: the first Stress episode that begins between one year
    # before the peak and the trough. An episode that began earlier and was still running
    # is reported separately, with its own onset date and forward loss.
    bl = []
    for pk, tr, depth in bears:
        if pk < x.index[0]:
            continue
        lo = pk - pd.Timedelta(days=365)
        onset = next((e for e in ep_rows if lo <= pd.Timestamp(e["start"]) <= tr), None)
        carry = next((e for e in ep_rows if pd.Timestamp(e["start"]) < lo <= pd.Timestamp(e["end"])), None)
        bl.append(dict(peak=str(pk.date()), trough=str(tr.date()), depth=round(depth, 1),
                       onset=None if onset is None else onset["start"],
                       days_vs_peak=None if onset is None else int((pd.Timestamp(onset["start"]) - pk).days),
                       loss_from_onset_12m=None if onset is None else onset["loss_next_12m"],
                       carried_in=None if carry is None else carry["start"]))
    res["bear_markets"] = bl
    # Threshold sensitivity: lift of 'red' at a grid of percentile cutoffs
    grid = []
    for q in [50, 60, 70, 80, 90, 95]:
        cut = float(np.nanpercentile(x, q if direction == "high_bad" else 100 - q))
        f = ((x >= cut) if direction == "high_bad" else (x <= cut)).to_numpy()
        lv = lift_red(f, e12)
        grid.append(dict(pctile=q, op="≥" if direction == "high_bad" else "≤", cutoff=round(cut, 2),
                         lift_12m=None if np.isnan(lv) else round(float(lv), 2)))
    res["threshold_grid"] = grid
    return res


def common_sample(X, loss12):
    """QQQ rule vs the free SPY rules on identical dates, plus incremental information."""
    q = state(X["qqq_vs_200d"], "low_bad", -0, -8)
    b = state(X["base_spy_below_200d"], "low_bad", 0, -5)
    o = state(X["base_spy_off_high"], "high_bad", 5, 10)
    ev = (loss12 >= 20).astype(float).where(loss12.notna())
    df = pd.DataFrame(dict(q=q, b=b, o=o, ev=ev)).dropna()
    base = df["ev"].mean()
    def row(name, mask):
        n = int(mask.sum())
        p = df.loc[mask, "ev"].mean() if n else np.nan
        return dict(rule=name, pct_days=round(100 * mask.mean(), 1),
                    p_loss20_12m=None if np.isnan(p) else round(100 * p, 1),
                    lift=None if np.isnan(p) else round(p / base, 2))
        
    qr, br, orr = df["q"] == "red", df["b"] == "red", df["o"] == "red"
    rows = [row("Nasdaq vs 200d at Stress", qr), row("SPY below 200d at Stress", br),
            row("SPY off high at Stress", orr),
            row("Nasdaq Stress, SPY 200d NOT at Stress", qr & ~br),
            row("SPY 200d Stress, Nasdaq NOT at Stress", br & ~qr),
            row("Nasdaq Stress, neither SPY rule at Stress", qr & ~br & ~orr)]
    return dict(start=str(df.index[0].date()), end=str(df.index[-1].date()),
                base_p_loss20_12m=round(100 * base, 1), rows=rows)


def common_sample_md(meta):
    c = meta.get("common_sample")
    if not c:
        return []
    L = ["", f"## Same-date comparison: Nasdaq rule vs. free SPY rules ({c['start'][:4]} onward)", "",
         f"All rows use identical dates. Base rate of Event A on these dates: {c['base_p_loss20_12m']}%.", "",
         "| Rule | Days | P(A) | Lift |", "|---|---|---|---|"]
    L += [f"| {r['rule']} | {r['pct_days']}% | {r['p_loss20_12m']} | {r['lift']} |" for r in c["rows"]]
    return L


# ---------------------------------------------------------------- report
def to_markdown(results, meta) -> str:
    L = ["# Threshold backtest", "",
         f"Run {meta['run']}. Equity outcome: SPY (adjusted close) from {meta['spy_start']}.",
         "Event A: SPY falls 20%+ below today's close at some point in the next 12 months.",
         "Event B: SPY falls 10%+ below today's close at some point in the next 6 months.",
         "Lift = P(event | Stress) / P(event on any day). p-value from 1,000 circular shifts of the signal "
         "(same persistence, random timing). Days overlap heavily and the sample holds only a handful of "
         "bear markets, so treat every number as weak evidence.", "",
         "## Summary", "",
         "| Indicator | Since | Stress days | P(A) Calm | P(A) Watch | P(A) Stress | P(A) any day | Lift | p | Stress episodes followed by A |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        s = r["states"]
        L.append(f"| {r['key']} | {r['start'][:4]} | {s['red']['pct_days']}% | {s['green']['p_loss20_12m']} | "
                 f"{s['amber']['p_loss20_12m']} | {s['red']['p_loss20_12m']} | {r['base_p_loss20_12m']} | "
                 f"{r['red_lift_12m']} | {r['red_lift_pvalue']} | {r['red_episodes_followed_by_20pct']} |")
    L += ["", "## Event B (10% in 6 months)", "",
          "| Indicator | Calm | Watch | Stress | Any day |", "|---|---|---|---|---|"]
    for r in results:
        s = r["states"]
        L.append(f"| {r['key']} | {s['green']['p_loss10_6m']} | {s['amber']['p_loss10_6m']} | "
                 f"{s['red']['p_loss10_6m']} | {r['base_p_loss10_6m']} |")
    L += ["", "## Stress onsets vs. each bear market peak", "",
          "Onset = start of the first Stress episode beginning between 1 year before the peak and the trough. "
          "Negative days = before the peak. In brackets: SPY's worst decline over the 12 months after that onset. "
          "'none' = no new Stress episode in that window.", "",
          "| Indicator | " + " | ".join(f"{b['peak'][:7]} (-{b['depth']:.0f}%)" for b in meta["bears"]) + " |",
          "|---|" + "---|" * len(meta["bears"])]
    notes = []
    for r in results:
        m = {b["peak"]: b for b in r["bear_markets"]}
        cells = []
        for b in meta["bears"]:
            x = m.get(b["peak"])
            if x is None:
                cells.append("n/a"); continue
            cells.append("none" if x["days_vs_peak"] is None else f"{x['days_vs_peak']:+d}d [{x['loss_from_onset_12m']}%]")
            if x["carried_in"]:
                notes.append(f"{r['key']}: an episode that began {x['carried_in']} was still at Stress one year before the {b['peak'][:7]} peak")
        L.append(f"| {r['key']} | " + " | ".join(cells) + " |")
    if notes:
        L += [""] + [f"- {n}" for n in notes]
    L += common_sample_md(meta)
    L += ["", "## Threshold sensitivity (lift of Event A above each percentile cutoff)", ""]
    for r in results:
        L.append(f"- **{r['key']}** (current Stress = {r['red']}): " +
                 ", ".join(f"p{g['pctile']}{g['op']}{g['cutoff']}: {g['lift_12m']}" for g in r["threshold_grid"]))
    L += ["", "## Stress episodes", ""]
    for r in results:
        L.append(f"- **{r['key']}**: " + "; ".join(
            f"{e['start']}→{e['end']} (next-12m loss {e['loss_next_12m']}%)" for e in r["red_episodes"]))
    L += ["", "Not testable: " + ", ".join(meta["untestable"]), "", meta.get("fred_note", "")]
    return "\n".join(L) + "\n"


def main():
    fred = {}
    for k, sid in ({} if SKIP_FRED else FRED).items():
        try:
            fred[k] = fetch_fred(sid)
            print(k, fred[k].index[0].date(), "->", fred[k].index[-1].date(), len(fred[k]))
        except Exception as e:  # noqa: BLE001
            print("FRED failed", sid, e); FRED_LOG.append(f"{sid} FAILED {e!r}")
    px = fetch_prices()
    for t in px:
        print(t, px[t].dropna().index[0].date(), len(px[t].dropna()))
    spy = px["SPY"].dropna()
    idx = spy.index
    X = build_indicators(fred, px, idx)
    loss12, loss6, ret12 = forward_loss(spy, H12), forward_loss(spy, H6), forward_return(spy, H12)
    bears = bear_markets(spy)
    specs = {s["key"]: s for s in config.INDICATORS}
    baselines = {"base_spy_below_200d": ("low_bad", 0, -5), "base_spy_off_high": ("high_bad", 5, 10)}
    results = []
    for col in X.columns:
        if col in specs:
            sp = specs[col]
            if sp.get("amber") is None:
                continue
            r = evaluate(col, X[col], sp["direction"], sp["amber"], sp["red"], spy, loss12, loss6, ret12, bears)
        else:
            d, a, rd = baselines[col]
            r = evaluate(col, X[col], d, a, rd, spy, loss12, loss6, ret12, bears)
        if r:
            results.append(r)
    tested = {r["key"] for r in results}
    common = common_sample(X, loss12)
    meta = dict(run=str(pd.Timestamp.utcnow().date()), spy_start=str(spy.index[0].date()),
                bears=[dict(peak=str(p.date()), trough=str(t.date()), depth=d) for p, t, d in bears],
                untestable=[s["key"] for s in config.INDICATORS
                            if s["key"] not in tested and s.get("amber") is not None],
                common_sample=common,
                fred_note="Credit spreads not tested: FRED does not respond to GitHub Actions servers, and "
                          "since April 2026 FRED carries only 3 years of ICE BofA history.",
                fred_log=FRED_LOG,
                fred_ranges={k: [str(v.index[0].date()), str(v.index[-1].date()), len(v)] for k, v in fred.items()})
    (HERE / "results.json").write_text(json.dumps(dict(meta=meta, results=results), indent=1, default=str))
    (HERE / "results.md").write_text(to_markdown(results, meta))
    print(to_markdown(results, meta))


if __name__ == "__main__":
    main()
