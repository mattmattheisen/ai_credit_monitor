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
import ui

st.set_page_config(page_title="AI Credit Cycle Monitor", layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)

COLORS = {"green": ui.GREEN, "amber": ui.YELLOW, "red": ui.RED, "nodata": ui.DIM, "info": ui.STEEL}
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
        if os.environ.get("AI_MONITOR_DEMO") == "degraded":
            prices[["ORCL", "OWL", "QQQ"]] = float("nan")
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

def html(s: str):
    st.markdown(s, unsafe_allow_html=True)


def line_chart(series: dict, title: str, yaxis: str, hlines=None, height=280, key=None):
    fig = go.Figure()
    drew = False
    for name, s in series.items():
        if s is None or s.dropna().empty:
            continue
        mode = "lines+markers" if len(s.dropna()) < 30 else "lines"
        fig.add_trace(go.Scatter(x=s.index, y=s.values, name=name, mode=mode, line=dict(width=1.4),
                                 marker=dict(size=5)))
        drew = True
    if not drew:
        html(f"<div class='t-cap'>{ui.esc(title.upper())}: NO DATA YET</div>")
        return
    for y, label, color in (hlines or []):
        fig.add_hline(y=y, line_dash="dot", line_width=1, line_color=color, annotation_text=label.upper(),
                      annotation_position="top left", annotation_font=dict(color=color, size=10))
    unit = f"  [{yaxis}]" if yaxis else ""
    fig.update_layout(title=dict(text=title.upper() + unit, font=dict(color=ui.AMBER, size=12)),
                      height=height, margin=dict(l=8, r=8, t=30, b=8),
                      hovermode="x unified", showlegend=sum(1 for v in series.values()
                                                            if v is not None and not v.dropna().empty) > 1,
                      legend=dict(orientation="h", y=1.02, x=1, xanchor="right", yanchor="bottom"))
    pts = pd.concat([v.dropna() for v in series.values() if v is not None and not v.dropna().empty])
    if pts.index.nunique() < 3:  # few manual readings: give the date axis a sensible span
        lo, hi = pts.index.min(), pts.index.max()
        fig.update_xaxes(type="date", range=[lo - pd.Timedelta(days=45), hi + pd.Timedelta(days=45)])
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})


def safe(draw):
    """Run one chart; if its data is missing or malformed, show a short error instead of stopping the page."""
    try:
        draw()
    except Exception as e:  # noqa: BLE001
        html(ui.msg(f"Chart unavailable ({type(e).__name__}). Data for it may not have loaded.", "ERR"))


def chart_pair(left, right):
    """Draw two charts side by side; each arg is a zero-arg callable."""
    c1, c2 = st.columns(2)
    with c1:
        safe(left)
    with c2:
        safe(right)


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

st.sidebar.markdown("### AI Credit Monitor")
demo = st.sidebar.toggle("Demo mode (synthetic data)", value=os.environ.get("AI_MONITOR_DEMO") in ("1", "degraded"))
if st.sidebar.button("Refresh data"):
    st.cache_data.clear()
st.sidebar.caption("AUTO: FRED · Yahoo Finance · SEC EDGAR · State Street SPY holdings. "
                   "MANUAL: manual_inputs.csv")
st.sidebar.caption(f"SEC UA: {config.SEC_USER_AGENT}")
if "contact@example.com" in config.SEC_USER_AGENT and not demo:
    st.sidebar.warning("Set SEC_USER_AGENT (name + email) in Render → Environment.")

fred, prices, funds, holdings, errors = load_all(demo)
manual = ds.load_manual()
agg = ds.aggregate_funding(funds) if funds else pd.DataFrame()
readings = sig.compute_readings(fred, prices, funds, agg, holdings, manual)
status = {k: sig.grade(k, r) for k, r in readings.items()}
by_link = {k: [s for s in config.INDICATORS if s["link"] == k] for k, _, _ in config.LINKS}
link_status = {k: sig.link_status([status[s["key"]] for s in specs]) for k, specs in by_link.items()}
stale = [s["label"] for s in config.INDICATORS if readings[s["key"]].get("stale")]

now_ct = pd.Timestamp.now(tz="America/Chicago")
html(ui.top_bar("AI CREDIT CYCLE MONITOR  <GO>",
                f"{'DEMO DATA' if demo else 'LIVE'}  |  {now_ct:%d-%b-%Y %H:%M} CT"))
if errors:
    with st.expander(f"{len(errors)} DATA SOURCE ISSUE(S)", expanded=False):
        for e in errors:
            html(ui.msg(e, "ERR"))

# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------

