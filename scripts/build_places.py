"""Builds data/places.json (near-me, slice N1) from three GeoNames files saved on this machine: US.txt (US postal codes), cities1000.txt (places of over 1,000 people). GeoNames data is CC BY 4.0 (https://www.geonames.org/). Usage: uv run python scripts/build_places.py <US.txt> <cities1000.txt> (run from the repository root)."""

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "places.json"
ABOUT = "Places for the near-me search (apps/nearme/places.py): US ZIP codes and cities, Israeli cities, with a point each rounded to 2 decimals (about 1 km, city level on purpose). Built by scripts/build_places.py from GeoNames (https://www.geonames.org/, CC BY 4.0). A visitor's own position is never looked up here or kept."


def hebrew(text):
    return any("֐" <= ch <= "׿" for ch in text)


def build(zip_file, cities_file):
    zips, us, il = {}, [], []
    for line in Path(zip_file).read_text(encoding="utf-8").splitlines():
        row = line.split("\t")
        if row[0] == "US" and row[1] and row[9] and row[10]:
            zips[row[1]] = [round(float(row[9]), 2), round(float(row[10]), 2), row[2], row[4]]
    for line in Path(cities_file).read_text(encoding="utf-8").splitlines():
        row = line.split("\t")
        if row[8] not in ("US", "IL"):
            continue
        lat, lng, pop = round(float(row[4]), 2), round(float(row[5]), 2), int(row[14] or 0)
        if row[8] == "US":
            names = sorted({row[1], row[2]})
            us.append([names, row[10], lat, lng, pop])
        else:
            alts = sorted({a for a in row[3].split(",") if hebrew(a)})
            il.append([sorted({row[1], row[2]}), alts, lat, lng, pop])
    return {
        "_about": ABOUT,
        "US": {"zips": zips, "cities": sorted(us, key=lambda c: -c[4])},
        "IL": {"cities": sorted(il, key=lambda c: -c[4])},
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    data = build(sys.argv[1], sys.argv[2])
    OUT.write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
    )
    print(
        f"{len(data['US']['zips'])} ZIPs, {len(data['US']['cities'])} US cities, {len(data['IL']['cities'])} Israeli cities -> {OUT}"
    )
