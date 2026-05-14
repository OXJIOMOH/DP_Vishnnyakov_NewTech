import pandas as pd
import pyodbc
from datetime import datetime
import re
import os

# Подключение к SQL Server (localhost)
conn_str = (
    r"DRIVER={ODBC Driver 17 for SQL Server};"
    r"SERVER=localhost;"
    r"DATABASE=CompanyProductsDB;"
    r"Trusted_Connection=yes;"
    r"TrustServerCertificate=yes;"
)

DATA_DIR = "data/res"

def get_excel_path(filename):
    return os.path.join(DATA_DIR, filename)

def normalize_columns(df):
    df.columns = [re.sub(r'\s+', ' ', col).strip().replace(' ', '_') for col in df.columns]
    return df

def normalize_string(s):
    """Удаляет лишние пробелы и приводит к нижнему регистру"""
    if pd.isna(s):
        return ""
    return str(s).strip().lower()

conn = pyodbc.connect(conn_str)
cursor = conn.cursor()

# 1. PartnerTypes
df_partners = pd.read_excel(get_excel_path("Partners_import.xlsx"))
df_partners = normalize_columns(df_partners)
partner_types = df_partners['Тип_партнера'].unique()
for pt in partner_types:
    cursor.execute("IF NOT EXISTS (SELECT 1 FROM PartnerTypes WHERE Name=?) INSERT INTO PartnerTypes (Name) VALUES (?)", pt, pt)
print("PartnerTypes загружены.")

# 2. ProductTypes
df_prod_types = pd.read_excel(get_excel_path("Product_type_import.xlsx"))
df_prod_types = normalize_columns(df_prod_types)
for _, row in df_prod_types.iterrows():
    cursor.execute("INSERT INTO ProductTypes (Name, Coefficient) VALUES (?, ?)", row['Тип_продукции'], row['Коэффициент_типа_продукции'])
print("ProductTypes загружены.")

# 3. MaterialTypes
df_mat_types = pd.read_excel(get_excel_path("Material_type_import.xlsx"))
df_mat_types = normalize_columns(df_mat_types)
for _, row in df_mat_types.iterrows():
    cursor.execute("INSERT INTO MaterialTypes (Name, DefectPercent) VALUES (?, ?)", row['Тип_материала'], row['Процент_брака_материала'])
print("MaterialTypes загружены.")

# 4. Partners
cursor.execute("SELECT Id, Name FROM PartnerTypes")
partner_type_dict = {name: id for id, name in cursor.fetchall()}
df_partners = pd.read_excel(get_excel_path("Partners_import.xlsx"))
df_partners = normalize_columns(df_partners)
for _, row in df_partners.iterrows():
    type_id = partner_type_dict[row['Тип_партнера']]
    cursor.execute("""
        INSERT INTO Partners (PartnerTypeId, Name, DirectorFullName, LegalAddress, INN, Phone, Email, Rating)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, type_id,
        row['Наименование_партнера'],
        row['Директор'],
        row['Юридический_адрес_партнера'],
        row['ИНН'],
        row['Телефон_партнера'],
        row['Электронная_почта_партнера'],
        row['Рейтинг']
    )
print("Partners загружены.")

# 5. Products
cursor.execute("SELECT Id, Name FROM ProductTypes")
prod_type_dict = {name: id for id, name in cursor.fetchall()}
df_products = pd.read_excel(get_excel_path("Products_import.xlsx"))
df_products = normalize_columns(df_products)
for _, row in df_products.iterrows():
    type_id = prod_type_dict[row['Тип_продукции']]
    cursor.execute("""
        INSERT INTO Products (ProductTypeId, Article, Name, MinPartnerCost, Param1, Param2, StockQuantity)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, type_id,
        row['Артикул'],
        row['Наименование_продукции'],
        row['Минимальная_стоимость_для_партнера'],
        1.0, 1.0, 0
    )
print("Products загружены.")