tab_names = ["Overview"] + [n for _, n, _ in config.LINKS] + ["Annual checks", "Manual data", "Method"]
tabs = dict(zip(tab_names, st.tabs(tab_names)))

def last_level(series):
    s = series.dropna() if series is not None else pd.Series(dtype=float)
    return (float(s.iloc[-1]), s.index[-1]) if not s.empty else (None, None)


def quote(label, value_text, key, sub=""):
    return (label, value_text, status.get(key, "nodata"), sub)


def asof(r):
    return r["as_of"].strftime("%d-%b-%y") if r.get("as_of") is not None else ""


with tabs["Overview"]:
    ig_lvl, _ = last_level(fred.get("BAMLC0A0CM"))
    hy_lvl, _ = last_level(fred.get("BAMLH0A0HYM2"))
    h100, h100_d = last_level(ds.manual_series(manual, "h100_rental_usd_hr"))
    R = readings
    f = sig._fmt
    html(ui.quote_strip([
        quote("Capex/OCF", f(R["capex_to_ocf"]["value"], "x"), "capex_to_ocf", "5 hyperscalers TTM"),
        quote("ORCL 5Y CDS", f(R["oracle_cds_5y_bp"]["value"], "bp"), "oracle_cds_5y_bp", asof(R["oracle_cds_5y_bp"])),
        quote("CRWV bond yld", f(R["coreweave_bond_yield_pct"]["value"], "%"), "coreweave_bond_yield_pct",
              asof(R["coreweave_bond_yield_pct"])),
        quote("IG OAS", "—" if ig_lvl is None else f"{ig_lvl:.0f} bp", "ig_oas_widening",
              "" if R["ig_oas_widening"]["value"] is None else f"+{R['ig_oas_widening']['value']:.0f} vs 1y low"),
        quote("HY OAS", "—" if hy_lvl is None else f"{hy_lvl:.0f} bp", "hy_oas_widening",
              "" if R["hy_oas_widening"]["value"] is None else f"+{R['hy_oas_widening']['value']:.0f} vs 1y low"),
        quote("SOFR", f(R["sofr"]["value"], "%"), "sofr", asof(R["sofr"])),
        quote("H100 $/hr", "—" if h100 is None else f"${h100:.2f}", "h100_rental_usd_hr",
              "" if h100_d is None else f"{h100_d:%d-%b-%y}"),
        quote("Rev−Capex gr", f(R["rev_minus_capex_growth"]["value"], "pp"), "rev_minus_capex_growth", "TTM YoY"),
        quote("Top-10 wt", f(R["top10_weight"]["value"], "%"), "top10_weight", "S&P 500"),
        quote("QQQ vs 200D", f(R["qqq_vs_200d"]["value"], "%"), "qqq_vs_200d", "Nasdaq 100"),
    ]))

    left, right = st.columns([3, 2])
    with left:
        st.markdown("## Chain status")
        rows = []
        for k, name, question in config.LINKS:
            c = pd.Series([status[s["key"]] for s in by_link[k]]).value_counts()
            rows.append([name.upper(), ui.flag(link_status[k]), c.get("red", 0), c.get("amber", 0),
                         c.get("green", 0), c.get("info", 0) + c.get("nodata", 0), question])
        html(ui.table(["Link", "Status", "Str", "Cau", "Calm", "Oth", "Question"], rows,
                      num_cols=(2, 3, 4, 5), dim_cols=(6,), raw_cols=(1,)))
        html("<div class='t-cap'>Each link shows its worst-graded indicator. No composite score: "
             "when links disagree, the disagreement is the information.</div>")
    with right:
        st.markdown("## Messages")
        note = sig.disagreement_note(link_status)
        if note:
            html(ui.msg(note, "SIGNAL"))
        if stale:
            html(ui.msg(f"{len(stale)} manual reading(s) stale: " + "; ".join(stale), "STALE"))
        if demo:
            html(ui.msg("Demo mode: FRED, price, EDGAR and holdings series are synthetic.", "DEMO"))
        if errors:
            html(ui.msg(f"{len(errors)} data source issue(s); see the bar at top.", "ERR"))
        if not (note or stale or demo or errors):
            html(ui.msg("No messages.", "OK"))

    st.markdown("## Monitor")
    rows = [[LINK_NAMES[s["link"]].upper(), s["label"], ui.flag(status[s["key"]]),
             f(readings[s["key"]]["value"], s["unit"]), asof(readings[s["key"]]),
             ("MAN" if s["kind"] == "manual" else "AUTO") + (" *STALE" if readings[s["key"]].get("stale") else "")]
            for s in config.INDICATORS]
    html(ui.table(["Link", "Indicator", "Status", "Reading", "As of", "Src"], rows,
                  num_cols=(3,), dim_cols=(4, 5), raw_cols=(2,)))


