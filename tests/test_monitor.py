import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
import data_sources as ds  # noqa: E402
import demo_data  # noqa: E402
import signals as sig  # noqa: E402


@pytest.fixture(scope="module")
def demo_state():
    funds = {t: ds.company_fundamentals(f) for t, f in demo_data.demo_companyfacts().items()}
    agg = ds.aggregate_funding(funds)
    holdings = ds.parse_spy_holdings(demo_data.demo_spy_holdings_raw())
    manual = ds.load_manual()
    readings = sig.compute_readings(demo_data.demo_fred(), demo_data.demo_prices(), funds, agg, holdings, manual,
                                    today=pd.Timestamp("2026-11-28"))
    return funds, agg, holdings, manual, readings


# --- parsers and transforms --------------------------------------------------

def test_parse_fred_new_and_old_formats():
    for txt in ("observation_date,X\n2026-01-02,0.85\n2026-01-05,.\n2026-01-06,0.9\n",
                "DATE,X\n2026-01-02,0.85\n2026-01-06,0.9\n"):
        assert list(ds.parse_fred_csv(txt, "X").values) == [0.85, 0.9]


def test_ytd_to_quarterly_recovers_discrete_quarters():
    s = ds.flow_to_quarterly(demo_data._ytd_facts([pd.Timestamp("2024-07-01"), pd.Timestamp("2025-07-01")],
                                                  [[10, 20, 30, 40], [50, 60, 70, 80]]))
    assert list(s.values) == [10, 20, 30, 40, 50, 60, 70, 80]


def test_restatement_latest_filing_wins():
    rows = demo_data._ytd_facts([pd.Timestamp("2025-01-01")], [[10, 20, 30, 40]])
    restated = dict(rows[1]); restated["val"] = 35; restated["filed"] = "2026-01-01"
    s = ds.flow_to_quarterly(rows + [restated])
    assert s.iloc[1] == 25 and s.iloc[2] == 25  # 35-10, then 60-35


def test_ttm_requires_consecutive_quarters():
    idx = pd.to_datetime(["2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-09-30"])
    assert list(ds.ttm(pd.Series([1, 2, 3, 4, 5], index=idx, dtype=float)).values) == [10]


def test_spy_holdings_parser_combines_share_classes():
    h = ds.parse_spy_holdings(demo_data.demo_spy_holdings_raw())
    alph = h[h["issuer"] == "ALPHABET INC"]["Weight"].iloc[0]
    assert alph == pytest.approx(4.2)  # 2.3 + 1.9
    assert ds.top_n_weight(h, 10) == pytest.approx(7.9 + 6.6 + 6.2 + 4.2 + 4.1 + 3.0 + 2.8 + 1.8 + 1.6 + 1.4)


def test_rsi_bounds():
    up = pd.Series(range(1, 40), dtype=float)
    assert sig.rsi(up) == 100.0
    assert 0 <= sig.rsi(pd.Series([10, 11, 10, 11, 10, 11, 10, 11, 10, 11, 10, 11, 10, 11, 10, 11.0])) <= 100


def test_roic_and_growth_on_demo(demo_state):
    funds, agg, *_ = demo_state
    for f in funds.values():
        v = ds.roic(f)
        assert v is not None and 0 < v < 100
    assert agg["rev_growth_yoy"].dropna().shape[0] > 0
    assert agg["capex_growth_yoy"].dropna().shape[0] > 0


# --- grading -------------------------------------------------------------------

def test_grade_value_directions():
    assert sig.grade_value(310, "high_bad", 200, 300) == "red"
    assert sig.grade_value(250, "high_bad", 200, 300) == "amber"
    assert sig.grade_value(100, "high_bad", 200, 300) == "green"
    assert sig.grade_value(0.80, "low_bad", 0.95, 0.85) == "red"
    assert sig.grade_value(0.90, "low_bad", 0.95, 0.85) == "amber"
    assert sig.grade_value(1.02, "low_bad", 0.95, 0.85) == "green"
    assert sig.grade_value(None, "high_bad", 1, 2) == "nodata"
    assert sig.grade_value(5, "high_bad", None, None) == "info"


def test_registry_is_consistent():
    keys = [s["key"] for s in config.INDICATORS]
    assert len(keys) == len(set(keys))
    links = {k for k, _, _ in config.LINKS}
    for s in config.INDICATORS:
        assert s["link"] in links
        assert s["direction"] in ("high_bad", "low_bad")
        if s["amber"] is not None:
            if s["direction"] == "high_bad":
                assert s["amber"] < s["red"], s["key"]
            else:
                assert s["amber"] > s["red"], s["key"]
        if s["kind"] == "manual":
            assert s.get("transform") in ("level", "off_high_6m") and s.get("cadence") and s.get("source")


def test_every_indicator_gets_a_reading(demo_state):
    *_, readings = demo_state
    for s in config.INDICATORS:
        assert s["key"] in readings, s["key"]
        assert sig.grade(s["key"], readings[s["key"]]) in sig.ORDER


def test_auto_readings_populated_in_demo(demo_state):
    *_, readings = demo_state
    for k in ["capex_to_ocf", "rev_minus_capex_growth", "roic_avg", "ig_oas_widening", "hy_oas_widening",
              "ig_effective_yield", "sofr", "orcl_vs_msft_dd", "bizd_dd", "owl_dd", "top10_weight",
              "spy_vs_rsp_gap", "qqq_vs_200d", "qqq_rsi14"]:
        assert readings[k]["value"] is not None, k


def test_manual_seed_readings(demo_state):
    """Latest CSV row per metric drives the reading; checked against the file itself, not fixed values."""
    *_, manual, readings = demo_state
    for key in ["oracle_cds_5y_bp", "coreweave_bond_yield_pct", "cape"]:
        latest = ds.manual_series(manual, key).iloc[-1]
        assert readings[key]["value"] == pytest.approx(latest)
    m = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-03-01", "2026-05-01"]),
                      "metric": ["h100_rental_usd_hr"] * 3, "value": [2.0, 4.0, 3.0],
                      "source": ["x"] * 3, "note": [""] * 3})
    r = sig.manual_reading(sig.SPECS["h100_rental_usd_hr"], m, today=pd.Timestamp("2026-05-02"))
    assert r["value"] == pytest.approx(25.0)  # 3.0 is 25% below the 4.0 high


def test_staleness_flag():
    m = pd.DataFrame({"date": pd.to_datetime(["2026-01-01"]), "metric": ["oracle_cds_5y_bp"], "value": [250.0],
                      "source": ["x"], "note": [""]})
    r = sig.manual_reading(sig.SPECS["oracle_cds_5y_bp"], m, today=pd.Timestamp("2026-11-28"))
    assert r["stale"] is True


def test_link_status_and_disagreement():
    assert sig.link_status(["green", "nodata", "amber", "info"]) == "amber"
    assert sig.link_status(["nodata", "info"]) == "nodata"
    assert sig.disagreement_note({"credit": "amber", "supply": "green"})
    assert sig.disagreement_note({"credit": "green", "supply": "green", "demand": "green"}) is None


@pytest.mark.parametrize("demo", ["1", "0", "degraded"])
def test_app_runs_without_exceptions(demo, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("AI_MONITOR_DEMO", demo)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    at = AppTest.from_file(os.path.join(here, "app.py"), default_timeout=180)
    at.run()
    assert not at.exception, at.exception
