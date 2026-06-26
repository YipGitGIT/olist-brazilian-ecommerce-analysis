from __future__ import annotations

import shutil
import urllib.request
import zipfile
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw"
ZIP_PATH = BASE_DIR / "data" / "olist_brazilian_ecommerce.zip"
KAGGLE_DOWNLOAD_URL = "https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce"


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("Downloading Olist Brazilian E-Commerce dataset...")
    with urllib.request.urlopen(KAGGLE_DOWNLOAD_URL) as response, ZIP_PATH.open("wb") as target:
        shutil.copyfileobj(response, target)

    print("Extracting CSV files...")
    with zipfile.ZipFile(ZIP_PATH) as archive:
        archive.extractall(DATA_DIR)

    print(f"Done. CSV files are in {DATA_DIR}")


if __name__ == "__main__":
    main()
