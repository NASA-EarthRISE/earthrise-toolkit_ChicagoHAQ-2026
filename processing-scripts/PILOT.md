# Chicago NO₂ viewer pilot

This worktree serves September 1–7, 2025 (UTC). The viewer converts hourly times to Chicago time, so the last evening has limited coverage. Monthly views summarize only the pilot week. Community statistics retain the original study data.

## Open the viewer

From the reconstruction worktree in PowerShell, use the existing environment if the server has stopped.

```powershell
$python = '..\ChicagoHAQ-data\env\Scripts\python.exe'
& $python -B -X utf8 manage.py runserver 127.0.0.1:8017 --noreload
```

Open [the daily map](http://127.0.0.1:8017/map/daily/). September 4 has good satellite coverage. External basemap tiles and JavaScript libraries require internet access.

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

Run in a fresh worktree of this branch, with a separate data directory. The commands use Python 3.12 and a local Earthdata Login entry for `urs.earthdata.nasa.gov` in the user's `_netrc` on Windows or `.netrc` on Unix. Review required NASA agreements in [Earthdata Login](https://urs.earthdata.nasa.gov/profile). Keep credentials outside this project.

```powershell
$data = '..\ChicagoHAQ-data'
python -m venv "$data\env"
$python = "$data\env\Scripts\python.exe"
& $python -m pip install -r processing-scripts/requirements-pilot.txt
& $python -B -X utf8 processing-scripts/fetch_clarity.py $data
& $python -B -X utf8 processing-scripts/fetch_earthdata.py $data tempo
& $python -B -X utf8 processing-scripts/fetch_earthdata.py $data merra2
& $python -B -X utf8 processing-scripts/build_pilot.py $data clarity
& $python -B -X utf8 processing-scripts/build_pilot.py $data tempo
& $python -B -X utf8 processing-scripts/aggregate_pilot.py $data
& $python -B -X utf8 processing-scripts/estimate_pilot.py $data
& $python -B -X utf8 processing-scripts/install_pilot.py $data
```

Stop on any error. Downloaders reuse existing raw files. The build commands regenerate intermediate and processed outputs in the chosen external data folder. The installer checks the layer files and refuses to overwrite any differing viewer file. Use a fresh target for a new release. The pilot builders and sidebar assume these seven dates. Longer periods need a separate build and enough training dates for each weekday and season.
