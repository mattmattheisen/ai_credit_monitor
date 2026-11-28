"""Data fetchers and transforms.

Network functions return (data, error_message). Pure transform functions
(no network) are kept separate so they can be unit tested.
"""

from __future__ import annotations

import io
import re
from typing import Optional

import pandas as pd
import requests

import config


# ---------------------------------------------------------------------------
# FRED
# ---------------------------------------------------------------------------

def parse_fred_csv(text: str, series_id: str) -> pd.Series:
    """Parse FRED's fredgraph.csv output into a float Series indexed by date."""
    df = pd.read_csv(io.StringIO(text))
    date_col = df.columns[0]  # "DATE" (old) or "observation_date" (new)
    val_col = series_id if series_id in df.columns else df.columns[1]
    s = pd.to_numeric(df[val_col].replace(".", pd.NA), errors="coerce")
    s.index = pd.to_datetime(df[date_col])
    s.name = series_id
    return s.dropna()


def fetch_fred(series_id: str) -> tuple[Optional[pd.Series], Optional[str]]:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    try:
        r = requests.get(url, timeout=30)
        r.raise_for_status()
        s = parse_fred_csv(r.text, series_id)
        # FRED reports spreads in percent; convert spreads to basis points, keep yields in percent.
        unit = config.FRED_SERIES.get(series_id, ("", "pct"))[1]
        return (s * 100.0 if unit == "bp" else s), None
    except Exception as e:  # noqa: BLE001
        return None, f"FRED {series_id}: {e}"


# ---------------------------------------------------------------------------
# Prices
# ---------------------------------------------------------------------------

def fetch_prices(tickers: list[str], period: str = config.PRICE_HISTORY) -> tuple[Optional[pd.DataFrame], Optional[str]]:
    """Daily adjusted closes, one column per ticker."""
    try:
        import yfinance as yf

        raw = yf.download(tickers, period=period, interval="1d", auto_adjust=True,
                          progress=False, group_by="column", threads=True)
        if raw is None or raw.empty:
            return None, "Price download returned no data"
        if isinstance(raw.columns, pd.MultiIndex):
            closes = raw["Close"]
        else:  # single ticker
            closes = raw[["Close"]].rename(columns={"Close": tickers[0]})
        closes = closes.dropna(how="all")
        missing = [t for t in tickers if t not in closes.columns or closes[t].dropna().empty]
        # Yahoo sometimes drops tickers in a batch request from cloud hosts; retry those one at a time.
        for t in list(missing):
            try:
                one = yf.download(t, period=period, interval="1d", auto_adjust=True, progress=False)
                if one is not None and not one.empty:
                    col = one["Close"]
                    col = col.iloc[:, 0] if isinstance(col, pd.DataFrame) else col
                    if not col.dropna().empty:
                        closes[t] = col
                        missing.remove(t)
            except Exception:  # noqa: BLE001
                pass
        err = f"No prices for: {', '.join(missing)}" if missing else None
        return closes, err
    except Exception as e:  # noqa: BLE001
        return None, f"Prices: {e}"


# ---------------------------------------------------------------------------
# SEC EDGAR XBRL
# ---------------------------------------------------------------------------

def fetch_companyfacts(cik: str) -> tuple[Optional[dict], Optional[str]]:
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    try:
        r = requests.get(url, timeout=60, headers={"User-Agent": config.SEC_USER_AGENT})
        r.raise_for_status()
        return r.json(), None
    except Exception as e:  # noqa: BLE001
        return None, f"EDGAR CIK {cik}: {e}"


def _facts_for(companyfacts: dict, concepts: list[str]) -> tuple[list[dict], Optional[str]]:
    """Return USD fact rows for the first concept that has data, plus its name.

    Some companies switch tags over time, so all listed concepts are merged,
    with earlier concepts in the list winning on duplicate periods.
    """
    gaap = companyfacts.get("facts", {}).get("us-gaap", {})
    merged: dict[tuple, dict] = {}
    used = []
    for concept in concepts:
        units = gaap.get(concept, {}).get("units", {})
        rows = units.get("USD", [])
        if not rows:
            continue
        used.append(concept)
        for row in rows:
            key = (row.get("start"), row.get("end"))
            if key not in merged:
                merged[key] = row
    return list(merged.values()), (", ".join(used) if used else None)


VALID_FORMS = {"10-Q", "10-K", "10-Q/A", "10-K/A", "20-F", "40-F"}