def link_header(k):
    name = LINK_NAMES[k]
    question = next(q for kk, _, q in config.LINKS if kk == k)
    st.markdown(f"## {name} — {question}")
    rows = [[ui.flag(status[s["key"]]), s["label"], sig._fmt(readings[s["key"]]["value"], s["unit"]),
             readings[s["key"]]["detail"], "MAN" if s["kind"] == "manual" else "AUTO"] for s in by_link[k]]
    html(ui.table(["Status", "Indicator", "Reading", "Detail", "Src"], rows,
                  num_cols=(2,), dim_cols=(3, 4), raw_cols=(0,)))


def cap(text):
    html(f"<div class='t-cap'>{ui.esc(text)}</div>")


with tabs["Funding"]:
    link_header("funding")
    if not agg.empty:
        a = agg.copy()
        a.index = a.index.to_timestamp(how="end").normalize()
        complete = a["complete_ttm"].fillna(False).astype(bool)
        chart_pair(
            lambda: line_chart({"Capex ÷ OCF (TTM)": a["capex_to_ocf_ttm"].where(complete)},
                               "Capex as share of operating cash flow", "ratio",
                               hlines=[(1.0, "100% = all operating cash", COLORS["red"]),
                                       (0.4, "~40% prior 10-yr avg", COLORS["green"])], key="f1"),
            lambda: line_chart({"Capex": a["capex_ttm"].where(complete) / 1e9,
                                "Op. cash flow": a["ocf_ttm"].where(complete) / 1e9,
                                "Free cash flow": a["fcf_ttm"].where(complete) / 1e9},
                               "Five hyperscalers combined, TTM $B", "$B", key="f2"))
        st.markdown("## By company")
        rows = []
        for tkr, fu in funds.items():
            if fu is None:
                rows.append([tkr, "—", "—", "—", "—", "—", "—"])
                continue
            c = fu["capex_ttm"].iloc[-1] if not fu["capex_ttm"].empty else None
            o = fu["ocf_ttm"].iloc[-1] if not fu["ocf_ttm"].empty else None
            rows.append([tkr, bn(c), bn(o), "—" if not c or not o else f"{c / o:.0%}",
                         bn(fu["debt"].iloc[-1]) if not fu["debt"].empty else "—",
                         bn(fu["rpo"].iloc[-1]) if not fu["rpo"].empty else "—",
                         f"{fu['capex_ttm'].index[-1]:%d-%b-%y}" if not fu["capex_ttm"].empty else "—"])
        html(ui.table(["Ticker", "Capex TTM", "OCF TTM", "Capex/OCF", "LT debt", "Backlog (RPO)", "As of"], rows,
                      num_cols=(1, 2, 3, 4, 5), dim_cols=(6,)))
        cap("Fiscal quarters mapped to calendar quarters (Oracle's end a month off); combined figures only where all "
            "five reported. Cash capex excludes finance leases and off-balance-sheet SPV builds (e.g. Meta Hyperion).")
    else:
        html(ui.msg("No EDGAR data loaded.", "ERR"))

with tabs["Credit markets"]:
    link_header("credit")
    chart_pair(
        lambda: line_chart({"ORCL 5Y CDS": ds.manual_series(manual, "oracle_cds_5y_bp")}, "Oracle 5Y CDS (manual)",
                           "bp", hlines=thresholds_for("oracle_cds_5y_bp"), key="c1"),
        lambda: line_chart({"CRWV yield": ds.manual_series(manual, "coreweave_bond_yield_pct")},
                           "CoreWeave bond yield (manual)", "%", hlines=thresholds_for("coreweave_bond_yield_pct"),
                           key="c2"))
    chart_pair(
        lambda: line_chart({"IG OAS": fred.get("BAMLC0A0CM"), "BBB OAS": fred.get("BAMLC0A4CBBB")},
                           "Investment-grade spreads", "bp", key="c3"),
        lambda: line_chart({"HY OAS": fred.get("BAMLH0A0HYM2")}, "High-yield spread", "bp", key="c4"))

    def orcl_ratio():
        if prices is not None and {"ORCL", "MSFT"} <= set(prices.columns):
            ratio = (prices["ORCL"] / prices["MSFT"]).dropna()
            if ratio.empty:
                line_chart({}, "Oracle relative to Microsoft (=100)", "idx", key="c6")
                return
            line_chart({"ORCL/MSFT": ratio / ratio.iloc[0] * 100}, "Oracle relative to Microsoft (=100)", "idx",
                       key="c6")
    chart_pair(
        lambda: line_chart({"IG eff. yield": fred.get("BAMLC0A0CMEY"), "SOFR": fred.get("SOFR")},
                           "Borrowing costs", "%", key="c5"),
        orcl_ratio)

