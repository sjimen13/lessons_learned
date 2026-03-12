from pathlib import Path

import openpyxl as xl

from extract.chapters import CHAPTERS

base = Path(__file__).parent
wb = xl.load_workbook(base / "lections_learned.xlsx")


worksheets = wb.worksheets


for sheet in wb.worksheets[2:3]:
    # Step 1 - fill text FIRST
    text = ""
    for row in sheet.iter_rows():
        for cell in row:
            if cell.value:
                text += str(cell.value).strip() + "\n"

    # Step 2 - THEN clean it
    clean_lines = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        if line.isdigit():
            continue
        if any(n in line for n in CHAPTERS.keys()):
            continue
        clean_lines.append(line)

    print("\n".join(clean_lines))


def extract_lesson(clean_lines):
    data = {
        "obra": "",
        "año": "",
        "leccion": "",
        "titulo": "",
        "problema": [],
        "causas": [],
        "mandamiento": "",
        "como": "",
    }

    current_section = None

    for i, line in enumerate(clean_lines):
        if line == "OBRA":
            current_section = "obra"
        elif line == "AÑO":
            current_section = "año"
        elif line == "LECCIÓN":
            current_section = "leccion"
        elif line == "TÍTULO":
            current_section = "titulo"
        elif "PROBLEMA" in line:
            current_section = "problema"
        elif "CAUSAS" in line:
            current_section = "causas"
        elif "MANDAMIENTO" in line:
            current_section = "mandamiento"
        elif "¿CÓMO?" in line:
            current_section = "como"
        else:
            if current_section in ["problema", "causas"]:
                data[current_section].append(line)
            elif current_section:
                data[current_section] += line + " "

    return data


# Test it
import json

result = extract_lesson(clean_lines)
print(json.dumps(result, ensure_ascii=False, indent=2))
