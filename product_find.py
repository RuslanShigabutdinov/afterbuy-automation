# product_find.py
import json
from pathlib import Path
from db import find_products

INPUT_DIR = Path("./desypher_images_output")
OUTPUT_DIR = Path("./product_find_output")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ERRORS_FILE = OUTPUT_DIR / "errors.json"


def _append_errors(not_found_records):
    """Append not-found records to product_find_output/errors.json"""
    if ERRORS_FILE.exists():
        try:
            with open(ERRORS_FILE, "r", encoding="utf-8") as ef:
                existing = json.load(ef)
        except Exception:
            existing = []
    else:
        existing = []

    existing.extend(not_found_records)

    with open(ERRORS_FILE, "w", encoding="utf-8") as ef:
        json.dump(existing, ef, ensure_ascii=False, indent=2)


def process_json_file(file: Path):
    with open(file, "r", encoding="utf-8") as f:
        records = json.load(f)

    # prepare search pairs: list of (ean, link)
    pairs = [(r["ean"], r["link"]) for r in records]

    # query DB and get mapping (ean,link) -> id
    mapping = find_products(pairs)

    found_ids = []
    not_found_records = []

    for r in records:
        key = (r["ean"], r["link"])
        if key in mapping:
            found_ids.append(mapping[key])
        else:
            not_found_records.append(r)

    # Save found IDs to product_find_output/{same_filename}.json
    output_file = OUTPUT_DIR / file.name
    with open(output_file, "w", encoding="utf-8") as of:
        # we write a simple array of ids; change structure here if you prefer objects
        json.dump(found_ids, of, ensure_ascii=False, indent=2)

    # Append missing ones to shared errors.json
    if not_found_records:
        _append_errors(not_found_records)

    print(f"✅ {file.name}: {len(found_ids)} found, {len(not_found_records)} missing")


def main():
    if not INPUT_DIR.exists():
        print(f"Input directory {INPUT_DIR} does not exist.")
        return

    json_files = [p for p in INPUT_DIR.iterdir() if p.is_file() and p.suffix == ".json"]
    if not json_files:
        print("No json files found in", INPUT_DIR)
        return

    for file in json_files:
        process_json_file(file)


if __name__ == "__main__":
    main()