with tabs["Private credit"]:
    link_header("private")
    chart_pair(
        lambda: line_chart(rebased(prices, ["BIZD", "OWL", "ARCC"]), "BIZD · OWL · ARCC (=100)", "idx", key="p1"),
        lambda: line_chart({"BDC P/NAV": ds.manual_series(manual, "bizd_price_to_nav")}, "BDC price / NAV (manual)",
                           "x", hlines=[(1.0, "Par", COLORS["green"]), (0.85, "Stress", COLORS["red"])], key="p2"))
    cap("Also record by hand each quarter: non-traded BDC redemption requests vs caps, and strong-tenant SPV bonds "
        "(Meta Beignet) vs weak-tenant ones, from FINRA TRACE.")

with tabs["Utilization & supply"]:
    link_header("supply")
    chart_pair(
        lambda: line_chart({"H100": ds.manual_series(manual, "h100_rental_usd_hr"),
                            "B200": ds.manual_series(manual, "b200_rental_usd_hr")}, "GPU rental prices (manual)",
                           "$/hr", key="s1"),
        lambda: line_chart(rebased(prices, ["NVDA", "SMH", "CRWV", "HUT"]), "Suppliers and leveraged builders (=100)",
                           "idx", key="s2"))
    chart_pair(
        lambda: line_chart({"TSMC rev YoY": ds.manual_series(manual, "tsmc_rev_yoy_pct"),
                            "Memory MoM": ds.manual_series(manual, "memory_price_mom_pct")},
                           "Supply chain (manual)", "%", key="s3"),
        lambda: None)

with tabs["Demand"]:
    link_header("demand")

    def rev_vs_capex():
        if not agg.empty and "rev_growth_yoy" in agg:
            a = agg.copy()
            a.index = a.index.to_timestamp(how="end").normalize()
            ok = a["complete_8q"].fillna(False).astype(bool)
            line_chart({"Revenue gr": a["rev_growth_yoy"].where(ok), "Capex gr": a["capex_growth_yoy"].where(ok)},
                       "Hyperscalers: revenue vs capex growth, TTM YoY", "%", key="d1")
    chart_pair(
        rev_vs_capex,
        lambda: line_chart({"Anthropic QoQ": ds.manual_series(manual, "anthropic_rev_growth_qoq_pct"),
                            "Cloud YoY avg": ds.manual_series(manual, "cloud_rev_growth_yoy_pct")},
                           "Revenue growth (manual)", "%", key="d2"))
    cap("Stand-in for Exponential View's 'industry strain' test. Total revenue includes non-AI businesses and flatters "
        "the picture; cloud segment growth (manual) is the closer measure.")

with tabs["Market froth"]:
    link_header("market")

    def qqq():
        if prices is not None and "QQQ" in prices.columns:
            q = prices["QQQ"].dropna()
            line_chart({"QQQ": q, "200D": q.rolling(200).mean()}, "Nasdaq 100 trend", "px", key="m1")

    def top10():
        if holdings is not None and not holdings.empty:
            h = holdings.head(10)
            fig = go.Figure(go.Bar(x=h["Weight"], y=h["issuer"].str.slice(0, 22), orientation="h",
                                   marker_color=ui.AMBER, text=h["Weight"].map(lambda v: f"{v:.1f}"),
                                   textposition="outside", textfont=dict(color=ui.WHITE, size=10)))
            fig.update_layout(title=dict(text="TOP 10 S&P 500 WEIGHTS  [%]", font=dict(color=ui.AMBER, size=12)), height=280, margin=dict(l=8, r=30, t=30, b=8),
                              yaxis=dict(autorange="reversed", side="left", gridcolor="#000"),
                              xaxis=dict(showgrid=False, showticklabels=False))
            st.plotly_chart(fig, width="stretch", key="m2", config={"displayModeBar": False})
    chart_pair(qqq, top10)

with tabs["Annual checks"]:
    st.markdown("## Annual and slow-moving checks")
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
    st.markdown("## Manual data")
    guide = pd.DataFrame([{
        "Metric key": s["key"], "Indicator": s["label"], "Where to get it": s.get("source", ""),
        "Every (days)": str(s.get("cadence")),
        "Latest": f"{readings[s['key']]['as_of']:%d-%b-%y}" if readings[s["key"]]["as_of"] is not None else "—",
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
    st.markdown("## Method and thresholds")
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
