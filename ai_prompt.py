from pathlib import Path
from openai import AsyncOpenAI
import html
from bs4 import BeautifulSoup
import os
from dotenv import load_dotenv

INPUT_DIR = Path("./product_find_output")
PROMPT_BASE = f'''
Create a concise, SEO-friendly product title in German.
The title MUST be less than 75 characters (count characters, not tokens).
Aim for 60-75 characters for best SEO impact.

Focus ONLY on the product itself:
- product type (e.g., Tisch, Figur, Lampe)
- material (e.g., Holz, Metall, Kunststoff)
- color
- style/design if clearly described
- add a short descriptor if it enhances clarity (e.g., "modern", "klassisch", "elegant", "robust")

Completely IGNORE:
- category names, menu links, hyperlinks
- SKU numbers, EANs, reference codes
- payment, shipping, delivery, or company info
- emails, copyright, legal notes
- raw dimensions or measurements (e.g., 9Ft, 248x157x80cm, 12cm, 40x60cm)

Forbidden: "cm", "mm", "m", "Ft", "Zoll", or any numeric sizes.
Never include numbers for size in the title.

Allowed instead of raw sizes:
- general size adjectives if clear from context (e.g., „groß“, „klein“, „kompakt“, „XXL“).


Very important:
- Never invent product types or unrelated features.
- Never cut words in half.
- If shortening is needed, remove less important details first.
- Always keep the essential info (product type, material, color).
- Title should sound professional, specific, and appealing, not generic.
- The title must never end with incomplete words, dangling conjunctions (like "und"), or unfinished phrases.

Output only the finished title, nothing else.
Product description:'''

load_dotenv()

# Получаем ключ
api_key = os.getenv("API_KEY")



# Initialize client (uses your OPENAI_API_KEY from environment)
client = AsyncOpenAI(api_key=api_key)

def strip_html(raw_html: str) -> str:
    soup = BeautifulSoup(raw_html, "html.parser")
    return soup.get_text(separator=" ", strip=True)

def normalize_text(text: str) -> str:
    text = html.unescape(text)   # decode &auml; → ä
    return text

def generate_product_title_sync(description: str) -> str:
    prompt = f'''
{PROMPT_BASE}
{description}
'''

    response = client.chat.completions.create(
        model="gpt-4.1-nano",   # ✅ cheapest option with strong instruction following
        messages=[
            {"role": "system", "content": "You are an expert e-commerce copywriter."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.2  # keep it low for consistent results
    )

    title = response.choices[0].message.content.strip()

    # Enforce hard 70-char limit
    if len(title) > 70:
        title = title[:70].rstrip(" -.,")  

    return title

async def generate_product_title_async(description: str, is_raw = False) -> str:

    if is_raw:
        description = strip_html(description)
        description = normalize_text(description)

    prompt = f'''
{PROMPT_BASE}
{description}
'''

    response = await client.chat.completions.create(
        model="gpt-4.1-nano",   # ✅ cheapest option with strong instruction following
        messages=[
            {"role": "system", "content": "You are an expert e-commerce copywriter."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.3
    )

    title = response.choices[0].message.content.strip()

    # Enforce hard 70-char limit
    if len(title) > 70:
        # Instead of cutting blindly, keep only full words within 70 chars
        words = title.split()
        shortened = ""
        for w in words:
            if len(shortened) + len(w) + (1 if shortened else 0) <= 70:
                shortened += (" " if shortened else "") + w
            else:
                break
        title = shortened.rstrip(" -.,")

    return title