import pandas as pd

from processing_paths import COMMUNITY_STATS_DIR, FUSION_CSV

master_path = COMMUNITY_STATS_DIR / "community_no2_master.parquet"
output_path = COMMUNITY_STATS_DIR / "community_no2_master_with_fused.parquet"

master_df = pd.read_parquet(master_path)
fused_df = pd.read_csv(FUSION_CSV)

fused_df["date"] = pd.to_datetime(fused_df["date"])

fused_df = fused_df.rename(
    columns={
        "no2_estimate_mean": "NO2"
    }
)

fused_df["community"] = (
    fused_df["community"]
    .str.title()
)

fused_df["source"] = "Fused"

fused_df = fused_df[
    [
        "community",
        "date",
        "source",
        "NO2"
    ]
]

print(master_df.columns.tolist())

combined = pd.concat(
    [master_df, fused_df],
    ignore_index=True
)

combined.to_parquet(
    output_path,
    index=False
)

print(f"Saved: {output_path}")
