# Government debt of the 193 UN member states

A static dashboard of general government gross debt, as a share of GDP and in US dollars, for every UN member state. Each country shows its latest available year.

- `index.html` is the page. It uses d3 v7 from jsDelivr.
- `data.json` has one row per country: `iso3`, `country`, `region`, `debt_pct_gdp`, `debt_usd_bn`, `year` and `source`.

## Sources

- IMF World Economic Outlook, DataMapper series `GGXWDG_NGDP` (debt, % of GDP) and `NGDPD` (GDP, current USD). The latest year up to 2025 is used.
- World Bank series `GC.DOD.TOTL.GD.ZS` (central government debt, % of GDP) for Somalia, which has no IMF value.
- Regions and country names follow the World Bank.

## Updating the data

The data is rebuilt by `scripts/build_data.py`, a Python project managed with [uv](https://docs.astral.sh/uv/) (Python 3.15).

```powershell
uv sync                                   # create .venv and install dependencies
uv run python scripts/build_data.py       # fetch IMF + World Bank data, rewrite data.json
uv run python scripts/build_data.py --out raw/new.json   # write elsewhere to compare first
```

If the IMF site refuses the download, open the two IMF API links listed at the top of the script in a browser, save them as `raw/GGXWDG_NGDP.json` and `raw/NGDPD.json`, and run with `--imf-dir raw`. After rebuilding, commit and push `data.json` and GitHub Pages updates the site.

Data retrieved on 8 December 2026. Cuba, North Korea, Monaco, Venezuela and Yemen have no data from either source.
