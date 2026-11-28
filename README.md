# AI Credit Cycle Monitor

A Streamlit dashboard that tracks whether the AI data center buildout is following the fiber-bust pattern. It covers 37 indicators across six links of the chain:

| Link | Question | Examples |
|---|---|---|
| Funding | Are the hyperscalers spending beyond their cash? | Capex ÷ operating cash flow, capex guidance |
| Credit markets | Are lenders demanding more to hold the debt? | Oracle CDS, CoreWeave bond yield, IG/HY spreads, SOFR |
| Private credit | Are the off-balance-sheet lenders showing strain? | BDC ETF, Blue Owl, BDC price ÷ NAV |
| Utilization & supply | Is compute scarce or in glut? | H100/B200 rental prices, memory prices, TSMC revenue |
| Demand | Is AI revenue keeping up with AI investment? | Revenue vs capex growth, ROIC, cloud and Anthropic growth |
| Market froth | How stretched are equity investors? | Top-10 weight, CAPE, margin debt, Nasdaq trend |

Each link gets a traffic light (Calm / Caution / Stress) from its worst-graded indicator. Ungraded indicators show as Context. There is no composite score on purpose; when links disagree, the overview says so.

Indicator coverage borrows from Finimize's AI Bubble Dashboard and Exponential View's "Boom or Bubble" gauges, rebuilt from original sources.

## What updates automatically (free, no API keys)

| Source | What |
|---|---|
| FRED `fredgraph.csv` | IG, BBB and HY option-adjusted spreads; IG effective yield; SOFR |
| Yahoo Finance via `yfinance` | Prices for ORCL, MSFT, GOOGL, AMZN, META, NVDA, CRWV, HUT, BIZD, OWL, ARCC, SPY, RSP, QQQ, SMH |
| SEC EDGAR XBRL | Capex, operating cash flow, revenue, operating income, equity, debt, backlog for the five hyperscalers |
| State Street | SPY's daily holdings file, for top-10 concentration |

## What you enter by hand

Everything marked *manual* comes from `manual_inputs.csv`. The Manual data tab has a guide listing each metric key, where to find it, and how often to update it. The overview flags any reading older than 1.5× its expected cadence as stale.

The file ships seeded with dated, sourced readings, including Finimize's October 2026 values for the indicators it tracks. The weekly ones (Oracle CDS, CoreWeave yield, GPU rents, AAII) will show as stale until you add current readings.

Enter raw levels: GPU rents in $/hour, not percent changes. The app computes changes.

## Run it locally

```bash
cd ai_credit_dashboard
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export SEC_USER_AGENT="Your Name you@yourdomain.com"   # Windows: set SEC_USER_AGENT=...
streamlit run app.py
```

First load takes 20 to 60 seconds; results cache for 6 hours. Use **Demo mode** in the sidebar (or `AI_MONITOR_DEMO=1`) to try it on synthetic data.

## Deploy on Render

- Build command: `pip install -r requirements.txt`
- Start command: `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`
- Environment variable: `SEC_USER_AGENT`

The disk resets on restart, so edits made on the Manual data tab are lost unless you download the CSV and commit it. The simplest routine: edit `manual_inputs.csv` in the repo and push.

## Thresholds

Every indicator, its direction and its thresholds are in `config.py` under `INDICATORS`. Set `amber`/`red` to `None` to show an indicator without grading it. All thresholds are starting hypotheses; backtest the credit and BDC rules against 2000 to 2002, 2008 and 2022 before trusting them.

## Known limits

- Revenue growth vs capex growth uses *total* revenue, which includes non-AI businesses and flatters the picture. Cloud segment growth (manual) is closer; segment data isn't in XBRL company facts.
- ROIC is approximate: TTM operating income × (1 − 18%) ÷ (equity + long-term debt).
- Cash capex excludes finance leases and off-balance-sheet SPV builds such as Meta's Hyperion.
- Fiscal quarters map to calendar quarters (Oracle's end a month off); combined figures only use quarters where all five reported.
- XBRL tags vary by company; fallbacks are in `config.py`. A company showing "—" likely uses a tag not on the list.
- `yfinance` and the State Street file URL are unofficial and occasionally change. If one breaks, that indicator shows "No data" rather than crashing.
- Seeded Finimize readings are dated to month-end because Finimize shows months only.

## Tests

```bash
pytest -q
```

16 tests: parsers, year-to-date-to-quarter conversion, restatements, TTM logic, ROIC, holdings parsing, RSI, every grading rule, registry consistency, staleness, and full app runs in demo and live modes.

Not investment advice.
