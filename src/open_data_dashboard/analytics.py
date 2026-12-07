"""Pandas analytics and plain-language insight generator for Karnataka rainfall."""

from pathlib import Path
import pandas as pd

MONTH_COLS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
REQUIRED_COLS = ["District", "Year", "Monsoon_mm", "Annual_mm", *MONTH_COLS]


def load_dataset(csv_path: Path) -> pd.DataFrame:
    if not csv_path.is_file():
        raise FileNotFoundError(f"Dataset not found: {csv_path}")
    df = pd.read_csv(csv_path)
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset missing required columns: {', '.join(missing)}")
    df["Year"] = df["Year"].astype(int)
    return df


def filter_dataset(
    df: pd.DataFrame,
    districts: list[str] | None = None,
    year_range: tuple[int, int] | None = None,
) -> pd.DataFrame:
    out = df.copy()
    if districts:
        out = out[out["District"].isin(districts)]
    if year_range:
        y0, y1 = year_range
        out = out[(out["Year"] >= y0) & (out["Year"] <= y1)]
    return out


def _spreadsheet_text(value: object) -> object:
    if not isinstance(value, str):
        return value
    stripped = value.lstrip()
    leading_space = value[: len(value) - len(stripped)]
    if stripped.startswith(("=", "+", "-", "@")) or any(
        char in leading_space for char in "\t\r\n"
    ):
        return "'" + value
    return value


def export_rainfall_csv(filtered: pd.DataFrame) -> bytes:
    """Export only rainfall fields, keeping district names literal in spreadsheets."""
    exported = filtered.loc[:, REQUIRED_COLS].copy()
    exported["District"] = exported["District"].map(_spreadsheet_text)
    return exported.to_csv(index=False, lineterminator="\r\n").encode("utf-8")


def compute_district_summary(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["District", "Mean_Annual_mm", "Min_Annual_mm", "Max_Annual_mm"])
    grouped = (
        df.groupby("District", as_index=False)["Annual_mm"]
        .agg(Mean_Annual_mm="mean", Min_Annual_mm="min", Max_Annual_mm="max")
        .sort_values("Mean_Annual_mm", ascending=False)
    )
    grouped["Mean_Annual_mm"] = grouped["Mean_Annual_mm"].round(1)
    return grouped


def compute_monthly_profile(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame({"Month": MONTH_COLS, "Mean_mm": [0.0] * len(MONTH_COLS)})
    means = df[MONTH_COLS].mean().round(1)
    return pd.DataFrame({"Month": MONTH_COLS, "Mean_mm": [float(means[m]) for m in MONTH_COLS]})


def generate_insights(df: pd.DataFrame) -> list[str]:
    """Produce plain-language summaries from filtered rainfall records."""
    if df.empty:
        return ["No records match the current filters."]

    summary = compute_district_summary(df)
    wettest = summary.iloc[0]
    driest = summary.iloc[-1]

    monthly = compute_monthly_profile(df)
    peak_row = monthly.loc[monthly["Mean_mm"].idxmax()]

    monsoon_share = (df["Monsoon_mm"].sum() / (df["Annual_mm"].sum() or 1.0)) * 100.0
    insights = [
        f"{wettest['District']} recorded the highest average annual rainfall ({wettest['Mean_Annual_mm']:.1f} mm).",
        f"{driest['District']} recorded the lowest average annual rainfall ({driest['Mean_Annual_mm']:.1f} mm).",
        f"Peak rainfall occurs in {peak_row['Month']} (avg {peak_row['Mean_mm']:.1f} mm), and SW Monsoon (Jun-Sep) accounts for {monsoon_share:.1f}% of annual rainfall.",
    ]

    years = sorted(df["Year"].unique())
    if len(years) >= 2:
        prev_y, last_y = years[-2], years[-1]
        prev_avg = df[df["Year"] == prev_y]["Annual_mm"].mean()
        last_avg = df[df["Year"] == last_y]["Annual_mm"].mean()
        diff_pct = ((last_avg - prev_avg) / (prev_avg or 1.0)) * 100.0
        direction = "higher" if diff_pct >= 0 else "lower"
        insights.append(f"Average rainfall in {last_y} ({last_avg:.1f} mm) was {abs(diff_pct):.1f}% {direction} than {prev_y} ({prev_avg:.1f} mm).")

    return insights
