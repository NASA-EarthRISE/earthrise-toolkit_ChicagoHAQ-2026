"""Shared paths for processing scripts, independent of the working directory."""

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "Data"
COMMUNITY_STATS_DIR = REPO_ROOT / "dashboard" / "data" / "community_statistics"
COMMUNITY_AREAS = (
    REPO_ROOT / "dashboard" / "static" / "dashboard" / "layers" / "ChicagoCommunityAreas.geojson"
)

CLARITY_CSV = DATA_DIR / "Open_Air_Chicago_Individual_Measurements_20260615.csv"
HOURLY_CSV = DATA_DIR / "fulldat-hourly-timeseries.csv"
MODEL_VALUES_CSV = DATA_DIR / "seasonal-weekday-model-values.csv"
ESTIMATES_CSV = DATA_DIR / "seasonal-dayofweek-no2-estimates.csv"
FUSION_CSV = DATA_DIR / "fusion_by_community.csv"
