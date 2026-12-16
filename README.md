# open-data-dashboard

Interactive Karnataka district rainfall explorer built with Streamlit and pandas, featuring local caching, filters, charts, and plain-language insights.

## Features

- Filters by Karnataka district and year range (`2020–2024` in the bundled sample).
- Charts for average annual or monsoon rainfall by district (select the district comparison metric), monthly rainfall profile (`Jan–Dec`), and multi-year trends.
- Automatic plain-language insights (wettest/driest district, peak monsoon month, year-over-year change).
- Local TTL cache fetcher (`open-data-fetch`) with optional `data.gov.in` API refresh and automatic offline fallback.

## Data Source & License

- **Source:** India Meteorological Department (IMD) / Open Government Data Platform India (`data.gov.in`) Karnataka district rainfall records.
- **Dataset License:** Government Open Data License - India ([GODL](https://data.gov.in/sites/default/files/Gazette_Notification_OGDL.pdf)).
- **Bundled Data (`data/karnataka_rainfall_sample.csv`):** A compact representative offline dataset (8 Karnataka districts, 2020–2024) so the dashboard runs out of the box without API keys.

![open-data-dashboard demo](docs/demo.svg)

## Install

```bash
cd projects/open-data-dashboard
python -m venv .venv
# On Windows: .venv\Scripts\activate
# On macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
```

## Usage

Fetch/verify the local cache and launch Streamlit:

```bash
open-data-fetch
streamlit run app.py
```

To fetch live updates from `data.gov.in`, copy `.env.example` to `.env`, set `DATA_GOV_API_KEY` and `DATA_GOV_RESOURCE_ID`, then run `open-data-fetch --force`.

## Running tests

```bash
pytest -q
```

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and commit guidelines.

### Good first issues

1. Add a CSV download button (`st.download_button`) for the filtered table in `app.py`.
2. Add a drought/excess-rain anomaly indicator comparing each year against the district 5-year mean.
3. Add support for switching between `Annual_mm` and `Monsoon_mm` in the district comparison chart.

## Roadmap

- [ ] District choropleth map using GeoJSON boundaries
- [ ] Side-by-side multi-district comparison view
- [ ] Optional crop-yield / air-quality dataset switcher
