"""AI Credit Cycle Monitor.

Run:  streamlit run app.py
Demo: set AI_MONITOR_DEMO=1, or use the sidebar toggle, to run on synthetic data.
"""

from __future__ import annotations

import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import config
import data_sources as ds
import demo_data
import signals as sig

st.set_page_config(page_title="AI Credit Cycle Monitor", layout="wide")

COLORS = {"green": "#2e7d32", "amber": "#ed8f03", "red": "#c62828", "nodata": "#9e9e9e", "info": "#5c7a99"}
LABELS = {"green": "Calm", "amber": "Caution", "red": "Stress", "nodata": "No data", "info": "Context"}
LINK_NAMES = {k: n for k, n, _ in config.LINKS}


# ---------------------------------------------------------------------------
# Data loading (cached)
# ---------------------------------------------------------------------------

@st.cache_data(ttl=config.CACHE_TTL_SECONDS, show_spinner="Loading FRED series…")
def load_fred():
    out, errs = {}, []
    for sid in config.FRED_SERIES:
        s, e = ds.fetch_fred(sid)
        if s is not None:
            out[sid] = s
        if e:
            errs.append(e)
    return out, errs


@st.cache_data(ttl=config.CACHE_TTL_SECONDS, show_spinner="Loading prices…")
def load_prices():
    return ds.fetch_prices(list(config.TICKERS))


@st.cache_data(ttl=config.CACHE_TTL_SECONDS, show_spinner="Loading company filings from SEC EDGAR…")
def load_fundamentals():
    out, errs = {}, []
    for tkr, (cik, _) in config.HYPERSCALERS.items():
        facts, e = ds.fetch_companyfacts(cik)
        if e:
            errs.append(e)
            out[tkr] = None
            continue
        out[tkr] = ds.company_fundamentals(facts)
    return out, errs


@st.cache_data(ttl=config.CACHE_TTL_SECONDS, show_spinner="Loading SPY holdings…")
def load_holdings():
    return ds.fetch_spy_holdings()


def load_all(demo: bool):
    if demo:
        fred = demo_data.demo_fred()
        prices = demo_data.demo_prices()
        funds = {t: ds.company_fundamentals(f) for t, f in demo_data.demo_companyfacts().items()}
        holdings = ds.parse_spy_holdings(demo_data.demo_spy_holdings_raw())
        return fred, prices, funds, holdings, []
    fred, e1 = load_fred()
    prices, e2 = load_prices()
    funds, e3 = load_fundamentals()
    holdings, e4 = load_holdings()
    errs = e1 + [e for e in (e2, e4) if e] + e3
    return fred, prices, funds, holdings, errs


# ---------------------------------------------------------------------------
# UI helpers
# ---------------------------------------------------------------------------

def badge(status: str) -> str:
    return (f"<span style='background:{COLORS[status]};color:white;padding:2px 10px;"
            f"border-radius:10px;font-size:0.8rem;font-weight:600'>{LABELS[status]}</span>")


def indicator_row(spec: dict, reading: dict, status: str):
    c1, c2 = st.columns([1, 5])
    c1.markdown(badge(status), unsafe_allow_html=True)
    tag = " · *manual*" if spec["kind"] == "manual" else ""
    c2.markdown(f"**{spec['label']}**{tag}  \n{reading['detail']}")


def line_chart(series: dict, title: str, yaxis: str, hlines=None, height=320, key=None):
    fig = go.Figure()
    drew = False
    for name, s in series.items():
        if s is None or s.dropna().empty:
            continue
        mode = "lines+markers" if len(s.dropna()) < 30 else "lines"
        fig.add_trace(go.Scatter(x=s.index, y=s.values, name=name, mode=mode))
        drew = True
    if not drew:
        st.caption(f"{title}: no data yet.")
        return
    for y, label, color in (hlines or []):
        fig.add_hline(y=y, line_dash="dot", line_color=color, annotation_text=label, annotation_position="top left")
    fig.update_layout(title=title, height=height, margin=dict(l=10, r=10, t=40, b=10), yaxis_title=yaxis,
                      hovermode="x unified", legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig, width="stretch", key=key)


