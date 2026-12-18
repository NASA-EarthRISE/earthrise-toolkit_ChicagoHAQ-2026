"""Package validated viewer products only. Run after installing the pilot in a test checkout."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile


def build(source, output):
    # Keep unrelated exports, local configuration and intermediate files private.
    names = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
    hashes = {}
    manifest = output.with_name("manifest.json")
    if manifest.exists():
        raise FileExistsError(f"Use a new output directory: {manifest}")
    with tarfile.open(output, "x:xz", preset=6, format=tarfile.USTAR_FORMAT) as archive:
        for name in names:
            path = source / name
            if not path.resolve().is_relative_to(source.resolve()) or path.is_symlink() or not path.is_file():
                raise ValueError(path)
            # Avoid storing timestamps, local user names, and OS-specific newlines.
            content = path.read_bytes().replace(b"\r\n", b"\n")
            hashes[name] = hashlib.sha256(content).hexdigest()
            info = tarfile.TarInfo(name)
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
    with manifest.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(hashes, stream, indent=2)
        stream.write("\n")
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    print(output.name, output.stat().st_size, digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("processed", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    build(options.processed, options.output)
