"""Terminal-style presentation helpers: CSS, Plotly template, HTML tables."""

from __future__ import annotations

import html

import plotly.graph_objects as go
import plotly.io as pio

AMBER = "#FF9F1C"
CYAN = "#3EC7E0"
WHITE = "#E6E6E6"
DIM = "#7A7A7A"
GRID = "#1E1E1E"
GREEN = "#00D26A"
RED = "#FF3B30"
YELLOW = "#FFD60A"
STEEL = "#6E8CA8"

STATUS = {
    #          label      fg       bg
    "red": ("STRESS", "#FFFFFF", "#B3001B"),
    "amber": ("CAUTION", "#000000", YELLOW),
    "green": ("CALM", GREEN, "#06210F"),
    "info": ("CONTEXT", STEEL, "#0E1620"),
    "nodata": ("N/A", DIM, "#111111"),
}

FONT = "'IBM Plex Mono', Consolas, 'SF Mono', Menlo, 'Courier New', monospace"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&display=swap');
html, body, [class*="st-"], .stMarkdown, .stDataFrame, button, input, textarea {{ font-family: {FONT} !important; }}
[data-testid="stIconMaterial"], .material-symbols-rounded, [class*="material-symbols"] {{
    font-family: 'Material Symbols Rounded' !important; }}
