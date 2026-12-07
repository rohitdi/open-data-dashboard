"""Tests for open-data-dashboard."""

from pathlib import Path
from unittest.mock import MagicMock
import pytest

from open_data_dashboard.analytics import (
    compute_district_summary,
    compute_monthly_profile,
    filter_dataset,
    generate_insights,
    load_dataset,
)
from open_data_dashboard.fetcher import fetch_and_cache


SAMPLE_CSV = Path(__file__).resolve().parent.parent / "data" / "karnataka_rainfall_sample.csv"


def test_load_and_filter_dataset():
    df = load_dataset(SAMPLE_CSV)
    assert len(df) == 40  # 8 districts * 5 years
    filtered = filter_dataset(df, districts=["Belagavi", "Ballari"], year_range=(2022, 2024))
    assert len(filtered) == 6
    assert set(filtered["District"]) == {"Belagavi", "Ballari"}


def test_summaries_and_plain_language_insights():
    df = load_dataset(SAMPLE_CSV)
    dist_summary = compute_district_summary(df)
    assert dist_summary.iloc[0]["District"] == "Dakshina Kannada"
    assert dist_summary.iloc[-1]["District"] == "Ballari"

    monthly = compute_monthly_profile(df)
    assert len(monthly) == 12
    assert monthly.loc[monthly["Mean_mm"].idxmax(), "Month"] == "Jul"

    insights = generate_insights(df)
    assert len(insights) == 4
    assert "Dakshina Kannada" in insights[0]
    assert "Ballari" in insights[1]


def test_invalid_dataset_raises_clear_error(tmp_path: Path):
    bad = tmp_path / "bad.csv"
    bad.write_text("foo,bar\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing required columns"):
        load_dataset(bad)


def test_fetch_and_cache_ttl_live_mock_and_sample_fallback(tmp_path: Path):
    cache = tmp_path / "cache.csv"

    # First call without API key copies sample
    p1, src1 = fetch_and_cache(cache, SAMPLE_CSV)
    assert src1 == "sample"
    assert p1.is_file()

    # Immediate second call hits TTL cache
    _, src2 = fetch_and_cache(cache, SAMPLE_CSV, ttl_hours=24)
    assert src2 == "cache"

    # Force with mocked live data.gov.in response
    sess = MagicMock()
    resp = MagicMock(text=SAMPLE_CSV.read_text(encoding="utf-8"))
    resp.raise_for_status.return_value = None
    sess.get.return_value = resp
    _, src3 = fetch_and_cache(cache, SAMPLE_CSV, api_key="k", resource_id="rid", force=True, session=sess)
    assert src3 == "live"
    assert sess.get.call_count == 1


@pytest.mark.parametrize("metric", ["Annual_mm", "Monsoon_mm"])
def test_district_summary_uses_selected_metric_and_filters(metric):
    import pandas as pd

    df = pd.DataFrame({
        "District": ["A", "A", "B", "A"],
        "Year": [2022, 2023, 2023, 2024],
        "Annual_mm": [200.0, 100.0, 250.0, 9999.0],
        "Monsoon_mm": [90.0, 110.0, 50.0, 9999.0],
    })
    filtered = filter_dataset(df, ["A", "B"], (2022, 2023))
    result = compute_district_summary(filtered, metric=metric).set_index("District")
    assert result.loc["A", f"Mean_{metric}"] == (150.0 if metric == "Annual_mm" else 100.0)
    assert result.loc["A", f"Min_{metric}"] == (100.0 if metric == "Annual_mm" else 90.0)
    assert result.loc["A", f"Max_{metric}"] == (200.0 if metric == "Annual_mm" else 110.0)
    assert list(result.index) == (["B", "A"] if metric == "Annual_mm" else ["A", "B"])
    empty = compute_district_summary(filtered.iloc[:0], metric=metric)
    assert empty.empty
    assert list(empty.columns) == ["District", f"Mean_{metric}", f"Min_{metric}", f"Max_{metric}"]


def test_district_summary_rejects_unknown_metric():
    df = load_dataset(SAMPLE_CSV)
    for data in [df, df.iloc[:0]]:
        with pytest.raises(ValueError, match="metric"):
            compute_district_summary(data, metric="Jan")


def test_comparison_selector_updates_chart_without_changing_annual_insights(monkeypatch):
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    from open_data_dashboard import fetcher

    monkeypatch.setattr(fetcher, "fetch_and_cache", lambda **kw: (SAMPLE_CSV, "sample"))
    charts = []
    real_bar_chart = st.bar_chart

    def record_chart(data, **kwargs):
        charts.append(data.copy())
        return real_bar_chart(data, **kwargs)

    monkeypatch.setattr(st, "bar_chart", record_chart)
    app = AppTest.from_file(str(SAMPLE_CSV.parents[1] / "app.py")).run()
    assert not app.exception
    assert app.selectbox[0].value == "Annual_mm"
    assert charts[0].name == "Mean_Annual_mm"
    annual_insights = [item.value for item in app.markdown]
    charts.clear()
    app.selectbox[0].set_value("Monsoon_mm").run()
    assert not app.exception
    expected = compute_district_summary(load_dataset(SAMPLE_CSV), metric="Monsoon_mm").set_index("District")["Mean_Monsoon_mm"]
    assert charts[0].equals(expected)
    assert any("Average Monsoon Rainfall" in item.value for item in app.subheader)
    assert [item.value for item in app.markdown] == annual_insights
