# Chicago NO₂ viewer pilot

To run the [bundled demo](../README.md#run-the-map-demo), install the viewer dependencies and run `python manage.py load_demo_data`. The instructions below are for rebuilding the data from original sources.

The demo covers September 1–7, 2025 (UTC). The viewer converts hourly times to Chicago time, so the last evening has limited coverage. Monthly views summarize the pilot week. Community statistics retain the original study data.

## Source data

- [City of Chicago individual observations](https://data.cityofchicago.org/Health-Human-Services/Open-Air-Chicago-Individual-Measurements/xfya-dxtq) supplied 157,683 readings from 271 sensor names. Files retain the original API rows. The processor uses calibrated NO₂ in ppb.
- [TEMPO NO₂ L3 V04](https://doi.org/10.5067/IS-40e/TEMPO/NO2_L3.004) supplied 104 scans starting in the week. NASA OPeNDAP provided 28 × 28 pixels per scan. Centers span 41.55–42.09° N and 87.99–87.45° W. The processor retains quality flag zero and cloud fraction below 0.1. Satellite columns use molecules/cm². Community means sample the native 0.02° grid at 0.01° spacing by nearest neighbor to include smaller neighborhoods. This adds no spatial detail to the instrument measurements.
- [MERRA-2 M2T1NXSLV](https://doi.org/10.5067/VJAFPLI1CSIV) supplied 168 hourly fields each for U2M, V2M, U10M and V10M. The subset extends beyond the TEMPO grid for wind interpolation.

## Limitations and checks

The supplied seasonal regression ran on a single week as a software test. It fits separate weekday models and the map includes both training and test rows. Each weekday has at most one day of observations. **Do not use these estimates for scientific conclusions.** September 3 had only four usable TEMPO observations in the subset and no coincident sensor cells. No surface estimates were generated for that date.

The files under `intermediate` include 7,014 matched hourly cell records with all predictors, and two comparisons with the original community Parquet. Names were normalized for case and apostrophes. The `difference` column is reconstructed minus archived.

| Comparison | Shared community-date pairs | Mean absolute difference |
|---|---:|---:|
| Ground | 532 | 0.039 ppb |
| TEMPO | 130 | 1.51 × 10¹⁴ molecules/cm² |

There are 332 additional TEMPO community-date pairs without archive counterparts. The original processing history and filtering differences have not been fully established. Keep the original statistics and the reconstructed pilot separate.

## Rebuild the pilot

Use a fresh external data directory and a separate Python 3.12 environment. Set up a local Earthdata Login entry for `urs.earthdata.nasa.gov` in your home directory's `_netrc` on Windows or `.netrc` on Unix. Review the applicable NASA agreements in [Earthdata Login](https://urs.earthdata.nasa.gov/profile). Keep credentials outside this project.

Run these commands from the project root in PowerShell. Stop on any error. Completed days and scans are reused if you retry the download. The build steps regenerate the external intermediate and processed folders. They assume this specific pilot week and grid, even though the downloader supports other dates.

```powershell
$data = '..\ChicagoHAQ-rebuild'
python -m venv "$data\env"
$python = "$data\env\Scripts\python.exe"
& $python -m pip install -r requirements-processing.txt
& $python manage.py download_data --start 2025-09-01 --end 2025-09-07 --output $data
& $python -B -X utf8 processing-scripts/build_pilot.py $data clarity
& $python -B -X utf8 processing-scripts/build_pilot.py $data tempo
& $python -B -X utf8 processing-scripts/aggregate_pilot.py $data
& $python -B -X utf8 processing-scripts/estimate_pilot.py $data
& $python -B -X utf8 processing-scripts/install_pilot.py $data --validate-only
```

The last command builds the monthly sensor summary and checks the processed layers. Review the two comparison CSV files in `intermediate/`. Running the installer without `--validate-only` copies the pilot into the regular map folders and can take priority over the bundled week. Use a separate test checkout for that operation.

To package a reviewed release, run `python sample-data/package_demo.py ../ChicagoHAQ-rebuild/processed ../ChicagoHAQ-rebuild/demo.tar.xz`. The output folder must have room for a new archive and a new `manifest.json`. Only paths listed in `sample-data/manifest.json` are packaged. Review both files and the archive digest before replacing the bundled files and updating the checksum in `dashboard/management/commands/load_demo_data.py`. Keep the source credits, dates and limitations in sync. Run `python manage.py test dashboard.test_demo` to check the installed data and routes.
