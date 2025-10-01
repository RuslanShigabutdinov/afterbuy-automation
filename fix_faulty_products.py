import aiohttp
import asyncio
import os
import json
from pathlib import Path
from urllib.parse import urlparse
from main import encode_filename

INPUT_FILE = "errors.json"
OUTPUT_FILE = "errors_1.json"
IMG_DIR = Path("./img")


def is_file_exists(filename: str) -> bool:
    """Check if a file exists inside ./img directory."""
    return (IMG_DIR / filename).exists()


async def download_image(product: dict[str, str]) -> dict[str, str] | None:
    try:
        url = product['image']
        ean = product['ean']
        link = product['link']

        # Parse extension from URL
        parsed_url = urlparse(url)
        ext = os.path.splitext(parsed_url.path)[1].lstrip('.') or 'jpg'

        # Build filename
        IMG_DIR.mkdir(parents=True, exist_ok=True)
        filename = encode_filename(f"{ean}-{link}.{ext}")

        if is_file_exists(filename):
            print(f'{filename} is already exists')
            return None  # Already downloaded

        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                if resp.status != 200:
                    product['error'] = f"HTTP {resp.status}"
                    return product
                content = await resp.read()
                with open(IMG_DIR / filename, "wb") as f:
                    f.write(content)

        print(f'{filename} is downloaded')
        return None  # success

    except Exception as e:
        product['error'] = str(e)
        return product


async def main():
    if not Path(INPUT_FILE).exists():
        print(f"❌ {INPUT_FILE} not found")
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        faulty_products = json.load(f)

    print(f"Retrying {len(faulty_products)} failed downloads...")

    tasks = [download_image(p) for p in faulty_products]
    results = await asyncio.gather(*tasks)

    errors = [r for r in results if r is not None]

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(errors, f, ensure_ascii=False, indent=2)

    print(f"✅ Done. {len(faulty_products) - len(errors)} fixed, {len(errors)} still failing → {OUTPUT_FILE}")


if __name__ == "__main__":
    asyncio.run(main())
