import pandas as pd
import json

EXCEL_INPUT = 'output.xlsx'
JSON_INPUT = 'desypher_images_output/lassen-2.json'
EXCEL_OUTPUT = 'output_2.xlsx'


def readExcel() -> list[str]:
    """
    Read Excel file and return all values from the first column as strings.
    Includes header row.
    """
    df = pd.read_excel(EXCEL_INPUT, dtype=str, header=None)  # no header to keep first row
    eans = df.iloc[:, 0].dropna().astype(str).tolist()
    return eans


def readJson() -> list[str]:
    """
    Read JSON file and return all EANs from it.
    """
    with open(JSON_INPUT, "r", encoding="utf-8") as f:
        data = json.load(f)
    eans = [str(entry["ean"]) for entry in data if "ean" in entry]
    return eans


def substractList(full_list: list[str], delete_list: list[str]) -> list[str]:
    """
    Return elements from full_list that are NOT in delete_list.
    """
    delete_set = set(delete_list)  # set for faster lookup
    return [ean for ean in full_list if ean not in delete_set]


def writeExcel(eans: list[str]):
    """
    Write EANs list into a new Excel file, one per row.
    """
    df = pd.DataFrame(eans, columns=["EAN"])
    df.to_excel(EXCEL_OUTPUT, index=False)


def main():
    excel_eans = readExcel()
    json_eans = readJson()
    new_eans = substractList(excel_eans, json_eans)
    writeExcel(new_eans)

if __name__ == "__main__":
    main()
