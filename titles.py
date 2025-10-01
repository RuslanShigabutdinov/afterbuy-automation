import os
import json
import pandas as pd
import asyncio
from playwright.async_api import async_playwright, Page
from ai_prompt import generate_product_title_async
from random import randint


WORKER_COUNT = 4

lock = asyncio.Lock()

output_file = "new_titles.json"

async def safeGoto(page: Page, url: str, waitType: str = "domcontentloaded"):
    for i in range(5):
        try:
            await asyncio.sleep(randint(1, 10) / 10)
            resp = await page.goto(url, timeout=10 * 1000, wait_until=waitType)
            if resp and resp.ok:
                return True
            raise Exception('error')
        except Exception as e:
            print(f"safe goto error: attempt #{i}")
        await asyncio.sleep( (i + 1) * 2)
    return False


def getFarmNumber(session: str) -> str:
    return '04' if session == 'xl' else '01'


async def getProductDescription(page, ean: str, session: str = "jv") -> list[dict[str, str]]:
    """Fetch descriptions for a given EAN using a Playwright page."""
    url = f'https://farm{ getFarmNumber(session) }.afterbuy.de/afterbuy/shop/produkte.aspx?Su_Suchbegriff=&PRFilter=&Su_Suchbegriff_lg=0&PRFilter1=&Artikelnummer_Search=&level__Search=&Attributwert_Search=&EAN_Search=&Su_Listenlaenge=10&Su_Listenlaenge_Ges=500&MyFreifeld=0&Suche_BestandOP=&Suche_Bestand_Wert=&MyFreifeldValue=&Suche_ABestandOP=&Suche_ABestand_Wert=&Katalog_Filter=0&Katalog_Filter_Kat2=0&Katalog_Filter_Kat3=0&Katalog_Filter_Kat4=0&Katalog_Filter_Kat5=0&StandardProductIDValue_Search=&versandgruppe=&versandgruppe_art=0&vorlage=&vorlageart=0&Product_Search_Stocklocation_1=&Product_Search_Stocklocation_1_Value=&Product_Search_Stocklocation_2=&Product_Search_Stocklocation_2_Value=&Product_Search_Stocklocation_3=&Product_Search_Stocklocation_3_Value=&Product_Search_Stocklocation_4=&Product_Search_Stocklocation_4_Value=&productSearchSupplier1=0&productSearchSupplier2=0&productSearchSupplier3=0&productSearchSupplier4=0&ProductSearchSku=&LastSaleFrom=&ProductSearchMpn={ ean }&LastSaleTo=&ProductSearchFeatureId0=0&ProductSearchFeatureValue0=&ProductSearchFeatureId1=0&ProductSearchFeatureValue1=&ProductSearchFeatureId2=0&ProductSearchFeatureValue2=&ProductSearchFeatureId3=0&ProductSearchFeatureValue3=&ProductSearchFeatureId4=0&ProductSearchFeatureValue4=&productSearchUserTag1=0&productSearchUserTag2=0&productSearchUserTag3=0&productSearchUserTag4=0&SuchZusatzfeld1=&SuchZusatzfeld2=&SuchZusatzfeld3=&SuchZusatzfeld4=&SuchZusatzfeld5=&SuchZusatzfeld6=&spoid=0&art=SetAuswahl&ShowAdditionalFields=1'
    await safeGoto(page, url)
    await page.wait_for_selector("div[class='mainContent']", timeout=5000)
    links = page.locator("a[title='Datensatz bearbeiten']")
    count = await links.count()
    result = []
    for i in range(count):
        href = await links.nth(i).get_attribute("href")
        await safeGoto(page, f'https://farm{getFarmNumber(session)}.afterbuy.de{href}')
        try:
            description = await page.locator("textarea[name='Beschreibung']").input_value()
        except Exception:
            description = None

        result.append({
            'link': href,
            'description': description,
            'ean': ean
        })
    print(f'found {len(result)} description for product {ean}')
    return result


async def appendJson(records: list[dict[str, str]]):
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
        for record in records:
            item = {
                "ean": record.get("ean"),
                "link": record.get("link"),
                "title": record.get("title"),
            }
            existing_data.append(item)

        # Save updated list
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(existing_data, f, ensure_ascii=False, indent=2)


def getEans(filename = 'eans.xlsx'):
    df = pd.read_excel(filename, header=None)
    return df.iloc[:, 0].to_numpy()    

async def worker(ean: str, context):
    """Worker that handles one EAN using its own Page."""
    try:
        page = await context.new_page()
        data = await getProductDescription(page, ean)
        for item in data:
            item['title'] = await generate_product_title_async(item['description'], is_raw=True)
            
        await appendJson(data)
        await page.close()
    except Exception as e:
        print(f'[ERROR] on ean {ean}')
        print(e)
        raise

async def parseAllProductsFromExcel():
    eans = getEans('from_yeldar.xlsx')[364:1001]
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless = True)

        # One context with login state
        context = await browser.new_context(storage_state='./auth/afterbuy_jv.json')

        # Limit concurrency to 3 workers
        semaphore = asyncio.Semaphore(WORKER_COUNT)

        async def sem_task(ean):
            async with semaphore:
                await worker(ean, context)

        await asyncio.gather(*(sem_task(str(ean)) for ean in eans))

        await context.close()
        await browser.close()


if __name__ == "__main__":
    asyncio.run(parseAllProductsFromExcel())