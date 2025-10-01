import psycopg2
import aiohttp
import asyncio
import os
from urllib.parse import urlparse
from pathlib import Path
import json

PER_PAGE = 100

# параметры подключения
db_config = {
    "host": "localhost",      # адрес сервера БД
    "port": 5432,             # порт PostgreSQL
    "database": "afterbuy",   # имя базы
    "user": "postgres",       # имя пользователя
    "password": ""            # пароль
}

def paginate_json(page: int = 0, per_page: int = 100) -> list[str]:
    """
    Read output.json and return a paginated list of EANs.
    :param page: page index (0-based)
    :param per_page: items per page
    :return: list of EAN strings
    """
    json_file = Path("./output.json")
    if not json_file.exists():
        raise FileNotFoundError("output.json not found")

    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list) and data and isinstance(data[0], dict) and "ean" in data[0]:
        eans = [item["ean"] for item in data if "ean" in item]
    elif isinstance(data, list):
        eans = data
    else:
        raise ValueError("Unsupported format in output.json")

    start = page * per_page
    end = start + per_page
    return eans[start:end]

def get_pages_count(per_page: int = 100) -> int:
    """
    Read output.json and calculate how many pages are needed.
    """
    json_file = Path("./output.json")
    if not json_file.exists():
        raise FileNotFoundError("output.json not found")

    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list) and data and isinstance(data[0], dict) and "ean" in data[0]:
        total_items = len([item for item in data if "ean" in item])
    elif isinstance(data, list):
        total_items = len(data)
    else:
        raise ValueError("Unsupported format in output.json")

    return (total_items + per_page - 1) // per_page  # ceiling division

async def process_pages(cursor, max_page):
    for i in range(max_page):
        print(f'Page {i} / {max_page}')
        eans = paginate_json(i, PER_PAGE)
        data = get_product_data(eans, cursor)
        print(f'got {len(data)} products from database')
        errors = await run_downloads(data)
        if errors:
            add_errors(errors)
            print(f"Saved {len(errors)} errors to errors.json")

def get_product_data(eans: list[str], cursor) -> list[dict[str, str]]:
    placeholders = ','.join(['%s'] * len(eans))

    query = f'''
        SELECT pic_main, ean, link
        FROM products
        WHERE ean IN ({placeholders});
    '''
    cursor.execute(query, eans)
    rows = cursor.fetchall()

    data = []
    for row in rows:
        product = {
            'image': row[0],
            'ean': row[1],
            'link': row[2],
        }
        data.append(product)
    return data

def encode_filename(name: str) -> str:
    return (name.replace("/", "__SLASH__")
                .replace(":", "__COLON__")
                .replace("?", "__Q__")
                .replace("&", "__AND__")
                .replace("=", "__EQ__")
                .replace("%", "__PCT__"))

def decode_filename(encoded: str) -> str:
    return (encoded.replace("__SLASH__", "/")
                   .replace("__COLON__", ":")
                   .replace("__Q__", "?")
                   .replace("__AND__", "&")
                   .replace("__EQ__", "=")
                   .replace("__PCT__", "%"))

def is_file_exists(filename: str) -> bool:
    """Check if a file exists inside ./img directory."""
    img_dir = Path("./img")
    file_path = img_dir / filename
    return file_path.exists()

async def download_image(product: dict[str, str], session: aiohttp.ClientSession, sem: asyncio.Semaphore) -> dict[str, str] | None:
    async with sem:
        try:
            url = product['image']
            ean = product['ean']
            link = product['link']

            parsed_url = urlparse(url)
            ext = os.path.splitext(parsed_url.path)[1].lstrip('.') or 'jpg'

            img_dir = Path("./img")
            img_dir.mkdir(parents=True, exist_ok=True)
            filename = encode_filename(f"{ean}-{link}.{ext}")
            filepath = img_dir / filename

            if is_file_exists(filename):
                return None

            async with session.get(url) as resp:
                if resp.status != 200:
                    product['error'] = f"HTTP {resp.status}"
                    return product
                content = await resp.read()
                with open(filepath, "wb") as f:
                    f.write(content)
            return None
        except Exception as e:
            product['error'] = str(e)
            return product

async def run_downloads(data: list[dict[str, str]]):
    timeout = aiohttp.ClientTimeout(total=30)
    sem = asyncio.Semaphore(10)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = [download_image(p, session, sem) for p in data]
        results = await asyncio.gather(*tasks, return_exceptions=False)
    return [r for r in results if r is not None]

def add_errors(faultyProducts: list[dict[str, str]]) -> None:
    errors_file = Path("./errors.json")

    if errors_file.exists():
        try:
            with open(errors_file, "r", encoding="utf-8") as f:
                existing = json.load(f)
        except Exception:
            existing = []
    else:
        existing = []

    existing.extend(faultyProducts)

    with open(errors_file, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=2)

def main():
    try:
        conn = psycopg2.connect(**db_config)
        cursor = conn.cursor()
        max_page = get_pages_count(PER_PAGE)
        asyncio.run(process_pages(cursor, max_page))
    except Exception as e:
        print("Ошибка:", e)
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

if __name__ == '__main__':
    main()
