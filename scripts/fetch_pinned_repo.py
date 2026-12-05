"""B-073: fetch the pinned repository at its commit SHA into a git-ignored folder (ADR-036, decision 2).

Usage: python scripts/fetch_pinned_repo.py [dest]      (default benchmarks/recordings/snapshot)
"""
import io
import json
import sys
import tarfile
import urllib.request
from pathlib import Path

PIN = Path(__file__).resolve().parent.parent / "benchmarks" / "recordings" / "PINNED.json"


def download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as resp:
        return resp.read()


def fetch(dest: Path, fetcher=download) -> Path:
    pin = json.loads(PIN.read_text())
    data = fetcher(f"https://codeload.github.com/{pin['repo']}/tar.gz/{pin['sha']}")
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        tar.extractall(dest, filter="data")
    return dest


if __name__ == "__main__":
    print(fetch(Path(sys.argv[1] if len(sys.argv) > 1 else PIN.parent / "snapshot")))