def flow_to_quarterly(rows: list[dict]) -> pd.Series:
    """Turn XBRL duration facts (often year-to-date) into discrete quarters.

    Cash-flow statements are usually reported year-to-date (3, 6, 9, 12 months).
    Within each fiscal year (same start date) a quarter is the difference
    between consecutive YTD values. Discrete 3-month facts are used directly.
    Returns a Series of quarterly values indexed by quarter-end date.
    """
    if not rows:
        return pd.Series(dtype=float)
    df = pd.DataFrame(rows)
    if "start" not in df.columns:
        return pd.Series(dtype=float)
    df = df[df["form"].isin(VALID_FORMS)].copy()
    df["start"] = pd.to_datetime(df["start"])
    df["end"] = pd.to_datetime(df["end"])
    df["filed"] = pd.to_datetime(df["filed"])
    df["days"] = (df["end"] - df["start"]).dt.days
    df = df[(df["days"] >= 80) & (df["days"] <= 380)]
    # Latest filing wins for any duplicated period (restatements).
    df = df.sort_values("filed").drop_duplicates(["start", "end"], keep="last")

    quarters: dict[pd.Timestamp, float] = {}
    # 1) discrete quarters
    for _, r in df[df["days"] <= 100].iterrows():
        quarters[r["end"]] = float(r["val"])
    # 2) derived from YTD chains
    for _, grp in df.groupby("start"):
        grp = grp.sort_values("end")
        prev_val, prev_end = None, None
        for _, r in grp.iterrows():
            if prev_val is None:
                if r["days"] <= 100 and r["end"] not in quarters:
                    quarters[r["end"]] = float(r["val"])
            else:
                gap = (r["end"] - prev_end).days
                if 80 <= gap <= 100 and r["end"] not in quarters:
                    quarters[r["end"]] = float(r["val"]) - prev_val
            prev_val, prev_end = float(r["val"]), r["end"]
    s = pd.Series(quarters, dtype=float).sort_index()
    s.index.name = "end"
    return s


def instant_series(rows: list[dict]) -> pd.Series:
    """Point-in-time facts (debt, backlog) indexed by date, latest filing wins."""
    if not rows:
        return pd.Series(dtype=float)
    df = pd.DataFrame(rows)
    df = df[df["form"].isin(VALID_FORMS)].copy()
    if "start" in df.columns:
        df = df[df["start"].isna()]
    df["end"] = pd.to_datetime(df["end"])
    df["filed"] = pd.to_datetime(df["filed"])
    df = df.sort_values("filed").drop_duplicates(["end"], keep="last")
    return pd.Series(df["val"].astype(float).values, index=df["end"]).sort_index()


def ttm(quarterly: pd.Series) -> pd.Series:
    """Trailing-twelve-month sum, only where four consecutive quarters exist."""
    if quarterly.empty:
        return quarterly
    q = quarterly.sort_index()
    out = {}
    idx = list(q.index)
    for i in range(3, len(idx)):
        span = (idx[i] - idx[i - 3]).days
        if 250 <= span <= 300:
            out[idx[i]] = q.iloc[i - 3: i + 1].sum()
    return pd.Series(out, dtype=float)


def company_fundamentals(companyfacts: dict) -> dict:
    capex_rows, capex_tag = _facts_for(companyfacts, config.CAPEX_CONCEPTS)
    ocf_rows, ocf_tag = _facts_for(companyfacts, config.OCF_CONCEPTS)
    rev_rows, rev_tag = _facts_for(companyfacts, config.REVENUE_CONCEPTS)
    opinc_rows, _ = _facts_for(companyfacts, config.OPINC_CONCEPTS)
    eq_rows, _ = _facts_for(companyfacts, config.EQUITY_CONCEPTS)
    debt_rows, _ = _facts_for(companyfacts, config.DEBT_CONCEPTS)
    rpo_rows, _ = _facts_for(companyfacts, config.RPO_CONCEPTS)
    capex_q = flow_to_quarterly(capex_rows).abs()  # some filers tag as negative
    ocf_q = flow_to_quarterly(ocf_rows)
    rev_q = flow_to_quarterly(rev_rows)
    opinc_q = flow_to_quarterly(opinc_rows)
    return {
        "capex_q": capex_q, "ocf_q": ocf_q, "rev_q": rev_q, "opinc_q": opinc_q,
        "capex_ttm": ttm(capex_q), "ocf_ttm": ttm(ocf_q), "rev_ttm": ttm(rev_q), "opinc_ttm": ttm(opinc_q),
        "equity": instant_series(eq_rows),
        "debt": instant_series(debt_rows),
        "rpo": instant_series(rpo_rows),
        "tags": {"capex": capex_tag, "ocf": ocf_tag, "revenue": rev_tag},
    }


def roic(f: dict, tax_rate: float = config.ROIC_TAX_RATE) -> Optional[float]:
    """Approximate ROIC in percent: TTM operating income x (1 - t) / (equity + LT debt), latest values."""
    if f is None or f["opinc_ttm"].empty or f["equity"].empty:
        return None
    capital = f["equity"].iloc[-1] + (f["debt"].iloc[-1] if not f["debt"].empty else 0.0)
    if capital <= 0:
        return None
    return float(f["opinc_ttm"].iloc[-1] * (1 - tax_rate) / capital * 100)