# 6. Materials (примеры)
cursor.execute("SELECT Id, Name FROM MaterialTypes")
material_types = cursor.fetchall()
for mt_id, mt_name in material_types:
    mat_name = f"Сырьё для {mt_name}"
    cursor.execute("INSERT INTO Materials (MaterialTypeId, Name, StockQuantity) VALUES (?, ?, ?)", mt_id, mat_name, 10000)
print("Materials загружены.")

# 7. ProductMaterials
cursor.execute("SELECT Id FROM Products")
products = cursor.fetchall()
cursor.execute("SELECT Id FROM Materials")
materials = cursor.fetchall()
if materials:
    default_material_id = materials[0][0]
    for prod_id, in products:
        cursor.execute("INSERT INTO ProductMaterials (ProductId, MaterialId, QuantityPerUnit) VALUES (?, ?, ?)", prod_id, default_material_id, 1.0)
    print("ProductMaterials загружены.")
else:
    print("Нет материалов, пропуск.")

# 8. Orders и OrderProducts
df_requests = pd.read_excel(get_excel_path("Partner_products_request_import.xlsx"))
df_requests = normalize_columns(df_requests)
print("Столбцы Partner_products_request_import:", list(df_requests.columns))

# Создаём нормализованные словари партнёров и продуктов
cursor.execute("SELECT Id, Name FROM Partners")
partner_dict_raw = {row[1]: row[0] for row in cursor.fetchall()}
partner_dict_norm = {normalize_string(name): pid for name, pid in partner_dict_raw.items()}

cursor.execute("SELECT Id, Name, MinPartnerCost FROM Products")
product_dict_raw = {row[1]: (row[0], row[2]) for row in cursor.fetchall()}
product_dict_norm = {normalize_string(name): (pid, price) for name, (pid, price) in product_dict_raw.items()}

# Отладка: проверим, какие партнёры из файла отсутствуют
file_partners = set(df_requests['Наименование_партнера'].apply(normalize_string).unique())
db_partners = set(partner_dict_norm.keys())
missing_partners = file_partners - db_partners
if missing_partners:
    print("ВНИМАНИЕ! Следующие партнёры из файла не найдены в БД:", missing_partners)
    print("Список партнёров в БД:", list(db_partners)[:10])

# Группируем позиции по партнёру (нормализованное имя)
orders_data = {}
for _, row in df_requests.iterrows():
    partner_norm = normalize_string(row['Наименование_партнера'])
    product_norm = normalize_string(row['Продукция'])
    qty = int(row['Количество_продукции'])
    if partner_norm not in orders_data:
        orders_data[partner_norm] = []
    orders_data[partner_norm].append((product_norm, qty))

# Вставка заявок
for partner_norm, items in orders_data.items():
    partner_id = partner_dict_norm.get(partner_norm)
    if not partner_id:
        print(f"Партнёр '{partner_norm}' пропущен (не найден в БД).")
        continue
    # Вставляем заявку
    cursor.execute("""
        INSERT INTO Orders (PartnerId, OrderDate, Status, TotalCost)
        VALUES (?, ?, 'Выполнена', NULL)
    """, partner_id, datetime.now())
    cursor.execute("SELECT SCOPE_IDENTITY()")
    row = cursor.fetchone()
    if not row or row[0] is None:
        print(f"Ошибка получения ID заявки для партнёра {partner_norm}, откат")
        conn.rollback()
        continue
    order_id = int(row[0])
    total = 0.0
    for product_norm, qty in items:
        prod_info = product_dict_norm.get(product_norm)
        if not prod_info:
            print(f"Продукт '{product_norm}' не найден, пропуск позиции")
            continue
        prod_id, price = prod_info
        cursor.execute("""
            INSERT INTO OrderProducts (OrderId, ProductId, Quantity, UnitPrice)
            VALUES (?, ?, ?, ?)
        """, order_id, prod_id, qty, price)
        total += qty * price
    cursor.execute("UPDATE Orders SET TotalCost = ? WHERE Id = ?", total, order_id)
    print(f"Заявка для партнёра '{partner_norm}' (ID={order_id}) создана, сумма {total:.2f}")

conn.commit()
cursor.close()
conn.close()
print("Импорт успешно завершён!")