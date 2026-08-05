"""AdOps-Copilot - Ad Operations Analytics Demo Dashboard.

Run with: streamlit run frontend/app.py   (from the adops-agent-platform repo root)
Loads bundled datasets and runs the analyzer modules (pandas/numpy only).
"""

from __future__ import annotations

import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP_ROOT))

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="AdOps-Copilot",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded",
)

DATA_DIR = APP_ROOT / "datasets"


@st.cache_data
def load_data():
    delivery = pd.read_csv(DATA_DIR / "delivery_logs.csv")
    delivery["timestamp"] = pd.to_datetime(delivery["timestamp"])
    campaigns = pd.read_csv(DATA_DIR / "campaigns.csv")
    inventory = pd.read_csv(DATA_DIR / "inventory.csv")
    return delivery, campaigns, inventory


@st.cache_resource
def get_analyzers():
    from src.analytics.ctr_analyzer import CTRAnalyzer
    from src.analytics.fill_rate_analyzer import FillRateAnalyzer
    from src.analytics.pacing_analyzer import PacingAnalyzer

    return CTRAnalyzer(), FillRateAnalyzer(), PacingAnalyzer()


def main():
    delivery, campaigns, inventory = load_data()
    ctr_an, fill_an, pacing_an = get_analyzers()

    st.title("AdOps-Copilot")
    st.caption("Ad operations analytics — fill rate, CTR, pacing, and campaign health")

    campaign_ids = [""] + sorted(delivery.campaign_id.unique().tolist())
    with st.sidebar:
        st.header("Filters")
        campaign = st.selectbox("Campaign", campaign_ids)
        run = st.button("Analyze", type="primary", use_container_width=True)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Delivery rows", f"{len(delivery):,}")
    c2.metric("Impressions", f"{delivery.impressions.sum():,}")
    c3.metric("Clicks", f"{delivery.clicks.sum():,}")
    c4.metric("Revenue", f"${delivery.revenue.sum():,.0f}")

    if not run:
        st.info("Select a campaign and press **Analyze**.")
        return

    cid = campaign or None

    st.subheader("CTR Analysis")
    try:
        ctr = ctr_an.analyze_ctr(delivery, campaign_id=cid)
        mc1, mc2, mc3 = st.columns(3)
        mc1.metric("Current CTR", f"{ctr.get('current_ctr', 0):.2f}%")
        mc2.metric("Previous CTR", f"{ctr.get('previous_ctr', 0):.2f}%")
        mc3.metric("Change", f"{ctr.get('change_pct', 0):+.2f}%")
        ma = ctr.get("moving_avg_7d")
        if isinstance(ma, pd.Series):
            st.line_chart(ma)
        with st.expander("CTR details"):
            st.json(ctr, default=str)
    except Exception as exc:  # noqa: BLE001
        st.warning(f"CTR analysis unavailable: {exc}")

    st.subheader("Fill Rate Analysis")
    try:
        fill = fill_an.analyze_fill_rate(delivery)
        c1, c2, c3 = st.columns(3)
        c1.metric("Current fill rate", f"{fill.get('current_rate', 0)*100:.1f}%")
        c2.metric("Previous", f"{fill.get('previous_rate', 0)*100:.1f}%")
        c3.metric("Trend", str(fill.get("trend", "")))
        with st.expander("Fill rate details"):
            st.json(fill, default=str)
    except Exception as exc:  # noqa: BLE001
        st.warning(f"Fill rate analysis unavailable: {exc}")

    st.subheader("Pacing Analysis")
    try:
        pacing = pacing_an.analyze_campaign_pacing(campaigns, delivery)
        rows = []
        for cid_k, res in pacing.items():
            imp = res.get("impressions_pacing", {})
            rows.append(
                {
                    "campaign_id": cid_k,
                    "delivered_impressions": res.get("delivered_impressions", 0),
                    "pace_pct": imp.get("pace_pct", 0),
                    "expected_pct": imp.get("expected_pct", 0),
                    "status": imp.get("status", ""),
                }
            )
        df = pd.DataFrame(rows)
        st.dataframe(df)
        if not df.empty:
            fig = px.bar(df, x="campaign_id", y="pace_pct", color="status")
            st.plotly_chart(fig, use_container_width=True)
    except Exception as exc:  # noqa: BLE001
        st.warning(f"Pacing analysis unavailable: {exc}")

    st.subheader("Inventory")
    st.dataframe(inventory)


main()
