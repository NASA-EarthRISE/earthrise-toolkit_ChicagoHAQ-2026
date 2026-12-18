"""Validate the pilot and copy its viewer products without overwriting other files."""
import argparse
import csv
import filecmp
import json
from pathlib import Path
import shutil

import pandas as pd

from build_pilot import DAYS
from processing_paths import REPO_ROOT


def sensor_summary(data):
    # The viewer requests a monthly sensor layer. This pilot covers one week.
    rows = pd.read_csv(data / 'intermediate' / 'clarity.csv')
    stats = rows.groupby('sensor_name').agg(
        latitude=('latitude', 'first'), longitude=('longitude','first'),
        avg_no2=('no2ConcIndividual.value','mean'), count=('no2ConcIndividual.value','count'))
    features = [
        {"type":"Feature", "geometry":{"type":"Point","coordinates":[r.longitude,r.latitude]},
         "properties":{"sensor_name":r.Index, "avg_no2":r.avg_no2, "count":r.count}}
        for r in stats.itertuples() if r.count]
    path = data / 'processed' / 'clarity' / 'monthly_sensor_2025-09.geojson'
    path.write_text(json.dumps({"type":"FeatureCollection","features":features},allow_nan=False),
                    encoding='utf-8')


def validate(folder):
    kind = folder.name
    dates_file = 'TEMPOdates.json' if kind=='tempo' else 'dates.json'
    dates = json.loads((folder / dates_file).read_bytes())
    if kind=='fused':
        dates = dates['dates']
    if not dates or not set(dates).issubset(DAYS) or (kind!='fused' and dates!=DAYS):
        raise ValueError(f"Unexpected dates for {kind}")
    if kind=='tempo' and json.loads((folder/'TEMPOdaily_dates.json').read_bytes())!=dates:
        raise ValueError("Mismatched TEMPO indexes")
    if kind=='fused':
        with (folder/'fused_hourly_by_community.csv').open(encoding='utf-8') as f:
            if {r['datetime'][:10] for r in csv.DictReader(f)}!=set(dates):
                raise ValueError("Missing estimate communities")
    patterns = {'clarity':['','daily_sensor_','daily_community_'],
                'tempo':['','day_','day_community_'], 'fused':['','day_']}
    months = {'clarity':['monthly_sensor_', 'monthly_community_'],
              'tempo':['month_', 'monthly_community_'], 'fused':['month_']}
    for prefix in months[kind]:
        if not (folder/f'{prefix}2025-09.geojson').exists():
            raise ValueError(f'Missing {prefix} file in {folder}')
    for day in dates:
        for prefix in patterns[kind]:
            path = folder / f'{prefix}{day}.geojson'
            if not path.is_file():
                raise FileNotFoundError(path)
    for path in folder.glob("*.geojson"):
        features = json.loads(path.read_bytes())["features"]
        if not features:
            raise ValueError(f'Empty layer {path}')
        hourly = path.stem in dates
        key = {"clarity":"no2concindividual_value" if hourly else "avg_no2",
               "tempo":"vertical_column_troposphere","fused":"no2_estimate"}[kind]
        for feature in features:
            props = feature["properties"]
            if key not in props or not feature["geometry"]:
                raise ValueError(f'Incomplete feature {path}')
            if hourly and (props.get("time") or props.get("datetime",""))[:10] != path.stem:
                raise ValueError(f'Unexpected timestamp in {path}')


def install(data, validate_only=False):
    sensor_summary(data)
    files = {}
    root = REPO_ROOT / "dashboard" / "data"
    # Only install published map products, even if the source contains other files.
    products = json.loads((REPO_ROOT / "sample-data" / "manifest.json").read_text(encoding="utf-8"))
    processed = data / "processed"
    for name in products:
        src = processed / name
        dest = root / name
        if (src.is_symlink() or not src.is_file() or not src.resolve().is_relative_to(processed.resolve())
                or not dest.resolve().is_relative_to(root.resolve())):
            raise ValueError(f"Unexpected pilot file: {name}")
        files[dest] = src
    for kind in ("clarity", "tempo", "fused"):
        validate(processed / kind)
    files[root / "dates.json"] = data / "processed" / "clarity" / "dates.json"
    if validate_only:
        print(f"Validated {len(files)-1} map files under {data / 'processed'}")
        return
    for dest, src in files.items():
        if dest.exists() and not filecmp.cmp(src, dest, shallow=False):
            raise FileExistsError(f"Refusing to replace {dest}")
    for dest, src in files.items():
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            with src.open('rb') as reader, dest.open('xb') as writer:
                shutil.copyfileobj(reader, writer)
    (root / ".pilot").touch(exist_ok=True)
    print(f"Verified {len(files)} viewer products under {root}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path)
    parser.add_argument("--validate-only", action="store_true",
                        help="Prepare and validate the external files without installing them")
    args = parser.parse_args()
    install(args.data.resolve(), args.validate_only)
