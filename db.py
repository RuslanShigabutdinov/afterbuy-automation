# db.py
import psycopg2
from typing import List, Tuple, Dict, Any

# set your DB credentials here
db_config = {
    "host": "localhost",
    "port": 5432,
    "database": "afterbuy-api",
    "user": "postgres",
    "password": "root",
}

# candidate id column names to try (order matters)
_ID_CANDIDATES = ("id", "product_id", "product_num", "artikelid", "artikel_id")


def get_connection():
    return psycopg2.connect(**db_config)


def _detect_id_column(conn) -> str:
    """Detect an id-like column name in public.products table."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'products';
            """
        )
        cols = {row[0] for row in cur.fetchall()}

    for cand in _ID_CANDIDATES:
        if cand in cols:
            return cand

    raise RuntimeError(
        "Could not detect id column in public.products. "
        f"Candidates tried: {_ID_CANDIDATES}. Columns found: {sorted(list(cols))}"
    )


def find_products(pairs: List[Tuple[str, str]]) -> Dict[Tuple[str, str], Any]:
    """
    Given a list of (ean, link) pairs, return a dict mapping (ean, link) -> id
    for rows that exist in products table.

    Example return: { ('406229...', 'https://...'): 12345, ... }
    """
    if not pairs:
        return {}

    conn = None
    cur = None
    try:
        conn = get_connection()
        cur = conn.cursor()

        id_col = _detect_id_column(conn)

        # build VALUES placeholders e.g. (%s,%s),(%s,%s),...
        placeholders = ",".join(["(%s,%s)"] * len(pairs))
        query = f"""
        WITH input(ean, link) AS (
            VALUES {placeholders}
        )
        SELECT i.ean, i.link, p.{id_col} AS id
        FROM input i
        JOIN products p
          ON p.ean = i.ean
         AND p.link = i.link;
        """

        flat_values = [v for pair in pairs for v in pair]
        cur.execute(query, flat_values)
        rows = cur.fetchall()  # (ean, link, id)

        mapping = {(r[0], r[1]): r[2] for r in rows}
        return mapping

    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

def get_html_descriptions(ids: list[int]) -> dict[int, str]:
    """
    Given a list of product IDs, return mapping {id: html_description}.
    """
    if not ids:
        return {}

    conn = None
    cur = None
    try:
        conn = get_connection()
        cur = conn.cursor()

        # detect id column just like before
        id_col = _detect_id_column(conn)

        placeholders = ",".join(["%s"] * len(ids))
        query = f"""
            SELECT {id_col}, html_description
            FROM products
            WHERE {id_col} IN ({placeholders})
        """

        cur.execute(query, ids)
        rows = cur.fetchall()  # (id, html_description)

        return {row[0]: row[1] for row in rows}

    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

def parse_products_html_desc(offset: int = 0, limit: int = 100) -> list[dict[str, str]]:
    """
    Возвращает список продуктов с их id и html_description
    порциями (OFFSET/LIMIT).
    """
    conn = get_connection()
    cursor = conn.cursor()
    try:
        query = """
            SELECT id, html_description
            FROM products
            ORDER BY id
            OFFSET %s
            LIMIT %s;
        """
        cursor.execute(query, (offset, limit))
        rows = cursor.fetchall()
        return [{"id": row[0], "html_description": row[1]} for row in rows]
    finally:
        cursor.close()
        conn.close()