def rebased(prices, cols):
    p = prices[[c for c in cols if c in prices.columns]].dropna(how="all") if prices is not None else None
    if p is None or p.empty:
        return {}
    return {c: p[c] / p[c].dropna().iloc[0] * 100 for c in p.columns if not p[c].dropna().empty}


def thresholds_for(key):
    s = sig.SPECS[key]
    if s.get("amber") is None:
        return None
    return [(s["amber"], "Caution", COLORS["amber"]), (s["red"], "Stress", COLORS["red"])]


def bn(x):
    return "—" if x is None or pd.isna(x) else f"${x / 1e9:,.0f}B"


# ---------------------------------------------------------------------------
# Sidebar and data
# ---------------------------------------------------------------------------

st.sidebar.title("AI Credit Cycle Monitor")
demo = st.sidebar.toggle("Demo mode (synthetic data)", value=os.environ.get("AI_MONITOR_DEMO") == "1")
if st.sidebar.button("Refresh data now"):
    st.cache_data.clear()
st.sidebar.caption("Automated: FRED, Yahoo Finance (yfinance), SEC EDGAR XBRL, State Street SPY holdings. "
                   "Everything marked *manual* comes from manual_inputs.csv.")
st.sidebar.caption(f"SEC User-Agent: `{config.SEC_USER_AGENT}`")
if "contact@example.com" in config.SEC_USER_AGENT and not demo:
    st.sidebar.warning("Set SEC_USER_AGENT to your name and email; the SEC may block the default.")

fred, prices, funds, holdings, errors = load_all(demo)
manual = ds.load_manual()
agg = ds.aggregate_funding(funds) if funds else pd.DataFrame()
readings = sig.compute_readings(fred, prices, funds, agg, holdings, manual)
status = {k: sig.grade(k, r) for k, r in readings.items()}
by_link = {k: [s for s in config.INDICATORS if s["link"] == k] for k, _, _ in config.LINKS}
link_status = {k: sig.link_status([status[s["key"]] for s in specs]) for k, specs in by_link.items()}

if demo:
    st.warning("DEMO MODE: FRED, price, EDGAR and holdings data below are synthetic. Manual entries are your real "
               "saved readings. Turn off the toggle for live data.")
if errors:
    with st.expander(f"{len(errors)} data source issue(s)", expanded=False):
        for e in errors:
            st.write("• " + e)

stale = [s["label"] for s in config.INDICATORS if readings[s["key"]].get("stale")]

# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------

tab_names = ["Overview"] + [n for _, n, _ in config.LINKS] + ["Annual checks", "Manual data", "Method"]
tabs = dict(zip(tab_names, st.tabs(tab_names)))

with tabs["Overview"]:
    st.header("Where the chain stands")
    st.caption("Each link shows its worst-graded indicator. There is deliberately no composite score: "
               "the links can disagree, and the disagreement is the information.")
    for row in (config.LINKS[:3], config.LINKS[3:]):
        cols = st.columns(3)
        for col, (k, name, question) in zip(cols, row):
            with col.container(border=True):
                st.markdown(f"#### {name}")
                st.markdown(badge(link_status[k]), unsafe_allow_html=True)
                st.caption(question)
                counts = pd.Series([status[s["key"]] for s in by_link[k]]).value_counts()
                st.caption(" · ".join(f"{counts[c]} {LABELS[c].lower()}" for c in
                                      ["red", "amber", "green", "info", "nodata"] if c in counts))
    note = sig.disagreement_note(link_status)
    if note:
        st.info(note)
    if stale:
        st.warning(f"{len(stale)} manual reading(s) are stale: " + "; ".join(stale))
    st.subheader("All indicators")
    table = pd.DataFrame([{
        "Link": LINK_NAMES[s["link"]], "Indicator": s["label"], "Status": LABELS[status[s["key"]]],
        "Reading": sig._fmt(readings[s["key"]]["value"], s["unit"]),
        "Source": "manual" if s["kind"] == "manual" else "auto",
        "Stale": "yes" if readings[s["key"]].get("stale") else "",
    } for s in config.INDICATORS])
    st.dataframe(table, hide_index=True, width="stretch",
                 column_config={"Status": st.column_config.TextColumn(width="small")})


