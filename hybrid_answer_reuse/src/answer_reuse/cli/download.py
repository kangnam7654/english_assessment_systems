"""Download a public dataset, verify its checksum and unpack what the prepare step needs."""

import argparse
import hashlib
import shutil
import urllib.request
from pathlib import Path

from answer_reuse.data.sources import SOURCES
from answer_reuse.paths import data_dir

ELL_FILES = ("Posts.xml", "PostLinks.xml")


def sha256_of(path: Path) -> str:
    """Hash a file in chunks.

    Args:
        path: File to hash.

    Returns:
        Hex SHA-256 digest.
    """
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    """Fetch the file if missing, check it, and extract ELL XML files.

    Args:
        argv: Command-line arguments; ``None`` reads ``sys.argv``.

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=sorted(SOURCES), default="clinc150")
    parser.add_argument("--data-dir", type=Path, default=data_dir())
    args = parser.parse_args(argv)

    source = SOURCES[args.dataset]
    raw = args.data_dir / source.name / "raw"
    target = raw / source.filename
    raw.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        print(f"Downloading {source.url} ({source.size_note}, {source.license})")
        partial = target.with_name(target.name + ".partial")
        with urllib.request.urlopen(source.url) as response, partial.open("wb") as handle:
            shutil.copyfileobj(response, handle)
        partial.rename(target)
    actual = sha256_of(target)
    if actual != source.sha256:
        print(f"Checksum mismatch for {target}: expected {source.sha256}, got {actual}")
        return 1

    if source.name == "ell":
        import py7zr

        unpacked = raw / "ell"
        missing = [name for name in ELL_FILES if not (unpacked / name).exists()]
        if missing:
            with py7zr.SevenZipFile(target) as archive:
                archive.extract(path=unpacked, targets=missing)
    print(f"{source.name}: {target} (sha256 ok)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
