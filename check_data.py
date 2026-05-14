import pandas as pd
import re

def normalize(s):
    if pd.isna(s):
        return ""
    return str(s).strip().lower()

partners = pd.read_excel("data/res/Partners_import.xlsx")
requests = pd.read_excel("data/res/Partner_products_request_import.xlsx")

partners_names = [normalize(name) for name in partners['Наименование партнера']]
requests_names = [normalize(name) for name in requests['Наименование партнера']]

print("Уникальные партнёры из Partners_import (нормализованные):")
for name in sorted(set(partners_names)):
    print(f"  '{name}'")

print("\nУникальные партнёры из Partner_products_request_import (нормализованные):")
for name in sorted(set(requests_names)):
    print(f"  '{name}'")

missing = set(requests_names) - set(partners_names)
if missing:
    print(f"\nОТСУТСТВУЮТ в Partners_import: {missing}")
else:
    print("\nВсе партнёры из заявок присутствуют в списке партнёров.")