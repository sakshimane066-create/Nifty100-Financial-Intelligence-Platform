"""Look and feel for the page background and the left sidebar only.

Cards (KPI tiles), charts, tables and reports are not touched.
"""

import streamlit as st

NAVY = "#1F3864"
BLUE = "#2E5C9A"

# Page icons in the sidebar list, matched on the end of each page link.
NAV_ICONS = {
    "/": "🏦",
    "/home": "🏠",
    "/profile": "🏢",
    "/screener": "🔎",
    "/peers": "👥",
    "/trends": "📈",
    "/sectors": "🧭",
    "/capital": "💰",
    "/reports": "📄",
    "/valuation": "⚖️",
    "/cashflow": "💵",
}

_icon_css = "\n".join(
    f'[data-testid="stSidebarNav"] a[href$="{href}"] p::before'
    f' {{ content: "{icon}  "; }}'
    for href, icon in NAV_ICONS.items()
)

CSS = f"""
/* ---------- page background ---------- */
.stApp, [data-testid="stAppViewContainer"] {{
    background: linear-gradient(180deg, #F7FAFE 0%, #EAF1FA 100%);
}}
[data-testid="stHeader"] {{ background: transparent; }}

/* ---------- left sidebar ---------- */
[data-testid="stSidebar"] {{
    background: linear-gradient(180deg, #FFFFFF 0%, #E6EEF9 100%);
    border-right: 1px solid #D3DEEE;
    box-shadow: 3px 0 14px rgba(31, 56, 100, 0.08);
}}

/* brand banner above the page list */
[data-testid="stSidebarNav"]::before {{
    content: "N100 Financial Intelligence";
    display: block;
    margin: 0.4rem 0.75rem 0.9rem 0.75rem;
    padding: 0.9rem 1rem;
    border-radius: 12px;
    background: linear-gradient(135deg, {NAVY} 0%, {BLUE} 100%);
    color: #FFFFFF;
    font-weight: 700;
    font-size: 1.02rem;
    letter-spacing: 0.2px;
    box-shadow: 0 4px 12px rgba(31, 56, 100, 0.25);
}}

/* page list */
[data-testid="stSidebarNav"] a {{
    margin: 2px 0.6rem;
    padding: 0.5rem 0.8rem;
    border-radius: 10px;
    color: {NAVY};
    font-weight: 500;
    transition: background 0.15s ease, transform 0.15s ease;
}}
[data-testid="stSidebarNav"] a span,
[data-testid="stSidebarNav"] a p {{
    text-transform: capitalize;
    color: inherit;
}}
[data-testid="stSidebarNav"] a:hover {{
    background: #D8E5F7;
    transform: translateX(3px);
}}
[data-testid="stSidebarNav"] a[aria-current="page"] {{
    background: {NAVY};
    color: #FFFFFF;
    font-weight: 600;
    box-shadow: 0 3px 10px rgba(31, 56, 100, 0.25);
}}
[data-testid="stSidebarNav"] a[aria-current="page"] span,
[data-testid="stSidebarNav"] a[aria-current="page"] p {{ color: #FFFFFF; }}
{_icon_css}

/* simulated-data notice */
.n100-sim-badge {{
    margin: 0.2rem 0 0.6rem 0;
    padding: 0.55rem 0.8rem;
    border-radius: 10px;
    background: #FFF4D6;
    border: 1px solid #F0D58A;
    color: #7A5A00;
    font-size: 0.82rem;
    line-height: 1.35;
}}
"""


def apply_style() -> None:
    """Inject the page background and sidebar styling."""
    st.html(f"<style>{CSS}</style>")


def simulated_badge() -> None:
    """Sidebar notice that market data is simulated (same wording as before)."""
    st.sidebar.markdown(
        '<div class="n100-sim-badge">Stock prices, market cap and valuation '
        "multiples are <b>SIMULATED</b> datasets.</div>",
        unsafe_allow_html=True,
    )
