"""Download one UTC day at a time, preserving original Chicago API records."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import json
import time

import requests

API = 'https://data.cityofchicago.org/resource/xfya-dxtq.json'
LIMIT = 50000


def download(day):
    path = raw / f'{day}.json'
    if path.exists():
        return
    tomorrow = day + timedelta(days=1)
    where = f"time >= '{day}T00:00:00' AND time < '{tomorrow}T00:00:00'"
    for attempt in range(3):
        try:
            response = requests.get(API, params={'$where': where, '$limit': LIMIT}, timeout=(15, 150))
            response.raise_for_status()
            rows = response.json()
            if not 0 < len(rows) < LIMIT or any(r['time'][:10] != str(day) for r in rows):
                raise ValueError(f'{day}: empty, unexpected or truncated results ({len(rows)})')
            if len(set(r['record_id'] for r in rows)) != len(rows):
                raise ValueError(f'{day}: duplicate readings')
            path.with_suffix('.part').write_bytes(response.content)
            path.with_suffix('.part').rename(path)
            print(day, len(rows), 'observations', flush=True)
            return
        except requests.RequestException as e:
            print(day, str(e)[:180], flush=True)
            if attempt == 2:
                raise
            time.sleep(5 * (attempt+1))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('--start', type=date.fromisoformat, default=date(2025,9,1))
    parser.add_argument('--days', type=int, default=7)
    args = parser.parse_args()
    raw = args.data / 'raw' / 'clarity'
    raw.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(download, [args.start + timedelta(days=i) for i in range(args.days)]))
