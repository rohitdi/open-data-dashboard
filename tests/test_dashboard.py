"""Tests for open-data-dashboard."""

from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from open_data_dashboard.analytics import (
    REQUIRED_COLS,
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


def test_download_csv_matches_dashboard_filters():
    app_path = SAMPLE_CSV.parent.parent / "app.py"
    # Use the bundled data without writing to the dashboard's cache.
    with (
        patch("open_data_dashboard.fetcher.fetch_and_cache", return_value=(SAMPLE_CSV, "sample")),
        patch("streamlit.download_button", wraps=st.download_button) as download,
    ):
        app = AppTest.from_file(str(app_path)).run()
        assert not app.exception
        app.multiselect[0].set_value(["Ballari"])
        app.slider[0].set_value((2022, 2023))
        download.reset_mock()
        app.run()
        assert not app.exception

    download.assert_called_once()
    options = download.call_args.kwargs
    assert options["file_name"] == "karnataka_rainfall_filtered.csv"
    assert options["mime"] == "text/csv"
    sample = load_dataset(SAMPLE_CSV)
    expected = sample.loc[
        (sample["District"] == "Ballari") & sample["Year"].isin([2022, 2023]),
        REQUIRED_COLS,
    ].reset_index(drop=True)
    exported = pd.read_csv(BytesIO(options["data"]))
    pd.testing.assert_frame_equal(exported, expected)


def test_download_exports_canonical_columns_and_literal_district_names(tmp_path: Path):
    labels = [
        "Ballari",
        "North-West District",
        "= Hill District",
        "+ North District",
        "- West District",
        "@ River District",
        "  + Foothills District",
        " \tHighlands District",
        "\rValley District",
        "\nCoastal District",
    ]
    sample = load_dataset(SAMPLE_CSV).head(len(labels)).copy()
    sample["District"] = labels
    sample["Jan"] = -1.5
    sample["FeedMetadata"] = "Not a rainfall column"
    source = tmp_path / "feed.csv"
    sample.to_csv(source, index=False, lineterminator="\r\n")

    with (
        patch("open_data_dashboard.fetcher.fetch_and_cache", return_value=(source, "sample")),
        patch("streamlit.download_button", wraps=st.download_button) as download,
    ):
        app = AppTest.from_file(str(SAMPLE_CSV.parent.parent / "app.py")).run()
        assert not app.exception

    exported = pd.read_csv(BytesIO(download.call_args.kwargs["data"]))
    expected = sample.loc[:, REQUIRED_COLS].copy()
    expected["District"] = [*labels[:2], *("'" + name for name in labels[2:])]
    pd.testing.assert_frame_equal(exported, expected)
