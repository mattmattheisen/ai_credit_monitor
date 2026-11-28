"""Synthetic data for demo mode and tests. Not real figures."""

from __future__ import annotations

import numpy as np
import pandas as pd

import config

RNG = np.random.default_rng(7)


def demo_fred() -> dict[str, pd.Series]:
    idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=750)
    out = {}
    for sid, base in {"BAMLC0A0CM": 85, "BAMLC0A4CBBB": 110, "BAMLH0A0HYM2": 300}.items():
        walk = np.cumsum(RNG.normal(0, 0.5, len(idx)))
        trend = np.linspace(0, base * 0.35, len(idx))  # gentle widening late
        out[sid] = pd.Series(base + walk + trend, index=idx, name=sid)
    for sid, base in {"BAMLC0A0CMEY": 5.2, "SOFR": 4.0}.items():  # yields, percent
        walk = np.cumsum(RNG.normal(0, 0.01, len(idx)))
        out[sid] = pd.Series(base + walk, index=idx, name=sid)
    return out


def demo_prices() -> pd.DataFrame:
    idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=750)
    cols = {}
    for t in config.TICKERS:
        drift = {"ORCL": -0.0004, "CRWV": -0.0008, "BIZD": -0.0002, "OWL": -0.0006}.get(t, 0.0004)
        r = RNG.normal(drift, 0.018, len(idx))
        cols[t] = 100 * np.exp(np.cumsum(r))
    return pd.DataFrame(cols, index=idx)


def _ytd_facts(fy_starts, quarterly_vals):
    """Build XBRL-style YTD duration facts from discrete quarterly values."""
    rows = []
    for start, qvals in zip(fy_starts, quarterly_vals):
        ytd = 0.0
        for i, q in enumerate(qvals):
            ytd += q
            end = (start + pd.DateOffset(months=3 * (i + 1)) - pd.Timedelta(days=1))
            rows.append({
                "start": start.strftime("%Y-%m-%d"),
                "end": end.strftime("%Y-%m-%d"),
                "val": ytd,
                "form": "10-K" if i == 3 else "10-Q",
                "filed": (end + pd.Timedelta(days=35)).strftime("%Y-%m-%d"),
            })
    return rows


def demo_companyfacts() -> dict[str, dict]:
    out = {}
    fy_month = {"MSFT": 7, "GOOGL": 1, "AMZN": 1, "META": 1, "ORCL": 6}
    scale = {"MSFT": 1.0, "GOOGL": 1.0, "AMZN": 1.1, "META": 0.7, "ORCL": 0.35}
    this_year = pd.Timestamp.today().year
    for tkr, (cik, _) in config.HYPERSCALERS.items():
        starts = [pd.Timestamp(year=y, month=fy_month[tkr], day=1) for y in range(this_year - 3, this_year)]
        ocf = [[25e9 * scale[tkr] * (1 + 0.05 * (y * 4 + q)) for q in range(4)] for y in range(3)]
        capex = [[ocf[y][q] * (0.45 + 0.08 * (y * 4 + q)) for q in range(4)] for y in range(3)]
        rev = [[ocf[y][q] * 2.2 * (1 + 0.02 * (y * 4 + q)) for q in range(4)] for y in range(3)]
        opinc = [[rev[y][q] * 0.35 for q in range(4)] for y in range(3)]

        def instants(base, growth):
            return [{"end": s.strftime("%Y-%m-%d"), "val": base * scale[tkr] * (1 + growth * i),
                     "form": "10-K", "filed": (s + pd.Timedelta(days=60)).strftime("%Y-%m-%d")}
                    for i, s in enumerate(starts)]

        out[tkr] = {"facts": {"us-gaap": {
            "PaymentsToAcquirePropertyPlantAndEquipment": {"units": {"USD": _ytd_facts(starts, capex)}},
            "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": _ytd_facts(starts, ocf)}},
            "RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": _ytd_facts(starts, rev)}},
            "OperatingIncomeLoss": {"units": {"USD": _ytd_facts(starts, opinc)}},
            "StockholdersEquity": {"units": {"USD": instants(250e9, 0.15)}},
            "LongTermDebtNoncurrent": {"units": {"USD": instants(40e9, 1.0)}},
        }}}
    return out


def demo_spy_holdings_raw() -> pd.DataFrame:
    """Mimics State Street's sheet: title rows, then a Name/Weight table."""
    names = ["NVIDIA CORP", "MICROSOFT CORP", "APPLE INC", "AMAZON.COM INC", "META PLATFORMS INC CLASS A",
             "BROADCOM INC", "ALPHABET INC CL A", "ALPHABET INC CL C", "TESLA INC", "BERKSHIRE HATHAWAY INC CL B",
             "JPMORGAN CHASE + CO", "ELI LILLY + CO"] + [f"OTHER CO {i}" for i in range(40)]
    weights = [7.9, 6.6, 6.2, 4.1, 3.0, 2.8, 2.3, 1.9, 1.8, 1.6, 1.4, 1.2] + [1.0] * 40
    rows = [["Fund Name:", "SPDR S&P 500 ETF Trust", None, None],
            ["Holdings:", "As of 26-Nov-2026", None, None],
            [None, None, None, None],
            ["Name", "Ticker", "Identifier", "Weight"]]
    rows += [[n, "X", "Y", w] for n, w in zip(names, weights)]
    return pd.DataFrame(rows)
