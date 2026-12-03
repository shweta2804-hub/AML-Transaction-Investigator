"""Download IBM AML-Data HI-Small subset from Kaggle API (no auth required)."""
import json
import os
import urllib.request
import hashlib
from datetime import datetime, timezone

DATASET = "ealtman2019/ibm-transactions-for-anti-money-laundering-aml"
BASE_URL = f"https://www.kaggle.com/api/v1/datasets/list/{DATASET}"
RAW_DIR = os.path.join("data", "raw", "aml_data")
SOURCES_PATH = os.path.join("data", "SOURCES.md")

HI_SMALL_FILES = ["HI-Small_Trans.csv", "HI-Small_accounts.csv", "HI-Small_Patterns.txt"]


def list_files():
    """Fetch file listing from Kaggle API."""
    req = urllib.request.Request(BASE_URL)
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    files = {}
    for f in data["datasetFiles"]:
        name = f["name"]
        if name in HI_SMALL_FILES:
            files[name] = {
                "size_bytes": f["totalBytes"],
                "size_mb": round(f["totalBytes"] / (1024 * 1024), 2),
            }
    return files


def download_file(name, size_mb):
    """Download a single file from Kaggle API."""
    url = f"https://www.kaggle.com/api/v1/datasets/download/{DATASET}/{name}"
    dest = os.path.join(RAW_DIR, name)
    os.makedirs(RAW_DIR, exist_ok=True)

    print(f"Downloading {name} ({size_mb} MB) -> {dest}")
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=300) as resp, open(dest, "wb") as out:
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
    print(f"  Downloaded {os.path.getsize(dest)} bytes")
    return dest


def sha256sum(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    print("=== Kaggle AML-Data HI-Small file listing ===")
    files = list_files()
    for name in HI_SMALL_FILES:
        if name in files:
            print(f"  {name}: {files[name]['size_bytes']} bytes ({files[name]['size_mb']} MB)")
        else:
            print(f"  {name}: NOT FOUND in dataset listing")

    total_mb = sum(files[n]["size_mb"] for n in HI_SMALL_FILES if n in files)
    print(f"\nTotal HI-Small download: {total_mb:.2f} MB")

    # Check against 41.6 GB full dataset limit
    if total_mb > 1000:
        print(f"\nWARNING: HI-Small total is {total_mb:.1f} MB, which exceeds 1 GB.")
        print("Stopping before download. Please approve.")
        return

    print("\n=== Downloading HI-Small files ===")
    downloaded = []
    for name in HI_SMALL_FILES:
        if name in files:
            dest = download_file(name, files[name]["size_mb"])
            checksum = sha256sum(dest)
            downloaded.append((name, dest, checksum, files[name]["size_bytes"]))

    # Write SOURCES.md
    download_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with open(SOURCES_PATH, "w") as sf:
        sf.write("# Dataset Sources\n\n")
        sf.write(f"Download date: {download_date}\n\n")
        sf.write("## IBM AML-Data (HI-Small subset)\n\n")
        sf.write(f"- Source: Kaggle dataset `{DATASET}`\n")
        sf.write(f"- Source URL: https://www.kaggle.com/datasets/{DATASET}\n")
        sf.write("- License: CDLA-Sharing-1.0 (data); Apache-2.0 (repo code)\n")
        sf.write(f"- License URL: https://spdx.org/licenses/CDLA-Sharing-1.0.html\n")
        sf.write(f"- Dataset home: https://github.com/IBM/AML-Data\n")
        sf.write("- Files (stored in `data/raw/aml_data/`, gitignored):\n")
        for name, dest, checksum, size_bytes in downloaded:
            sf.write(f"  - {name}: {size_bytes} bytes, SHA-256={checksum}\n")
        sf.write("\n- Notes: Only HI-Small subset downloaded. Full dataset (~41.6 GB) NOT downloaded.\n")
        sf.write("- Raw files are preserved and NOT committed to git.\n")

    print(f"\n=== SOURCES.md written to {SOURCES_PATH} ===")
    for name, dest, checksum, size_bytes in downloaded:
        print(f"  {name}: SHA-256={checksum}")


if __name__ == "__main__":
    main()