import os
import json
from pathlib import Path
from main import decode_filename

# 🔧 constants
INPUT_DIR = Path("./return_img")      # main directory with subdirectories
OUTPUT_DIR = Path("./desypher_images_output")  # where JSON files will be saved
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def process_directory(subdir: Path):
    """Process all files in one subdirectory and save JSON."""
    records = []

    for file in subdir.iterdir():
        if not file.is_file():
            continue

        # filename without extension
        name = file.stem  

        # split into ean and encoded link
        try:
            ean, encoded_link = name.split("-", 1)
        except ValueError:
            print(f"⚠️ Skipping invalid filename: {file.name}")
            continue

        # decode link back
        link = decode_filename(encoded_link)

        records.append({
            "ean": ean,
            "link": link
        })

    # save JSON
    output_file = OUTPUT_DIR / f"{subdir.name}.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    print(f"✅ Saved {len(records)} items → {output_file}")

def main():
    for subdir in INPUT_DIR.iterdir():
        if subdir.is_dir():
            process_directory(subdir)

if __name__ == "__main__":
    main()