def aggregate_funding(fundamentals: dict[str, dict]) -> pd.DataFrame:
    """Combine companies by calendar quarter.

    Fiscal quarters are mapped to the calendar quarter containing the period
    end (Oracle's quarters end a month off the calendar). A row is only
    'complete' if every company reported for that quarter.
    """
    frames = []
    for tkr, f in fundamentals.items():
        if f is None:
            continue
        df = pd.DataFrame({"capex": f["capex_q"], "ocf": f["ocf_q"], "rev": f.get("rev_q")})
        df = df.dropna(subset=["capex", "ocf"])
        if df.empty:
            continue
        df["cq"] = pd.PeriodIndex(df.index, freq="Q")
        df = df.groupby("cq").last()
        df["ticker"] = tkr
        frames.append(df.reset_index())
    if not frames:
        return pd.DataFrame()
    long = pd.concat(frames)
    n = len([f for f in fundamentals.values() if f is not None])
    agg = long.groupby("cq").agg(capex=("capex", "sum"), ocf=("ocf", "sum"),
                                 rev=("rev", lambda x: x.sum(min_count=len(x))),
                                 reporters=("ticker", "nunique"))
    agg["complete"] = agg["reporters"] == n
    agg = agg.sort_index()
    agg["capex_ttm"] = agg["capex"].rolling(4).sum()
    agg["ocf_ttm"] = agg["ocf"].rolling(4).sum()
    agg["rev_ttm"] = agg["rev"].rolling(4).sum()
    agg["capex_growth_yoy"] = (agg["capex_ttm"] / agg["capex_ttm"].shift(4) - 1) * 100
    agg["rev_growth_yoy"] = (agg["rev_ttm"] / agg["rev_ttm"].shift(4) - 1) * 100
    agg["complete_8q"] = agg["complete"].rolling(8).apply(lambda x: x.all(), raw=True).astype("boolean")
    agg["complete_ttm"] = agg["complete"].rolling(4).apply(lambda x: x.all(), raw=True).astype("boolean")
    agg["capex_to_ocf_ttm"] = agg["capex_ttm"] / agg["ocf_ttm"]
    agg["fcf_ttm"] = agg["ocf_ttm"] - agg["capex_ttm"]
    return agg


# ---------------------------------------------------------------------------
# SPY holdings (top-10 concentration)
# ---------------------------------------------------------------------------

_SHARE_CLASS = re.compile(r"\s+(CL|CLASS)\s+[A-Z]\b.*$", re.IGNORECASE)


def parse_spy_holdings(raw: pd.DataFrame) -> pd.DataFrame:
    """Find the header row in State Street's sheet and return Name/Weight rows.

    The file has a few title rows above the table. Share classes of the same
    issuer (Alphabet A and C) are combined.
    """
    header_row = None
    for i in range(min(len(raw), 30)):
        vals = [str(v).strip().lower() for v in raw.iloc[i].tolist()]
        if "name" in vals and "weight" in vals:
            header_row = i
            break
    if header_row is None:
        raise ValueError("Could not find Name/Weight header in SPY holdings file")
    df = raw.iloc[header_row + 1:].copy()
    df.columns = [str(c).strip() for c in raw.iloc[header_row].tolist()]
    df = df[["Name", "Weight"]].dropna()
    df["Weight"] = pd.to_numeric(df["Weight"], errors="coerce")
    df = df.dropna()
    df["issuer"] = df["Name"].astype(str).str.upper().str.replace(_SHARE_CLASS, "", regex=True).str.strip()
    return df.groupby("issuer", as_index=False)["Weight"].sum().sort_values("Weight", ascending=False)


def top_n_weight(holdings: pd.DataFrame, n: int = 10) -> float:
    return float(holdings["Weight"].head(n).sum())


def fetch_spy_holdings() -> tuple[Optional[pd.DataFrame], Optional[str]]:
    try:
        r = requests.get(config.SPY_HOLDINGS_URL, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        raw = pd.read_excel(io.BytesIO(r.content), header=None)
        return parse_spy_holdings(raw), None
    except Exception as e:  # noqa: BLE001
        return None, f"SPY holdings: {e}"


# ---------------------------------------------------------------------------
# Manual inputs
# ---------------------------------------------------------------------------

MANUAL_COLUMNS = ["date", "metric", "value", "source", "note"]


def load_manual(path: str = config.MANUAL_CSV) -> pd.DataFrame:
    try:
        df = pd.read_csv(path)
    except FileNotFoundError:
        return pd.DataFrame(columns=MANUAL_COLUMNS)
    for c in MANUAL_COLUMNS:
        if c not in df.columns:
            df[c] = None
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df[MANUAL_COLUMNS].sort_values("date", kind="stable")


def manual_series(manual: pd.DataFrame, metric: str) -> pd.Series:
    sub = manual[(manual["metric"] == metric) & manual["value"].notna() & manual["date"].notna()]
    return pd.Series(sub["value"].values, index=sub["date"]).sort_index()
