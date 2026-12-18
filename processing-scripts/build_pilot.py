"""Build the September 1-7 UTC pilot from downloaded files in a separate directory."""
import argparse
from pathlib import Path
import json
import runpy
import subprocess
import sys

import pandas as pd

from processing_paths import COMMUNITY_AREAS, COMMUNITY_STATS_DIR

DAYS = [f"2025-09-{day:02}" for day in range(1, 8)]


def run(name, source, target):
    script = Path(__file__).with_name(f"Unified {name} Processing.py")
    subprocess.run([sys.executable, "-B", "-X", "utf8", script, "--input", source,
                    "--communities", COMMUNITY_AREAS, "--output", target], check=True)


def ground(raw, staging, target):
    source = staging / "observations.geojson"
    frames = []
    with source.open("w", encoding="utf-8") as stream:
        stream.write('{"type":"FeatureCollection","features":[')
        first = True
        for day in DAYS:
            rows = json.loads((raw / f"{day}.json").read_bytes())
            frames.append(pd.DataFrame(rows))
            for r in rows:
                if not r.get("no2concindividual_value") or not r.get("sensor_name"):
                    continue
                props = {key: r[key] for key in ("datasourceid","sensor_name","time")}
                for field in ("latitude","longitude","no2concindividual_value"):
                    props[field] = float(r[field])
                if not first:
                    stream.write(",\n")
                first = False
                feature = {"type": "Feature", "properties": props, "geometry": {
                    "type":"Point", "coordinates":[props["longitude"],props["latitude"]]}}
                stream.write(json.dumps(feature, allow_nan=False, separators=(",",":")))
        stream.write("]}")
    df = pd.concat(frames, ignore_index=True)
    print(len(df), "raw observations from", df.sensor_name.nunique(), "sensor names", flush=True)
    df["time"] = pd.to_datetime(df.time, format="ISO8601").dt.strftime("%m/%d/%Y %I:%M:%S %p")
    cols = ["datasourceid","sensor_name","latitude","longitude","time","no2concindividual_value"]
    df[cols].rename(columns={"no2concindividual_value":"no2ConcIndividual.value"}).to_csv(
        staging / "clarity.csv", index=False)
    run("Open Air Chicago", source, target)


def satellite(raw, staging, target):
    paths = sorted(raw.glob("*.nc"))
    if len(paths) != 104:
        raise ValueError(f"Pilot expects 104 scans, found {len(paths)}")
    processor = runpy.run_path(str(Path(__file__).with_name("Unified TEMPO Processing.py")))
    selected = processor["read_scans"](raw)
    if (selected.sizes != {"time":104,"latitude":28,"longitude":28}
            or set(selected.time.dt.strftime("%Y-%m-%d").values) != set(DAYS)
            or abs(float(selected.latitude[0])-41.55)>0.001
            or abs(float(selected.longitude[0])+87.99)>0.001):
        raise ValueError("Unexpected satellite times or grid")
    selected[["vertical_column_troposphere"]].to_netcdf(staging / "tempo.nc")
    selected[["solar_zenith_angle","pbl_height"]].to_netcdf(staging / "tempo_addVar.nc")
    processor["write_maps"](selected, COMMUNITY_AREAS, target, 0.01)


def compare(target, kind, staging):
    ground_data = kind == "clarity"
    prefix = "daily_community_" if ground_data else "day_community_"
    field = "avg_no2" if ground_data else "vertical_column_troposphere"
    source = "Ground" if ground_data else "TEMPO"
    records = []
    for file in sorted(target.glob(prefix+"*.geojson")):
        features = json.loads(file.read_bytes())["features"]
        if len(features) != 77:
            raise ValueError(file)
        for feature in features:
            if feature["geometry"]["type"] not in {"Polygon","MultiPolygon"}:
                raise ValueError(file)
            p = feature["properties"]
            if p.get(field) is not None:
                records.append((file.stem[-10:],p["community"],float(p[field])))
    calc = pd.DataFrame(records,columns=["date","community","reconstructed"])
    ref = pd.read_parquet(COMMUNITY_STATS_DIR / "community_no2_master.parquet")
    ref["date"] = ref.date.dt.strftime("%Y-%m-%d")
    ref = ref.loc[(ref.source==source)&ref.date.isin(DAYS),["date","community","NO2"]]
    for table in (ref, calc):
        table["community"] = table.community.str.replace("'", "", regex=False).str.title()
    result = calc.merge(ref, how="outer", on=["date","community"], validate="1:1",indicator=True)
    result["difference"] = result.reconstructed - result.NO2
    result.to_csv(staging / f"{kind}_comparison.csv", index=False)
    print(result._merge.value_counts())
    print(result.groupby("date")[["reconstructed","NO2","difference"]].agg(["count","mean"]))
    print("Mean absolute difference",result.difference.abs().mean())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path)
    parser.add_argument("kind", choices=["clarity","tempo"])
    args = parser.parse_args()
    staging = args.data / "intermediate"
    staging.mkdir(parents=True,exist_ok=True)
    target = args.data / "processed" / args.kind
    build = ground if args.kind=="clarity" else satellite
    build(args.data / "raw" / args.kind, staging, target)
    compare(target,args.kind,staging)
