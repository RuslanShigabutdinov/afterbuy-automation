import os
import json
import pandas as pd
import asyncio
from playwright.async_api import async_playwright, Page
from random import randint


WORKER_COUNT = 15

INPUT_FILE = 'all_x_collections.xlsx'

START_ON = 4595

EXPECTED_OUTPUT = 0

lock = asyncio.Lock()

output_file = "dublicates.json"


async def safeGoto(page: Page, url: str, waitType: str = "domcontentloaded"):
    for i in range(5):
        try:
            await asyncio.sleep(randint(1, WORKER_COUNT * 10) / WORKER_COUNT * 10)
            resp = await page.goto(url, timeout=10 * 1000, wait_until=waitType)
            if resp and resp.ok:
                return True
            raise Exception('error')
        except:
            pass
        await asyncio.sleep( (i + 1) * 2)
    return False


async def safe_wait(page: Page, selector: str, wait_type: str = "domcontentloaded"):
    for i in range(5):
        try:
            await page.wait_for_selector(selector, timeout=5_000)
            return True
        except:
            try:
                await page.goto(page.url, wait_until=wait_type, timeout=10_000)
            except:
                pass
        await asyncio.sleep((i + 1) * 2)
    return False

def getFarmNumber(session: str) -> str:
    return '04' if session == 'xl' else '01'


async def getLinksCount(page, ean: str, session: str = "jv") -> list[dict[str, str]]:
    """Fetch descriptions for a given EAN using a Playwright page."""
    url = f'https://farm{ getFarmNumber(session) }.afterbuy.de/afterbuy/shop/produkte.aspx?Su_Suchbegriff=&PRFilter=&Su_Suchbegriff_lg=0&PRFilter1=&Artikelnummer_Search=&level__Search=&Attributwert_Search=&EAN_Search=&Su_Listenlaenge=10&Su_Listenlaenge_Ges=500&MyFreifeld=0&Suche_BestandOP=&Suche_Bestand_Wert=&MyFreifeldValue=&Suche_ABestandOP=&Suche_ABestand_Wert=&Katalog_Filter=0&Katalog_Filter_Kat2=0&Katalog_Filter_Kat3=0&Katalog_Filter_Kat4=0&Katalog_Filter_Kat5=0&StandardProductIDValue_Search=&versandgruppe=&versandgruppe_art=0&vorlage=&vorlageart=0&Product_Search_Stocklocation_1=&Product_Search_Stocklocation_1_Value=&Product_Search_Stocklocation_2=&Product_Search_Stocklocation_2_Value=&Product_Search_Stocklocation_3=&Product_Search_Stocklocation_3_Value=&Product_Search_Stocklocation_4=&Product_Search_Stocklocation_4_Value=&productSearchSupplier1=0&productSearchSupplier2=0&productSearchSupplier3=0&productSearchSupplier4=0&ProductSearchSku=&LastSaleFrom=&ProductSearchMpn={ ean }&LastSaleTo=&ProductSearchFeatureId0=0&ProductSearchFeatureValue0=&ProductSearchFeatureId1=0&ProductSearchFeatureValue1=&ProductSearchFeatureId2=0&ProductSearchFeatureValue2=&ProductSearchFeatureId3=0&ProductSearchFeatureValue3=&ProductSearchFeatureId4=0&ProductSearchFeatureValue4=&productSearchUserTag1=0&productSearchUserTag2=0&productSearchUserTag3=0&productSearchUserTag4=0&SuchZusatzfeld1=&SuchZusatzfeld2=&SuchZusatzfeld3=&SuchZusatzfeld4=&SuchZusatzfeld5=&SuchZusatzfeld6=&spoid=0&art=SetAuswahl&ShowAdditionalFields=1'
    await safeGoto(page, url)
    ok = await safe_wait(page, "div[class='mainContent']")
    if not ok:
        return None
    links = page.locator("a[title='Datensatz bearbeiten']")
    return await links.count()


async def append_ean(ean: str, collection_name: str, count: int):
    async with lock:
        # Ensure file exists and has a JSON array
        if not os.path.exists(output_file):
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump([], f, ensure_ascii=False, indent=2)

        # Load existing data
        with open(output_file, "r", encoding="utf-8") as f:
            try:
                existing_data = json.load(f)
                if not isinstance(existing_data, list):
                    existing_data = []
            except json.JSONDecodeError:
                existing_data = []

        # Extract only needed fields
        item = {
            "ean": ean,
            "collection_name": collection_name,
            "count": count,
        }
        existing_data.append(item)

        # Save updated list
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(existing_data, f, ensure_ascii=False, indent=2)


def get_excel_data(filename: str = "eans.xlsx") -> list[dict[str, str]]:
    df = pd.read_excel(filename, header=None)

    # Expect at least two columns: 0 = ean, 1 = collection_name
    records = []
    for _, row in df.iterrows():
        ean = str(row[0]).strip() if not pd.isna(row[0]) else None
        collection_name = str(row[1]).strip() if not pd.isna(row[1]) else None

        if ean:  # only add if EAN exists
            records.append({
                "ean": ean,
                "collection_name": collection_name
            })
    return records
   

async def worker(ean: str, collection_name: str, context):
    """Worker that handles one EAN using its own Page."""
    try:
        page = await context.new_page()
        count = await getLinksCount(page, ean)
        if count != EXPECTED_OUTPUT:
            await append_ean(ean, collection_name, count)
            print('FOUND:')
            print(f'  ean:             {ean}')
            print(f'  collection_name: {collection_name}')
            print(f'  count:           {count}')
        else:
            print(f'{ean} is fine')
        await page.close()
    except Exception as e:
        print(f'[ERROR] on ean {ean}')
        print(e)
        raise

async def parseAllProductsFromExcel():
    data = get_excel_data(INPUT_FILE)[START_ON:]
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)

        # One context with login state
        context = await browser.new_context(storage_state="./auth/afterbuy_jv.json")

        # Limit concurrency
        semaphore = asyncio.Semaphore(WORKER_COUNT)

        async def sem_task(entry: dict):
            async with semaphore:
                await worker(entry["ean"], entry["collection_name"], context)

        await asyncio.gather(*(sem_task(entry) for entry in data))

        await context.close()
        await browser.close()

if __name__ == "__main__":
    asyncio.run(parseAllProductsFromExcel())