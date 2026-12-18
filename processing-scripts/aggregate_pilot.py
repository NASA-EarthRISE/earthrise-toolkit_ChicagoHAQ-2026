"""Assemble the regional wind data and run the existing aggregation in staging."""
import argparse
from pathlib import Path
import runpy

import pandas as pd
import xarray as xr

import processing_paths as paths


def aggregate(data):
    stage = data / "intermediate"
    wind = []
    for path in sorted((data / "raw" / "merra2").glob("*.nc4")):
        with xr.open_dataset(path) as source:
            wind.append(source[["U2M", "V2M", "U10M", "V10M"]].load())
    ds = xr.concat(wind, dim="time", join="exact", combine_attrs="drop_conflicts").sortby("time")
    expected = pd.date_range("2025-09-01 00:30", periods=168, freq="h")
    if not ds.indexes["time"].equals(expected) or ds.to_dataarray().isnull().any():
        raise ValueError("Expected all 168 hours of MERRA-2 winds")
    ds.to_netcdf(stage / "merra2_subset.nc")
    # Keep the pilot CSV and all generated data outside the dashboard.
    paths.DATA_DIR = stage
    paths.CLARITY_CSV = stage / "clarity.csv"
    paths.HOURLY_CSV = stage / paths.HOURLY_CSV.name
    runpy.run_path(str(Path(__file__).with_name("data-aggregation.py")), run_name="__main__")
    hourly = pd.read_csv(paths.HOURLY_CSV)
    usable = hourly.dropna(subset=["sfc_no2_mean","col_no2_mean","pbl_mean",
                                   "solar_zenith_mean","u10m_mean","v10m_mean"])
    print("Matched hourly records by UTC day")
    print(usable.groupby(usable.datetime.str[:10]).size())
    if usable.empty:
        raise ValueError("No coincident satellite and ground observations")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    aggregate(parser.parse_args().data.resolve())
