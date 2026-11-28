"""Readings and grading. Pure functions, no network, no Streamlit.

compute_readings() turns loaded data into one reading per registry key:
    {"value": float|None, "as_of": Timestamp|None, "detail": str, "stale": bool}
grade() turns a reading plus its registry spec into "green"|"amber"|"red"|"nodata"|"info".
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

import config
import data_sources as ds

ORDER = {"nodata": -2, "info": -1, "green": 0, "amber": 1, "red": 2}
SPECS = {s["key"]: s for s in config.INDICATORS}


def _r(value=None, as_of=None, detail="", stale=False):
    if value is not None and (isinstance(value, float) and np.isnan(value)):
        value = None
    return {"value": value, "as_of": as_of, "detail": detail, "stale": stale}


# --- grading ---------------------------------------------------------------

def grade_value(value: Optional[float], direction: str, amber, red) -> str:
    if value is None or pd.isna(value):
        return "nodata"
    if amber is None or red is None:
        return "info"
    if direction == "high_bad":
        return "red" if value >= red else "amber" if value >= amber else "green"
    return "red" if value <= red else "amber" if value <= amber else "green"


def grade(key: str, reading: dict) -> str:
    s = SPECS[key]
    return grade_value(reading.get("value"), s["direction"], s.get("amber"), s.get("red"))


def link_status(statuses: list[str]) -> str:
    """Worst graded status; 'nodata' if nothing is graded."""
    graded = [s for s in statuses if s in ("green", "amber", "red")]
    return max(graded, key=lambda s: ORDER[s]) if graded else "nodata"


# --- helpers ---------------------------------------------------------------

def drawdown_from_high(s: pd.Series, window_days: int):
    s = s.dropna()
    if s.empty:
        return None, None
    end = s.index[-1]
    hi = s[s.index >= end - pd.Timedelta(days=window_days)].max()
    if hi <= 0:
        return None, end
    return float((1 - s.iloc[-1] / hi) * 100), end


def widening_from_low(s: pd.Series, window_days: int = 365):
    s = s.dropna()
    if s.empty:
        return None, None
    end = s.index[-1]
    return float(s.iloc[-1] - s[s.index >= end - pd.Timedelta(days=window_days)].min()), end


def rsi(prices: pd.Series, n: int = 14) -> Optional[float]:
    p = prices.dropna()
    if len(p) < n + 1:
        return None
    d = p.diff().dropna()
    gain = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    loss = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    if loss.iloc[-1] == 0:
        return 100.0
    return float(100 - 100 / (1 + gain.iloc[-1] / loss.iloc[-1]))


def _fmt(v, unit):
    if v is None:
        return "—"
    if unit == "$B":
        return f"${v:,.0f}B"
    if unit == "$":
        return f"${v:,.0f}"
    if unit == "x":
        return f"{v:.2f}×"
    if unit in ("%", "pp"):
        return f"{v:.1f}{'%' if unit == '%' else ' pp'}"
    if unit == "bp":
        return f"{v:.0f} bp"
    if unit == "$/MWh":
        return f"${v:.1f}/MWh"
    if unit == "units":
        return f"{v:,.0f}"
    return f"{v:,.2f}" if abs(v) < 100 else f"{v:,.0f}"


# --- manual readings -------------------------------------------------------

def manual_reading(spec: dict, manual: pd.DataFrame, today: Optional[pd.Timestamp] = None) -> dict:
    today = today or pd.Timestamp.today().normalize()
    s = ds.manual_series(manual, spec["key"])
    if s.empty:
        return _r(detail="No readings yet. Add one on the Manual data tab.")
    last, d = float(s.iloc[-1]), s.index[-1]
    age = (today - d).days
    stale = age > 1.5 * spec.get("cadence", 30)
    src = manual[(manual["metric"] == spec["key"])].sort_values("date")["source"].iloc[-1]
    tail = f" · {age} days old" + (" (stale)" if stale else "") + (f" · {src}" if isinstance(src, str) else "")
    if spec.get("transform") == "off_high_6m":
        v, _ = drawdown_from_high(s, 182)
        detail = f"Latest {last:,.2f} on {d.date()}, {v:.0f}% below 6-month high"
        if len(s) < 3:
            detail += " (few readings so far)"
        return _r(v, d, detail + tail, stale)
    return _r(last, d, f"{_fmt(last, spec['unit'])} on {d.date()}" + tail, stale)


# --- automated readings ----------------------------------------------------

def compute_readings(fred: dict, prices: Optional[pd.DataFrame], funds: dict, agg: pd.DataFrame,
                     holdings: Optional[pd.DataFrame], manual: pd.DataFrame,
                     today: Optional[pd.Timestamp] = None) -> dict[str, dict]:
    R: dict[str, dict] = {}
    prices = prices if prices is not None else pd.DataFrame()

    # Funding
    if agg is not None and not agg.empty:
        ok = agg[agg["complete_ttm"].fillna(False).astype(bool)].dropna(subset=["capex_to_ocf_ttm"])
        if not ok.empty:
            v, q = float(ok["capex_to_ocf_ttm"].iloc[-1]), ok.index[-1]
            R["capex_to_ocf"] = _r(v, q.end_time.normalize(), f"{v:.0%} of operating cash flow went to capex, TTM through {q}")
        ok8 = agg[agg["complete_8q"].fillna(False).astype(bool)].dropna(subset=["rev_growth_yoy", "capex_growth_yoy"])
        if not ok8.empty:
            rg, cg, q = float(ok8["rev_growth_yoy"].iloc[-1]), float(ok8["capex_growth_yoy"].iloc[-1]), ok8.index[-1]
            R["rev_minus_capex_growth"] = _r(rg - cg, q.end_time.normalize(),
                                             f"Revenue {rg:+.0f}% vs capex {cg:+.0f}% (TTM YoY through {q})")
    R.setdefault("capex_to_ocf", _r(detail="No quarter with all five companies reported"))
    R.setdefault("rev_minus_capex_growth", _r(detail="Needs eight complete quarters of revenue and capex"))

    rois = {t: ds.roic(f) for t, f in (funds or {}).items() if f is not None}
    rois = {t: v for t, v in rois.items() if v is not None}
    if rois:
        avg = float(np.mean(list(rois.values())))
        R["roic_avg"] = _r(avg, None, f"{avg:.1f}% average · " + ", ".join(f"{t} {v:.0f}%" for t, v in rois.items()))
    else:
        R["roic_avg"] = _r(detail="No EDGAR data loaded")

    # Credit (FRED)
    for key, sid, name in [("ig_oas_widening", "BAMLC0A0CM", "IG OAS"), ("hy_oas_widening", "BAMLH0A0HYM2", "HY OAS")]:
        s = fred.get(sid)
        if s is not None and not s.dropna().empty:
            w, d = widening_from_low(s)
            R[key] = _r(w, d, f"{name} {s.dropna().iloc[-1]:.0f} bp, +{w:.0f} bp off its 1-yr low")
        else:
            R[key] = _r(detail="FRED data not loaded")
    for key, sid in [("ig_effective_yield", "BAMLC0A0CMEY"), ("sofr", "SOFR")]:
        s = fred.get(sid)
        if s is not None and not s.dropna().empty:
            v, d = float(s.dropna().iloc[-1]), s.dropna().index[-1]
            R[key] = _r(v, d, f"{v:.2f}% on {d.date()}")
        else:
            R[key] = _r(detail="FRED data not loaded")

    # Prices
    def dd(key, tkr, window=365, label=None):
        if tkr in prices.columns and not prices[tkr].dropna().empty:
            v, d = drawdown_from_high(prices[tkr], window)
            R[key] = _r(v, d, f"{label or tkr} {v:.1f}% below its 1-yr high")
        else:
            R[key] = _r(detail="Prices not loaded")

    dd("bizd_dd", "BIZD")
    dd("owl_dd", "OWL")
    if {"ORCL", "MSFT"} <= set(prices.columns):
        ratio = (prices["ORCL"] / prices["MSFT"]).dropna()
        v, d = drawdown_from_high(ratio, 365)
        R["orcl_vs_msft_dd"] = _r(v, d, f"ORCL/MSFT ratio {v:.0f}% below its 1-yr high") if v is not None else _r()
    else:
        R["orcl_vs_msft_dd"] = _r(detail="Prices not loaded")

    if "QQQ" in prices.columns and prices["QQQ"].dropna().shape[0] > 200:
        q = prices["QQQ"].dropna()
        ma = q.rolling(200).mean().iloc[-1]
        v = float((q.iloc[-1] / ma - 1) * 100)
        R["qqq_vs_200d"] = _r(v, q.index[-1], f"{v:+.1f}% vs 200-day average")
        r = rsi(q)
        R["qqq_rsi14"] = _r(r, q.index[-1], f"RSI {r:.0f}" + (" (overbought)" if r > 70 else " (oversold)" if r < 30 else ""))
    else:
        R["qqq_vs_200d"] = _r(detail="Prices not loaded")
        R["qqq_rsi14"] = _r(detail="Prices not loaded")

    if {"SPY", "RSP"} <= set(prices.columns):
        p = prices[["SPY", "RSP"]].dropna()
        end = p.index[-1]
        start = p[p.index >= end - pd.Timedelta(days=365)].iloc[0]
        rets = p.iloc[-1] / start - 1
        gap = float((rets["SPY"] - rets["RSP"]) * 100)
        R["spy_vs_rsp_gap"] = _r(gap, end, f"SPY {rets['SPY']:+.1%} vs equal-weight RSP {rets['RSP']:+.1%}")
    else:
        R["spy_vs_rsp_gap"] = _r(detail="Prices not loaded")

    if holdings is not None and not holdings.empty:
        w = ds.top_n_weight(holdings, 10)
        names = ", ".join(holdings["issuer"].head(10).str.title().str.slice(0, 18))
        R["top10_weight"] = _r(w, pd.Timestamp.today().normalize(), f"{w:.1f}% · {names}")
    else:
        R["top10_weight"] = _r(detail="SPY holdings not loaded")

    # Manual
    for spec in config.INDICATORS:
        if spec["kind"] == "manual":
            R[spec["key"]] = manual_reading(spec, manual, today)
    return R


def disagreement_note(statuses: dict[str, str]) -> Optional[str]:
    credit, supply, demand = statuses.get("credit"), statuses.get("supply"), statuses.get("demand")
    if credit in ("amber", "red") and supply == "green":
        return ("Credit is flashing caution while compute pricing and supply still look tight. That fits "
                "'leverage risk at the weakest borrowers' more than 'glut'. Watch for GPU rental prices to roll over.")
    if supply in ("amber", "red") and credit == "green":
        return ("Compute pricing or supply is softening while credit is calm. In 2001 prices fell before spreads "
                "moved, so this is the earlier warning.")
    if demand in ("amber", "red") and credit == "green":
        return "Demand is lagging investment while lenders are still relaxed. That gap usually closes through credit."
    return None
