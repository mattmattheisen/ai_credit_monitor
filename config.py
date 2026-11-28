"""Configuration for the AI Credit Cycle Monitor.

Everything you might want to tune lives here: data sources, company CIKs,
and the indicator registry with its traffic-light thresholds. Thresholds are
starting hypotheses, not validated rules. Backtest them before relying on them.
"""

import os

# --- SEC EDGAR -----------------------------------------------------------
# The SEC requires a User-Agent that identifies you with a contact email.
SEC_USER_AGENT = os.environ.get("SEC_USER_AGENT", "AI Credit Monitor research contact@example.com")

HYPERSCALERS = {
    "MSFT": ("0000789019", "Microsoft"),
    "GOOGL": ("0001652044", "Alphabet"),
    "AMZN": ("0001018724", "Amazon"),
    "META": ("0001326801", "Meta"),
    "ORCL": ("0001341439", "Oracle"),
}

# XBRL concepts, in order of preference (companies tag differently).
CAPEX_CONCEPTS = ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
                  "PaymentsForProceedsFromProductiveAssets"]
OCF_CONCEPTS = ["NetCashProvidedByUsedInOperatingActivities",
                "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"]
REVENUE_CONCEPTS = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
                    "RevenueFromContractWithCustomerIncludingAssessedTax"]
OPINC_CONCEPTS = ["OperatingIncomeLoss"]
EQUITY_CONCEPTS = ["StockholdersEquity",
                   "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"]
DEBT_CONCEPTS = ["LongTermDebtNoncurrent", "LongTermDebt"]
RPO_CONCEPTS = ["RevenueRemainingPerformanceObligation"]

# Tax rate used to approximate NOPAT for ROIC = op. income x (1 - t) / (equity + LT debt).
ROIC_TAX_RATE = 0.18

# --- FRED (no API key needed for the CSV endpoint) ------------------------
FRED_SERIES = {
    "BAMLC0A0CM": ("ICE BofA US Corporate (IG) OAS", "bp"),
    "BAMLC0A4CBBB": ("ICE BofA BBB OAS", "bp"),
    "BAMLH0A0HYM2": ("ICE BofA US High Yield OAS", "bp"),
    "BAMLC0A0CMEY": ("ICE BofA US Corporate (IG) effective yield", "pct"),
    "SOFR": ("Secured Overnight Financing Rate", "pct"),
}

# --- Market prices (via yfinance) -----------------------------------------
TICKERS = {
    "ORCL": "Oracle", "MSFT": "Microsoft", "GOOGL": "Alphabet", "AMZN": "Amazon", "META": "Meta",
    "NVDA": "Nvidia", "CRWV": "CoreWeave", "HUT": "Hut 8",
    "BIZD": "VanEck BDC Income ETF", "OWL": "Blue Owl Capital", "ARCC": "Ares Capital (BDC)",
    "SPY": "S&P 500 ETF", "RSP": "S&P 500 Equal Weight ETF", "QQQ": "Nasdaq 100 ETF", "SMH": "Semiconductor ETF",
}
PRICE_HISTORY = "3y"

# State Street publishes SPY's full holdings daily (used for top-10 concentration).
SPY_HOLDINGS_URL = ("https://www.ssga.com/us/en/intermediary/library-content/products/fund-data/"
                    "etfs/us/holdings-daily-us-en-spy.xlsx")

MANUAL_CSV = os.path.join(os.path.dirname(__file__), "manual_inputs.csv")
CACHE_TTL_SECONDS = 6 * 60 * 60

# --- The chain ------------------------------------------------------------
LINKS = [
    ("funding", "Funding", "Are the hyperscalers spending beyond their cash?"),
    ("credit", "Credit markets", "Are lenders demanding more to hold the debt?"),
    ("private", "Private credit", "Are the off-balance-sheet lenders showing strain?"),
    ("supply", "Utilization & supply", "Is compute scarce or in glut, and is the supply chain overheating?"),
    ("demand", "Demand", "Is AI revenue keeping up with AI investment?"),
    ("market", "Market froth", "How stretched and crowded are equity investors?"),
]