def link_header(k):
    name = LINK_NAMES[k]
    question = next(q for kk, _, q in config.LINKS if kk == k)
    st.header(f"{name}: {question}")
    for s in by_link[k]:
        indicator_row(s, readings[s["key"]], status[s["key"]])
    st.divider()


with tabs["Funding"]:
    link_header("funding")
    if not agg.empty:
        a = agg.copy()
        a.index = a.index.to_timestamp(how="end").normalize()
        complete = a["complete_ttm"].fillna(False).astype(bool)
        line_chart({"Capex ÷ OCF (TTM)": a["capex_to_ocf_ttm"].where(complete)},
                   "Combined capex as a share of operating cash flow", "ratio",
                   hlines=[(1.0, "100%: capex = all operating cash", COLORS["red"]),
                           (0.4, "~40%: prior 10-yr average", COLORS["green"])], key="f1")
        line_chart({"Capex (TTM)": a["capex_ttm"].where(complete) / 1e9,
                    "Operating cash flow (TTM)": a["ocf_ttm"].where(complete) / 1e9,
                    "Free cash flow (TTM)": a["fcf_ttm"].where(complete) / 1e9},
                   "Five hyperscalers combined, $B", "$B", key="f2")
        rows = []
        for tkr, f in funds.items():
            name = config.HYPERSCALERS[tkr][1]
            if f is None:
                rows.append({"Company": name})
                continue
            c = f["capex_ttm"].iloc[-1] if not f["capex_ttm"].empty else None
            o = f["ocf_ttm"].iloc[-1] if not f["ocf_ttm"].empty else None
            rows.append({"Company": name, "Capex TTM": bn(c), "OCF TTM": bn(o),
                         "Capex ÷ OCF": "—" if not c or not o else f"{c / o:.0%}",
                         "Long-term debt": bn(f["debt"].iloc[-1]) if not f["debt"].empty else "—",
                         "Backlog (RPO)": bn(f["rpo"].iloc[-1]) if not f["rpo"].empty else "—",
                         "As of": f["capex_ttm"].index[-1].date() if not f["capex_ttm"].empty else "—"})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption("Fiscal quarters are mapped to calendar quarters (Oracle's end a month off); combined figures "
                   "only for quarters where all five reported. Cash capex excludes finance leases and "
                   "off-balance-sheet SPV builds such as Meta's Hyperion.")
    else:
        st.info("No EDGAR data loaded.")

with tabs["Credit markets"]:
    link_header("credit")
    line_chart({"Oracle 5-yr CDS": ds.manual_series(manual, "oracle_cds_5y_bp")}, "Oracle 5-yr CDS (manual)", "bp",
               hlines=thresholds_for("oracle_cds_5y_bp"), key="c1")
    line_chart({"CoreWeave bond yield": ds.manual_series(manual, "coreweave_bond_yield_pct")},
               "CoreWeave bond yield (manual)", "%", hlines=thresholds_for("coreweave_bond_yield_pct"), key="c2")
    line_chart({"IG OAS": fred.get("BAMLC0A0CM"), "BBB OAS": fred.get("BAMLC0A4CBBB")},
               "Investment-grade spreads (FRED)", "bp", key="c3")
    line_chart({"High-yield OAS": fred.get("BAMLH0A0HYM2")}, "High-yield spread (FRED)", "bp", key="c4")
    line_chart({"IG effective yield": fred.get("BAMLC0A0CMEY"), "SOFR": fred.get("SOFR")},
               "Borrowing costs (FRED)", "%", key="c5")
    if prices is not None and {"ORCL", "MSFT"} <= set(prices.columns):
        ratio = (prices["ORCL"] / prices["MSFT"]).dropna()
        line_chart({"ORCL ÷ MSFT": ratio / ratio.iloc[0] * 100}, "Oracle relative to Microsoft (start = 100)",
                   "index", key="c6")