#MainMenu, footer, [data-testid="stDecoration"], [data-testid="stStatusWidget"] {{ display: none !important; }}
header[data-testid="stHeader"] {{ display: none !important; }}
.block-container {{ padding-top: 0.6rem !important; padding-bottom: 1rem !important; max-width: 100% !important; }}
[data-testid="stSidebar"] {{ background: #050505; border-right: 1px solid #222; }}
[data-testid="stSidebar"] * {{ font-size: 12px !important; }}
h1, h2, h3, h4 {{ color: {AMBER} !important; text-transform: uppercase; letter-spacing: 0.06em;
                 font-weight: 600 !important; }}
h2 {{ font-size: 15px !important; border-bottom: 1px solid #333; padding-bottom: 4px; margin-top: 8px !important; }}
h3 {{ font-size: 13px !important; }}
p, li, span, label {{ font-size: 13px; }}
/* Tabs styled as function keys */
.stTabs [data-baseweb="tab-list"] {{ gap: 2px; border-bottom: 1px solid {AMBER}; }}
.stTabs [data-baseweb="tab"] {{ background: #111; color: {WHITE}; padding: 4px 12px; border-radius: 0;
                               font-size: 12px; text-transform: uppercase; height: 28px; }}
.stTabs [aria-selected="true"] {{ background: {AMBER} !important; color: #000 !important; font-weight: 600; }}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{ display: none; }}
/* Buttons */
.stButton button, .stDownloadButton button {{ border-radius: 0; border: 1px solid {AMBER}; background: #000;
                                             color: {AMBER}; text-transform: uppercase; font-size: 12px; }}
.stButton button:hover {{ background: {AMBER}; color: #000; }}
/* Alerts as terminal message lines */
[data-testid="stAlert"] {{ border-radius: 0; background: #0A0A0A !important; border-left: 3px solid {AMBER}; }}
[data-testid="stAlert"] p {{ color: {AMBER}; font-size: 12px; }}
[data-testid="stExpander"] {{ border-radius: 0; border-color: #222; }}
/* Terminal blocks */
.t-bar {{ display:flex; justify-content:space-between; background:{AMBER}; color:#000; font-weight:600;
          padding:3px 10px; font-size:12px; letter-spacing:0.05em; }}
.t-strip {{ display:grid; grid-template-columns: repeat(5, 1fr); border-top:1px solid #222;
            border-left:1px solid #222; margin:6px 0 10px 0; }}
@media (max-width: 900px) {{ .t-strip {{ grid-template-columns: repeat(2, 1fr); }} }}
.t-quote {{ background:#000; padding:5px 8px; border-right:1px solid #222; border-bottom:1px solid #222; }}
.t-quote .k {{ color:{AMBER}; font-size:11px; text-transform:uppercase; }}
.t-quote .v {{ font-size:18px; font-weight:600; }}
.t-quote .s {{ font-size:10px; color:{DIM}; }}
table.t-tab {{ width:100%; border-collapse:collapse; font-size:12.5px; }}
table.t-tab th {{ color:{AMBER}; text-align:left; font-weight:500; border-bottom:1px solid {AMBER};
                 padding:3px 8px; text-transform:uppercase; font-size:11px; }}
table.t-tab td {{ padding:3px 8px; border-bottom:1px solid #161616; vertical-align:top; color:{WHITE}; }}
table.t-tab tr:hover td {{ background:#0D0D0D; }}
table.t-tab td.num {{ text-align:right; white-space:nowrap; font-weight:600; }}
table.t-tab td.dim {{ color:{DIM}; font-size:11.5px; }}
.flag {{ display:inline-block; min-width:62px; text-align:center; padding:0 4px; font-size:11px; font-weight:600; }}
.t-msg {{ font-size:12px; color:{AMBER}; padding:2px 0; }}
.t-msg b {{ color:{WHITE}; }}
.t-cap {{ font-size:11px; color:{DIM}; }}
</style>
"""

pio.templates["terminal"] = go.layout.Template(layout=go.Layout(
    paper_bgcolor="#000", plot_bgcolor="#000",
    font=dict(family=FONT, color=WHITE, size=11),
    title=dict(font=dict(color=AMBER, size=12), x=0, xanchor="left"),
    colorway=[AMBER, CYAN, WHITE, "#D66BFF", GREEN, RED],
    xaxis=dict(gridcolor=GRID, zerolinecolor="#333", linecolor="#333", tickfont=dict(color=DIM)),
    yaxis=dict(gridcolor=GRID, zerolinecolor="#333", linecolor="#333", tickfont=dict(color=DIM), side="right"),
    hoverlabel=dict(bgcolor="#111", bordercolor=AMBER, font=dict(family=FONT, color=WHITE)),
    legend=dict(font=dict(color=WHITE, size=10), bgcolor="rgba(0,0,0,0)"),
))
pio.templates.default = "terminal"


def esc(x) -> str:
    return html.escape("" if x is None else str(x))


def flag(status: str) -> str:
    label, fg, bg = STATUS[status]
    return f"<span class='flag' style='color:{fg};background:{bg}'>{label}</span>"


def status_color(status: str) -> str:
    return {"red": RED, "amber": YELLOW, "green": GREEN, "info": STEEL, "nodata": DIM}[status]


def top_bar(left: str, right: str) -> str:
    return f"<div class='t-bar'><span>{esc(left)}</span><span>{esc(right)}</span></div>"


def quote_strip(quotes: list[tuple[str, str, str, str]]) -> str:
    """quotes: (label, value, status, sub)."""
    cells = "".join(
        f"<div class='t-quote'><div class='k'>{esc(k)}</div>"
        f"<div class='v' style='color:{status_color(s)}'>{esc(v)}</div><div class='s'>{esc(sub)}</div></div>"
        for k, v, s, sub in quotes)
    return f"<div class='t-strip'>{cells}</div>"


def table(headers: list[str], rows: list[list], num_cols: tuple = (), dim_cols: tuple = (), raw_cols: tuple = ()) -> str:
    """Render a dense table. raw_cols hold trusted HTML (flags); everything else is escaped."""
    th = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = []
    for r in rows:
        tds = []
        for i, c in enumerate(r):
            cls = "num" if i in num_cols else "dim" if i in dim_cols else ""
            content = c if i in raw_cols else esc(c)
            tds.append(f"<td class='{cls}'>{content}</td>")
        body.append("<tr>" + "".join(tds) + "</tr>")
    return f"<table class='t-tab'><thead><tr>{th}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def msg(text: str, tag: str = "MSG") -> str:
    return f"<div class='t-msg'>&gt; <b>{esc(tag)}</b> {esc(text)}</div>"
