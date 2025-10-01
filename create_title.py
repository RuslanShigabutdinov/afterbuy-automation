import os
import json
from pathlib import Path
import re
from db import get_html_descriptions
from bs4 import BeautifulSoup
import html
from ai_prompt import generate_product_title_async
import asyncio

INPUT_DIR = Path("./product_find_output")

def clean_text(text: str) -> str:
    # Remove HTML entities like &ouml; etc.
    text = re.sub(r"&[a-zA-Z]+;", " ", text)

    # Drop shipping/payment/common irrelevant words
    blacklist = [
        "zahlung", "versand", "lieferung", "abholung", "auktion",
        "spedition", "email", "copyright", "all rights reserved",
        "shop", "ebay", "unternehmen", "produktion", "lieferzeiten"
    ]
    for word in blacklist:
        text = re.sub(rf"\b{word}\b", " ", text, flags=re.IGNORECASE)

    # Collapse multiple spaces
    return re.sub(r"\s+", " ", text).strip()

def strip_html(raw_html: str) -> str:
    soup = BeautifulSoup(raw_html, "html.parser")
    return soup.get_text(separator=" ", strip=True)

def normalize_text(text: str) -> str:
    text = html.unescape(text)   # decode &auml; → ä
    return text

def collect_ids() -> list[int]:
    ids = []
    for file in INPUT_DIR.iterdir():
        if file.is_file() and file.suffix == ".json" and file.name != "errors.json":
            with open(file, "r", encoding="utf-8") as f:
                records = json.load(f)

            if all(isinstance(r, int) for r in records):
                ids.extend(records)
            elif all(isinstance(r, dict) for r in records):
                ids.extend(r["id"] for r in records if "id" in r)
            else:
                print(f"⚠️ Unexpected format in {file.name}, skipping")
    return ids

async def main():
    ids = collect_ids()
    if not ids:
        print("⚠️ No IDs found in product_find_output")
        return

    descriptions = get_html_descriptions(ids)
    if not descriptions:
        print("⚠️ No descriptions found in DB for given IDs")
        return

    # Take first one for testing
    first_id, first_html = next(iter(descriptions.items()))
    stripped = strip_html(first_html or "")
    stripped = normalize_text(stripped)
    cleaned = clean_text(stripped)

    print(f"✅ First product {first_id}\n")
    print("\n---- Description ----")
    print(cleaned)
    print("\n---- Title ----")
    print(await generate_product_title_async(cleaned))

if __name__ == "__main__":
    asyncio.run(main())