with tabs["Private credit"]:
    link_header("private")
    line_chart(rebased(prices, ["BIZD", "OWL", "ARCC"]), "BDC ETF, Blue Owl and Ares Capital (start = 100)",
               "index", key="p1")
    line_chart({"BDC price ÷ NAV": ds.manual_series(manual, "bizd_price_to_nav")}, "BDC price ÷ NAV (manual)", "×",
               hlines=[(1.0, "Par", COLORS["green"]), (0.85, "Stress", COLORS["red"])], key="p2")
    st.caption("Also worth recording by hand each quarter: non-traded BDC redemption requests versus their caps, "
               "and strong-tenant SPV bonds (Meta's Beignet) versus weak-tenant ones, from FINRA TRACE.")

with tabs["Utilization & supply"]:
    link_header("supply")
    line_chart({"H100": ds.manual_series(manual, "h100_rental_usd_hr"),
                "B200": ds.manual_series(manual, "b200_rental_usd_hr")}, "GPU rental prices (manual)", "$/GPU-hr",
               key="s1")
    line_chart(rebased(prices, ["NVDA", "SMH", "CRWV", "HUT"]), "Suppliers and leveraged builders (start = 100)",
               "index", key="s2")
    line_chart({"TSMC revenue YoY": ds.manual_series(manual, "tsmc_rev_yoy_pct"),
                "Memory prices MoM": ds.manual_series(manual, "memory_price_mom_pct")},
               "Supply chain (manual)", "%", key="s3")

with tabs["Demand"]:
    link_header("demand")
    if not agg.empty and "rev_growth_yoy" in agg:
        a = agg.copy()
        a.index = a.index.to_timestamp(how="end").normalize()
        ok = a["complete_8q"].fillna(False).astype(bool)
        line_chart({"Revenue growth (TTM YoY)": a["rev_growth_yoy"].where(ok),
                    "Capex growth (TTM YoY)": a["capex_growth_yoy"].where(ok)},
                   "Five hyperscalers: is revenue keeping up with capex?", "%", key="d1")
        st.caption("This is a stand-in for Exponential View's 'industry strain' test (AI revenue vs AI investment). "
                   "Total revenue includes non-AI businesses, so it flatters the picture; cloud segment growth "
                   "(manual) is the closer measure.")
    line_chart({"Anthropic QoQ": ds.manual_series(manual, "anthropic_rev_growth_qoq_pct"),
                "Cloud QoQ (avg)": ds.manual_series(manual, "cloud_rev_growth_qoq_pct")},
               "Revenue growth (manual)", "%", key="d2")

with tabs["Market froth"]:
    link_header("market")
    if prices is not None and "QQQ" in prices.columns:
        q = prices["QQQ"].dropna()
        line_chart({"QQQ": q, "200-day average": q.rolling(200).mean()}, "Nasdaq 100 trend", "price", key="m1")
    if holdings is not None and not holdings.empty:
        h = holdings.head(10)
        fig = go.Figure(go.Bar(x=h["Weight"], y=h["issuer"].str.title(), orientation="h"))
        fig.update_layout(title="Top 10 S&P 500 weights (%)", height=360, margin=dict(l=10, r=10, t=40, b=10),
                          yaxis=dict(autorange="reversed"))
        st.plotly_chart(fig, width="stretch", key="m2")