# --- Indicator registry ---------------------------------------------------
# kind:       "auto" (computed from live sources) or "manual" (from manual_inputs.csv)
# direction:  "high_bad" or "low_bad"; amber/red None means shown but not graded
# transform:  manual only. "level" = latest value; "off_high_6m" = % below trailing 6-month high
# cadence:    manual only. Expected days between readings; older than 1.5x is flagged stale
# source:     where to get a manual reading
INDICATORS = [
    # Funding
    dict(key="capex_to_ocf", link="funding", kind="auto", label="Capex ÷ operating cash flow (TTM, 5 hyperscalers)",
         unit="x", direction="high_bad", amber=0.80, red=1.00),
    dict(key="forecast_capex_12m_bn", link="funding", kind="manual", label="Hyperscaler capex guidance, next 12 months",
         unit="$B", direction="high_bad", amber=None, red=None, transform="level", cadence=95,
         source="Sum of the five companies' capex guidance from earnings calls (paid consensus is the alternative)"),

    # Credit
    dict(key="oracle_cds_5y_bp", link="credit", kind="manual", label="Oracle 5-yr CDS", unit="bp",
         direction="high_bad", amber=200, red=300, transform="level", cadence=10,
         source="ICE/Bloomberg; regularly quoted in Bloomberg, CNBC, Reuters coverage"),
    dict(key="coreweave_bond_yield_pct", link="credit", kind="manual", label="CoreWeave bond yield", unit="%",
         direction="high_bad", amber=10, red=15, transform="level", cadence=10,
         source="FINRA TRACE bond lookup (finra-markets.morningstar.com), a liquid CRWV senior note"),
    dict(key="ig_oas_widening", link="credit", kind="auto", label="IG corporate OAS, widening vs 1-yr low",
         unit="bp", direction="high_bad", amber=25, red=50),
    dict(key="hy_oas_widening", link="credit", kind="auto", label="High-yield OAS, widening vs 1-yr low",
         unit="bp", direction="high_bad", amber=75, red=150),
    dict(key="ig_effective_yield", link="credit", kind="auto", label="IG corporate effective yield", unit="%",
         direction="high_bad", amber=5.5, red=6.5),
    dict(key="sofr", link="credit", kind="auto", label="SOFR (cost of short-term funding)", unit="%",
         direction="high_bad", amber=None, red=None),
    dict(key="orcl_vs_msft_dd", link="credit", kind="auto", label="Oracle relative to Microsoft, off 1-yr high",
         unit="%", direction="high_bad", amber=15, red=30),

    # Private credit
    dict(key="bizd_dd", link="private", kind="auto", label="BDC ETF (BIZD), off 1-yr high", unit="%",
         direction="high_bad", amber=8, red=15),
    dict(key="owl_dd", link="private", kind="auto", label="Blue Owl (OWL), off 1-yr high", unit="%",
         direction="high_bad", amber=20, red=40),
    dict(key="bizd_price_to_nav", link="private", kind="manual", label="Public BDC average price ÷ NAV", unit="x",
         direction="low_bad", amber=0.95, red=0.85, transform="level", cadence=95,
         source="Sector average: BDC Investor price/NAV screen, 9fin or Raymond James BDC weekly. Avoid single names like ARCC, which trade near par"),

    # Utilization & supply
    dict(key="h100_rental_usd_hr", link="supply", kind="manual", label="H100 rental price, off 6-month high", unit="%",
         direction="high_bad", amber=10, red=25, transform="off_high_6m", cadence=10,
         source="Silicon Data SDH100RT or SemiAnalysis composite (gpu-index.semianalysis.com). Stick to one"),
    dict(key="b200_rental_usd_hr", link="supply", kind="manual", label="B200 rental price, off 6-month high", unit="%",
         direction="high_bad", amber=10, red=25, transform="off_high_6m", cadence=10,
         source="Same provider as H100"),
    dict(key="dc_vacancy_pct", link="supply", kind="manual", label="Data center vacancy (primary markets)", unit="%",
         direction="high_bad", amber=4, red=8, transform="level", cadence=200,
         source="CBRE or JLL North America data center report"),
    dict(key="memory_price_mom_pct", link="supply", kind="manual", label="Memory prices, month-over-month",
         unit="%", direction="high_bad", amber=8, red=15, transform="level", cadence=35,
         source="TrendForce/DRAMeXchange headlines (contract DRAM). High = supply squeeze, a sign of overheating"),
    dict(key="tsmc_rev_yoy_pct", link="supply", kind="manual", label="TSMC monthly revenue, year-over-year", unit="%",
         direction="low_bad", amber=10, red=0, transform="level", cadence=35,
         source="TSMC investor relations, monthly revenue release (around the 10th)"),
    dict(key="asml_euv_12m", link="supply", kind="manual", label="ASML EUV systems sold, past 12 months", unit="units",
         direction="low_bad", amber=None, red=None, transform="level", cadence=95,
         source="ASML quarterly results, systems sold by technology"),
    dict(key="electricity_2028_usd_mwh", link="supply", kind="manual", label="Power futures, 2028 delivery",
         unit="$/MWh", direction="high_bad", amber=None, red=None, transform="level", cadence=35,
         source="PJM West or MISO forward prices in market coverage (CME/ICE data is paid)"),
    dict(key="chips_vs_power_gap", link="supply", kind="manual", label="Chips sold vs. planned power additions",
         unit="", direction="high_bad", amber=None, red=None, transform="level", cadence=95,
         source="Your own estimate: GPU shipments' power draw vs. EIA planned capacity additions"),

    # Demand
    dict(key="rev_minus_capex_growth", link="demand", kind="auto",
         label="Revenue growth minus capex growth (TTM YoY, 5 hyperscalers)", unit="pp",
         direction="low_bad", amber=-10, red=-25),
    dict(key="roic_avg", link="demand", kind="auto", label="Average ROIC, 5 hyperscalers (approx.)", unit="%",
         direction="low_bad", amber=15, red=10),
    dict(key="cloud_rev_growth_yoy_pct", link="demand", kind="manual",
         label="Average cloud revenue growth, YoY (AWS, Azure, Google Cloud)", unit="%",
         direction="low_bad", amber=25, red=15, transform="level", cadence=95,
         source="Segment growth in each company's quarterly earnings release (segments aren't in XBRL facts)"),
    dict(key="anthropic_rev_growth_qoq_pct", link="demand", kind="manual", label="Anthropic revenue growth, QoQ",
         unit="%", direction="low_bad", amber=25, red=10, transform="level", cadence=95,
         source="Reported run-rate revenue in news coverage (private company)"),
    dict(key="anthropic_rev_per_compute", link="demand", kind="manual", label="Anthropic revenue ÷ compute spend",
         unit="x", direction="low_bad", amber=None, red=None, transform="level", cadence=95,
         source="Reported revenue and compute costs in news coverage"),
    dict(key="open_weight_share_pct", link="demand", kind="manual", label="Open-weight model share (OpenRouter)",
         unit="%", direction="high_bad", amber=60, red=75, transform="level", cadence=35,
         source="OpenRouter public rankings. High = pricing pressure on paid models"),
    dict(key="ai_spend_per_employee_usd", link="demand", kind="manual", label="Monthly AI spend per employee (top firms)",
         unit="$", direction="low_bad", amber=None, red=None, transform="level", cadence=35,
         source="Ramp AI Index (published free)"),
    dict(key="ai_share_business_spend_pct", link="demand", kind="manual", label="AI share of business spend (ex payroll)",
         unit="%", direction="low_bad", amber=None, red=None, transform="level", cadence=35,
         source="Ramp AI Index (published free)"),
    dict(key="llm_token_expenditure_idx", link="demand", kind="manual", label="LLM token expenditure index",
         unit="", direction="low_bad", amber=None, red=None, transform="level", cadence=35,
         source="Silicon Data SDLLMTK (paid); enter only if you have access"),

    # Market froth
    dict(key="top10_weight", link="market", kind="auto", label="Top-10 weight in the S&P 500", unit="%",
         direction="high_bad", amber=33, red=38),
    dict(key="spy_vs_rsp_gap", link="market", kind="auto", label="Cap-weight minus equal-weight, 1-yr return",
         unit="pp", direction="high_bad", amber=10, red=20),
    dict(key="qqq_vs_200d", link="market", kind="auto", label="Nasdaq 100 vs. its 200-day average", unit="%",
         direction="low_bad", amber=0, red=-8),
    dict(key="qqq_rsi14", link="market", kind="auto", label="Nasdaq 100 14-day RSI", unit="",
         direction="high_bad", amber=None, red=None),
    dict(key="cape", link="market", kind="manual", label="S&P 500 CAPE ratio", unit="x",
         direction="high_bad", amber=32, red=38, transform="level", cadence=35,
         source="Robert Shiller's online data (shillerdata.com) or multpl.com"),
    dict(key="margin_debt_yoy_pct", link="market", kind="manual", label="US margin debt, year-over-year", unit="%",
         direction="high_bad", amber=20, red=30, transform="level", cadence=35,
         source="FINRA margin statistics (monthly)"),
    dict(key="aaii_bull_minus_bear", link="market", kind="manual", label="AAII sentiment, bulls minus bears", unit="pp",
         direction="high_bad", amber=None, red=None, transform="level", cadence=10,
         source="AAII weekly sentiment survey"),
    dict(key="sox_fwd_pe", link="market", kind="manual", label="Semiconductor index forward P/E", unit="x",
         direction="high_bad", amber=25, red=35, transform="level", cadence=35,
         source="Paid consensus, or quoted in market coverage"),
]

# Manual metrics that are recorded but not part of the registry (shown on Annual checks).
ANNUAL_PREFIXES = ("depr_life_yrs_", "leases_not_commenced_bn_", "nvda_customer_investments_bn",
                   "pjm_", "miso_")
