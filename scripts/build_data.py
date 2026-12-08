"""Rebuild data.json: government debt for the 193 UN member states.

Sources
  IMF World Economic Outlook (DataMapper): GGXWDG_NGDP (gross debt, % of GDP)
  and NGDPD (GDP, current USD bn). The latest year up to --max-year is used,
  since later WEO years are projections.
  World Bank GC.DOD.TOTL.GD.ZS (central government debt, % of GDP) for members
  with no IMF value, plus World Bank country names and regions.

Usage
  uv run python scripts/build_data.py                  # fetch everything, write data.json
  uv run python scripts/build_data.py --out raw/new.json
  uv run python scripts/build_data.py --imf-dir raw    # read IMF JSON saved from a browser

The IMF site sometimes refuses scripted downloads. If it does, open these in a
browser, save each page as JSON into the --imf-dir folder, and run again:
  https://www.imf.org/external/datamapper/api/v1/GGXWDG_NGDP  -> GGXWDG_NGDP.json
  https://www.imf.org/external/datamapper/api/v1/NGDPD        -> NGDPD.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

import requests

IMF_URL = "https://www.imf.org/external/datamapper/api/v1/{series}"
WB_DEBT_URL = "https://api.worldbank.org/v2/country/all/indicator/GC.DOD.TOTL.GD.ZS?format=json&mrnev=1&per_page=400"
WB_COUNTRIES_URL = "https://api.worldbank.org/v2/country?format=json&per_page=400"
HEADERS = {"User-Agent": "government-debt-dashboard/0.1 (+https://github.com/asptejarta/government-debt-dashboard)"}
IMF_SERIES = ("GGXWDG_NGDP", "NGDPD")

UN_MEMBERS = """
AFG ALB DZA AND AGO ATG ARG ARM AUS AUT AZE BHS BHR BGD BRB BLR BEL BLZ BEN BTN BOL BIH BWA BRA BRN BGR BFA BDI
CPV KHM CMR CAN CAF TCD CHL CHN COL COM COG COD CRI CIV HRV CUB CYP CZE PRK DNK DJI DMA DOM ECU EGY SLV GNQ ERI
EST SWZ ETH FJI FIN FRA GAB GMB GEO DEU GHA GRC GRD GTM GIN GNB GUY HTI HND HUN ISL IND IDN IRN IRQ IRL ISR ITA
JAM JPN JOR KAZ KEN KIR KWT KGZ LAO LVA LBN LSO LBR LBY LIE LTU LUX MDG MWI MYS MDV MLI MLT MHL MRT MUS MEX FSM
MCO MNG MNE MAR MOZ MMR NAM NRU NPL NLD NZL NIC NER NGA MKD NOR OMN PAK PLW PAN PNG PRY PER PHL POL PRT QAT KOR
MDA ROU RUS RWA KNA LCA VCT WSM SMR STP SAU SEN SRB SYC SLE SGP SVK SVN SLB SOM ZAF SSD ESP LKA SDN SUR SWE CHE
SYR TJK THA TLS TGO TON TTO TUN TUR TKM TUV UGA UKR ARE GBR TZA USA URY UZB VUT VEN VNM YEM ZMB ZWE
""".split()

NAME_FIXES = {"NRU": "Nauru"}


def get_json(url: str):
    r = requests.get(url, headers=HEADERS, timeout=60)
    r.raise_for_status()
    return r.json()


def load_imf(series: str, imf_dir: Path | None) -> dict[str, dict[str, float]]:
    """Return {iso3: {year: value}} for one IMF DataMapper series."""
    if imf_dir is not None:
        path = imf_dir / f"{series}.json"
        if not path.exists():
            sys.exit(f"Missing {path}. Save {IMF_URL.format(series=series)} there from a browser.")
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    else:
        try:
            data = get_json(IMF_URL.format(series=series))
        except (requests.RequestException, ValueError) as e:
            sys.exit(
                f"The IMF refused or failed the download of {series} ({e}).\n"
                f"Open {IMF_URL.format(series=series)} in a browser, save it as raw/{series}.json, "
                "do the same for the other IMF series, and rerun with --imf-dir raw."
            )
    try:
        return data["values"][series]
    except (KeyError, TypeError):
        sys.exit(f"Unexpected IMF JSON layout for {series}: expected values.{series}.")


def latest(series: dict[str, float], max_year: int) -> tuple[int, float] | None:
    years = [int(y) for y, v in series.items() if v is not None and int(y) <= max_year]
    if not years:
        return None
    y = max(years)
    return y, float(series[str(y)])


def build(imf_dir: Path | None, max_year: int) -> list[dict]:
    assert len(UN_MEMBERS) == 193 and len(set(UN_MEMBERS)) == 193

    debt = load_imf("GGXWDG_NGDP", imf_dir)
    gdp = load_imf("NGDPD", imf_dir)

    countries = get_json(WB_COUNTRIES_URL)[1]
    meta = {c["id"]: (c["name"], c["region"]["value"].strip()) for c in countries}
    wb_rows = get_json(WB_DEBT_URL)[1] or []
    wb = {r["countryiso3code"]: (r["value"], int(r["date"])) for r in wb_rows if r["value"] is not None}

    rows = []
    for iso in UN_MEMBERS:
        name, region = meta.get(iso, (iso, ""))
        row = {
            "iso3": iso,
            "country": NAME_FIXES.get(iso, name),
            "region": region,
            "debt_pct_gdp": None,
            "debt_usd_bn": None,
            "year": None,
            "source": "No data",
        }
        hit = latest(debt.get(iso, {}), max_year)
        if hit:
            year, pct = hit
            row.update(debt_pct_gdp=pct, year=year, source="IMF WEO (general government)")
            g = gdp.get(iso, {}).get(str(year))
            # USD amounts only for the current year, so totals compare like with like.
            if year == max_year and g is not None:
                row["debt_usd_bn"] = round(pct * float(g) / 100, 1)
        elif iso in wb:
            pct, year = wb[iso]
            row.update(debt_pct_gdp=round(pct, 1), year=year, source="World Bank (central government)")
        rows.append(row)
    return rows


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", type=Path, default=Path("data.json"), help="output file (default: data.json)")
    p.add_argument("--imf-dir", type=Path, help="read GGXWDG_NGDP.json and NGDPD.json from this folder instead of the IMF API")
    p.add_argument("--max-year", type=int, default=2025, help="latest year to use; later IMF years are projections (default: 2025)")
    args = p.parse_args()

    rows = build(args.imf_dir, args.max_year)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    vals = [r["debt_pct_gdp"] for r in rows if r["debt_pct_gdp"] is not None]
    old = [f'{r["country"]} ({r["year"]})' for r in rows if r["year"] and r["year"] < args.max_year]
    print(f"Wrote {args.out}: {len(rows)} countries, {len(vals)} with data, median {statistics.median(vals):.1f}% of GDP")
    print("Total debt in USD: $%.1fT" % (sum(r["debt_usd_bn"] or 0 for r in rows) / 1000))
    print("Older than %d: %s" % (args.max_year, ", ".join(old) or "none"))
    print("No data: " + (", ".join(r["country"] for r in rows if r["debt_pct_gdp"] is None) or "none"))


if __name__ == "__main__":
    main()