with tabs["Annual checks"]:
    st.header("Annual and slow-moving checks")
    st.caption("Recorded by hand from 10-Ks and auction results. Shown as entered, not graded.")
    slow = manual[manual["metric"].astype(str).str.startswith(config.ANNUAL_PREFIXES)]
    st.dataframe(slow.assign(date=slow["date"].dt.date), hide_index=True, width="stretch")
    st.markdown(
        "- **Depreciation lives** (`depr_life_yrs_<TICKER>`): a company *shortening* lives is admitting the "
        "economic life is shorter.\n"
        "- **Nvidia equity investments in customers** (`nvda_customer_investments_bn`) as a share of revenue: "
        "growth in that ratio is the circularity warning.\n"
        "- **Leases not yet commenced** (`leases_not_commenced_bn_<TICKER>`): the off-balance-sheet build.\n"
        "- **Power capacity costs** (`pjm_*`, or `miso_*` for Minnesota).")

with tabs["Manual data"]:
    st.header("Manual data")
    guide = pd.DataFrame([{
        "Metric key": s["key"], "Indicator": s["label"], "Where to get it": s.get("source", ""),
        "Every (days)": s.get("cadence"),
        "Latest": readings[s["key"]]["as_of"].date() if readings[s["key"]]["as_of"] is not None else "—",
        "Stale": "yes" if readings[s["key"]].get("stale") else "",
    } for s in config.INDICATORS if s["kind"] == "manual"])
    with st.expander("What to enter, and where to find it", expanded=bool(stale)):
        st.dataframe(guide, hide_index=True, width="stretch")
    st.caption("One row per reading. Enter raw levels (e.g. H100 $/hr, not the % change); the app computes changes.")
    editable = manual.copy().reset_index(drop=True)
    editable["date"] = editable["date"].dt.date
    edited = st.data_editor(editable, num_rows="dynamic", width="stretch", hide_index=True,
                            column_config={"date": st.column_config.DateColumn("date"),
                                           "metric": st.column_config.SelectboxColumn(
                                               "metric", options=sorted(set(guide["Metric key"]) |
                                                                        set(manual["metric"].dropna()))),
                                           "value": st.column_config.NumberColumn("value")})
    c1, c2 = st.columns(2)
    if c1.button("Save manual data"):
        try:
            edited.to_csv(config.MANUAL_CSV, index=False)
            st.success("Saved.")
            st.rerun()
        except Exception as e:  # noqa: BLE001
            st.error(f"Could not save: {e}")
    c2.download_button("Download manual_inputs.csv", edited.to_csv(index=False), "manual_inputs.csv", "text/csv")
    st.caption("On Render or Streamlit Cloud the disk resets on restart: download after editing, or commit the CSV.")

with tabs["Method"]:
    st.header("Method and thresholds")
    st.markdown(
        "The monitor follows the chain: hyperscalers spend beyond their cash (**funding**), the gap is borrowed "
        "(**credit markets**), part of it sits in private vehicles marked by model (**private credit**), the build "
        "only pays if compute stays scarce (**utilization & supply**) and revenue keeps up (**demand**), and "
        "**market froth** shows how much optimism is already priced in.\n\n"
        "Indicator coverage borrows from Finimize's AI Bubble Dashboard and Exponential View's 'Boom or Bubble' "
        "gauges, rebuilt from original sources. Thresholds are starting hypotheses: backtest them before relying "
        "on them, and edit them in `config.py`.")
    st.dataframe(pd.DataFrame([{
        "Indicator": s["label"], "Link": LINK_NAMES[s["link"]], "Source": s["kind"],
        "Worse when": "higher" if s["direction"] == "high_bad" else "lower",
        "Caution at": s.get("amber"), "Stress at": s.get("red"),
    } for s in config.INDICATORS]), hide_index=True, width="stretch")
    st.caption("Not investment advice. Third-party data may be delayed, revised or wrong.")
