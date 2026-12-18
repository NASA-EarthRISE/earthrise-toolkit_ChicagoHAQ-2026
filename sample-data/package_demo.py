"""Package validated viewer products only. Run after installing the pilot in a test checkout."""
import argparse
import hashlib
import io
from pathlib import Path
import tarfile


def build(source, output):
    files = [source / folder / path.name
             for folder in ("clarity", "tempo", "fused")
             for path in sorted((source / folder).iterdir())
             if path.suffix in {".geojson", ".csv", ".json"}
             and path.name not in {"metadata.json", "estimate_hourly_regrid.csv"}]
    if len(files) != 67:
        raise ValueError(f"Expected 67 processed viewer files, found {len(files)}")
    with tarfile.open(output, "x:xz", preset=6, format=tarfile.USTAR_FORMAT) as archive:
        for path in files:
            if path.is_symlink() or not path.is_file():
                raise ValueError(path)
            # Avoid storing timestamps, local user names, and OS-specific newlines.
            content = path.read_bytes().replace(b"\r\n", b"\n")
            info = tarfile.TarInfo(path.relative_to(source).as_posix())
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    print(output.name, output.stat().st_size, digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("processed", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    build(options.processed, options.output)
