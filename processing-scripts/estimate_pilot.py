"""Smoke-test the seasonal model on one week. These estimates are for UI testing only."""
import argparse
from pathlib import Path
import runpy

import pandas as pd

import processing_paths as paths
from build_pilot import run


def test_estimates(data):
    # Only the four grid fields belong in the regridding input.
    stage = data / "intermediate"
    paths.DATA_DIR = stage
    paths.HOURLY_CSV = stage / paths.HOURLY_CSV.name
    paths.ESTIMATES_CSV = stage / paths.ESTIMATES_CSV.name
    paths.MODEL_VALUES_CSV = stage / paths.MODEL_VALUES_CSV.name
    runpy.run_path(str(Path(__file__).with_name("near-sfc-no2-estimation.py")), run_name="__main__")
    df = pd.read_csv(paths.ESTIMATES_CSV)
    print(df.groupby("split").size())
    keys = ["datetime", "latitude", "longitude"]
    if df.duplicated(keys).any() or df.no2_estimate.isna().any():
        raise ValueError("Invalid estimate rows")
    source = stage / "pilot-estimates.csv"
    df[keys+["no2_estimate"]].to_csv(source, index=False)
    run("Estimate", source, data / "processed" / "fused")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path)
    test_estimates(parser.parse_args().data.resolve())
