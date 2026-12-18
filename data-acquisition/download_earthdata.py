"""Get regional Earthdata netCDF subsets for the reconstruction, in UTC."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import netrc
import os
import threading
import time
from urllib.parse import urlsplit

import requests

CMR = "https://cmr.earthdata.nasa.gov/search/granules.json"
DAP = "https://opendap.earthdata.nasa.gov/collections/"
# TEMPO V04 grid, native centers start at 14.01 N and 167.99 W, spacing 0.02.
# Keep 41.55 to 42.09 N and 87.99 to 87.45 W. Check coordinates before use.
LAT, LON = "[1377:1404]", "[4000:4027]"
FIELDS = ("product/vertical_column_troposphere", "product/main_data_quality_flag",
          "support_data/eff_cloud_fraction", "support_data/pbl_height",
          "geolocation/solar_zenith_angle")
TEMPO = ["/time", "/latitude"+LAT, "/longitude"+LON] + [
    "/"+field+"[0]"+LAT+LON for field in FIELDS]
MERRA = ["/time","/lat[260:266]","/lon[145:150]"] + [
    f"/{v}[0:23][260:266][145:150]" for v in ("U2M","V2M","U10M","V10M")]
local = threading.local()


class Earthdata(requests.Session):
    def __init__(self):
        super().__init__()
        self.trust_env = False
        path = Path.home() / ("_netrc" if os.name == "nt" else ".netrc")
        try:
            self.login = netrc.netrc(str(path)).authenticators("urs.earthdata.nasa.gov")
        except (OSError, netrc.NetrcParseError):
            self.login = None
        if not self.login:
            raise SystemExit(f"Configure urs.earthdata.nasa.gov in {path} before downloading NASA data.")

    def rebuild_auth(self, request, response):
        request.headers.pop("Authorization", None)
        if request.url.startswith("https://urs.earthdata.nasa.gov/"):
            request.prepare_auth((self.login[0], self.login[2]))


def catalog(kind, start, end):
    tempo = kind == "tempo"
    params = dict(short_name="TEMPO_NO2_L3" if tempo else "M2T1NXSLV",
                  version="V04" if tempo else "5.12.4", page_size=1000,
                  temporal=f"{start}T00:00:00Z,{end}T23:59:59Z",
                  bounding_box="-88,41.55,-87.45,42.1")
    response = requests.get(CMR, params=params, timeout=60)
    response.raise_for_status()
    items = response.json()["feed"]["entry"]
    if not items or int(response.headers["CMR-Hits"]) != len(items):
        raise ValueError("Empty or truncated catalog. Use a smaller date range.")
    return sorted({next(link["href"] for link in item["links"] if link["href"].startswith(DAP))
                   for item in items if str(start) <= item["time_start"][:10] <= str(end)})


def fetch(url):
    if not hasattr(local, "http"):
        local.http = Earthdata()
    path = raw / urlsplit(url).path.split("/")[-1].split("%3A")[-1]
    if path.exists():
        return
    for attempt in range(4):
        try:
            r = local.http.get(url+".dap.nc4", params={"dap4.ce": ";".join(fields)},timeout=(25,100))
            if r.status_code in (401,403):
                raise PermissionError(f"{path.name}: Earthdata authorization failed ({r.status_code})")
            r.raise_for_status()
            if not r.content.startswith(b"\x89HDF"):
                raise ValueError(f"Expected NetCDF4 for {path.name}")
            tmp = path.with_suffix(".part")
            tmp.write_bytes(r.content)
            tmp.rename(path)
            print(path.name, len(r.content), flush=True)
            return
        except requests.RequestException as error:
            print(path.name, type(error).__name__, flush=True)
            if attempt == 3:
                raise RuntimeError(f"Download failed for {path.name}") from None
            time.sleep(3 * (attempt + 1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("kind", choices=["tempo","merra2"])
    parser.add_argument("--start", type=date.fromisoformat, default=date(2025,9,1))
    parser.add_argument("--days", type=int, default=7)
    args = parser.parse_args()
    fields = TEMPO if args.kind == "tempo" else MERRA
    raw = args.data / "raw" / args.kind
    raw.mkdir(parents=True, exist_ok=True)
    # Bound each catalog query so even a long study stays below CMR's page limit.
    urls = []
    for offset in range(0, args.days, 28):
        start = args.start + timedelta(days=offset)
        end = start + timedelta(days=min(args.days-offset, 28)-1)
        urls.extend(catalog(args.kind, start, end))
    print(len(urls), "files starting in range", flush=True)
    if not urls:
        raise ValueError("No matching granules")
    fetch(urls[0])
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(fetch, urls[1:]))
