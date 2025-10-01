import json
from bs4 import BeautifulSoup
import re
from collections import Counter
from db import parse_products_html_desc  # твоя функция из db.py

NGRAM_SIZE = 12   # размер блока в словах
TOP_N = 500       # сколько блоков сохранять
BATCH_SIZE = 5000 # чтобы не грузить сразу все 200к
OUTPUT_FILE = "common_blocks.json"

def strip_html(html: str) -> str:
    """
    Убираем все теги и оставляем только текст.
    """
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(separator=" ")
    return text

def tokenize(text: str) -> list[str]:
    """
    Приводим к нижнему регистру, убираем лишние символы.
    """
    text = text.lower()
    text = re.sub(r"[^a-zäöüß0-9\s]", " ", text)  # оставляем буквы и цифры
    return text.split()


def get_ngrams(words: list[str], n: int):
    return [" ".join(words[i:i+n]) for i in range(len(words)-n+1)]

def collect_common_blocks(limit: int | None = None):
    counter = Counter()
    offset = 0
    total_loaded = 0

    while True:
        records = parse_products_html_desc(offset, BATCH_SIZE)
        if not records:
            break
        texts = [r["html_description"] for r in records if r["html_description"]]

        for text in texts:
            clean = strip_html(text)     # HTML → plain text
            words = tokenize(clean)
            ngrams = set(get_ngrams(words, NGRAM_SIZE))
            counter.update(ngrams)

        total_loaded += len(texts)
        print(f"✅ Loaded {total_loaded} descriptions")

        offset += BATCH_SIZE
        if limit and total_loaded >= limit:
            break

    return counter

def main():
    common_chunks = collect_common_blocks(limit=50000)  # стоп на 50k для теста

    # Сохраняем топ-N блоков в JSON
    top_blocks = [chunk for chunk, _ in common_chunks.most_common(TOP_N)]
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(top_blocks, f, ensure_ascii=False, indent=2)

    print(f"💾 Saved {len(top_blocks)} blocks to {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
