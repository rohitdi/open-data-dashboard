"""Streamlit dashboard for Karnataka Open Rainfall Data."""

from pathlib import Path
import os
import streamlit as st

from open_data_dashboard.analytics import (
    compute_district_summary,
    compute_monthly_profile,
    export_rainfall_csv,
    filter_dataset,
    generate_insights,
    load_dataset,
)
from open_data_dashboard.fetcher import DEFAULT_CACHE_PATH, DEFAULT_SAMPLE_PATH, fetch_and_cache

st.set_page_config(page_title="Karnataka Rainfall Explorer", layout="wide")
st.title("Karnataka District Rainfall Open-Data Dashboard")

csv_path, source = fetch_and_cache(
    cache_path=DEFAULT_CACHE_PATH,
    fallback_sample_path=DEFAULT_SAMPLE_PATH,
    api_key=os.environ.get("DATA_GOV_API_KEY", ""),
    resource_id=os.environ.get("DATA_GOV_RESOURCE_ID", ""),
)
df = load_dataset(csv_path)

with st.sidebar:
    st.header("Filters")
    districts = sorted(df["District"].unique())
    selected_districts = st.multiselect("Districts", districts, default=districts)
    min_y, max_y = int(df["Year"].min()), int(df["Year"].max())
    year_range = st.slider("Year range", min_y, max_y, (min_y, max_y))
    if st.button("Refresh cache"):
        fetch_and_cache(
            cache_path=DEFAULT_CACHE_PATH,
            fallback_sample_path=DEFAULT_SAMPLE_PATH,
            api_key=os.environ.get("DATA_GOV_API_KEY", ""),
            resource_id=os.environ.get("DATA_GOV_RESOURCE_ID", ""),
            force=True,
        )
        st.rerun()
    st.caption(f"Data source mode: `{source}`")

filtered = filter_dataset(df, selected_districts, year_range)

c1, c2, c3 = st.columns(3)
c1.metric("Records", len(filtered))
c2.metric("Avg Annual (mm)", f"{filtered['Annual_mm'].mean():.1f}" if not filtered.empty else "0.0")
c3.metric("Avg Monsoon (mm)", f"{filtered['Monsoon_mm'].mean():.1f}" if not filtered.empty else "0.0")

st.download_button(
    label="Download filtered data (CSV)",
    data=export_rainfall_csv(filtered),
    file_name="karnataka_rainfall_filtered.csv",
    mime="text/csv",
    disabled=filtered.empty,
)

st.subheader("Plain-Language Insights")
for line in generate_insights(filtered):
    st.markdown(f"- {line}")

col_left, col_right = st.columns(2)
with col_left:
    st.subheader("Average Annual Rainfall by District (mm)")
    dist_df = compute_district_summary(filtered).set_index("District")
    st.bar_chart(dist_df["Mean_Annual_mm"])

with col_right:
    st.subheader("Monthly Rainfall Profile (mm)")
    month_df = compute_monthly_profile(filtered).set_index("Month")
    st.bar_chart(month_df["Mean_mm"])

st.subheader("Annual Trend by District")
trend = filtered.pivot(index="Year", columns="District", values="Annual_mm")
st.line_chart(trend)

st.divider()
st.caption(
    "Data Source & License: Based on India Meteorological Department (IMD) / Open Government Data (data.gov.in) "
    "Karnataka district rainfall series, published under the Government Open Data License - India (GODL). "
    "Bundled CSV (`data/karnataka_rainfall_sample.csv`) is a representative offline subset for 2020-2024."
)
