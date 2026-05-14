import pandas as pd
import pyodbc
from datetime import datetime
import re
import os

# ---------- Конфигурация ----------
conn_str = (
    r"DRIVER={ODBC Driver 17 for SQL Server};"
    r"SERVER=localhost;"
    r"DATABASE=CompanyProductsDB;"
    r"Trusted_Connection=yes;"
    r"TrustServerCertificate=yes;"
)
DATA_DIR = "data/res"

def get_path(filename):
    return os.path.join(DATA_DIR, filename)

def normalize_columns(df):
    df.columns = [re.sub(r'\s+', ' ', col).strip().replace(' ', '_') for col in df.columns]
    return df

def normalize_string(s):
    if pd.isna(s):
        return ""
    return str(s).strip().lower()

# ---------- Подключение ----------
conn = pyodbc.connect(conn_str, autocommit=False)
cursor = conn.cursor()

# ------------------------------------------------------------
# 1. Очистка таблиц
# ------------------------------------------------------------
print("Очистка таблиц...")
cursor.execute("DELETE FROM OrderProducts")
cursor.execute("DELETE FROM Orders")
cursor.execute("DELETE FROM ProductMaterials")
cursor.execute("DELETE FROM Products")
cursor.execute("DELETE FROM Materials")
cursor.execute("DELETE FROM Partners")
cursor.execute("DELETE FROM PartnerTypes")
cursor.execute("DELETE FROM ProductTypes")
cursor.execute("DELETE FROM MaterialTypes")
for table in ['PartnerTypes', 'ProductTypes', 'MaterialTypes', 'Partners', 'Products', 'Materials', 'Orders', 'OrderProducts', 'ProductMaterials']:
    cursor.execute(f"DBCC CHECKIDENT ('{table}', RESEED, 0)")
conn.commit()
print("Очистка завершена.")

# ------------------------------------------------------------
# 2. PartnerTypes
# ------------------------------------------------------------
df_partners = pd.read_excel(get_path("Partners_import.xlsx"))
df_partners = normalize_columns(df_partners)
partner_types = df_partners['Тип_партнера'].unique()
for pt in partner_types:
    cursor.execute("INSERT INTO PartnerTypes (Name) VALUES (?)", pt)
conn.commit()
print("PartnerTypes загружены.")

# ------------------------------------------------------------
# 3. ProductTypes
# ------------------------------------------------------------
df_prod_types = pd.read_excel(get_path("Product_type_import.xlsx"))
df_prod_types = normalize_columns(df_prod_types)
for _, row in df_prod_types.iterrows():
    cursor.execute("INSERT INTO ProductTypes (Name, Coefficient) VALUES (?, ?)", row['Тип_продукции'], row['Коэффициент_типа_продукции'])
conn.commit()
print("ProductTypes загружены.")

# ------------------------------------------------------------
# 4. MaterialTypes
# ------------------------------------------------------------
df_mat_types = pd.read_excel(get_path("Material_type_import.xlsx"))
df_mat_types = normalize_columns(df_mat_types)
for _, row in df_mat_types.iterrows():
    cursor.execute("INSERT INTO MaterialTypes (Name, DefectPercent) VALUES (?, ?)", row['Тип_материала'], row['Процент_брака_материала'])
conn.commit()
print("MaterialTypes загружены.")

# ------------------------------------------------------------
# 5. Partners
# ------------------------------------------------------------
cursor.execute("SELECT Id, Name FROM PartnerTypes")
partner_type_dict = {name: id for id, name in cursor.fetchall()}

df_partners = pd.read_excel(get_path("Partners_import.xlsx"))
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
conn.commit()
print("Partners загружены.")

# ------------------------------------------------------------
# 6. Products
# ------------------------------------------------------------
cursor.execute("SELECT Id, Name FROM ProductTypes")
prod_type_dict = {name: id for id, name in cursor.fetchall()}

df_products = pd.read_excel(get_path("Products_import.xlsx"))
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
conn.commit()
print("Products загружены.")

# ------------------------------------------------------------
# 7. Materials (примеры)
# ------------------------------------------------------------
cursor.execute("SELECT Id, Name FROM MaterialTypes")
material_types = cursor.fetchall()
for mt_id, mt_name in material_types:
    mat_name = f"Сырьё для {mt_name}"
    cursor.execute("INSERT INTO Materials (MaterialTypeId, Name, StockQuantity) VALUES (?, ?, ?)", mt_id, mat_name, 10000)
conn.commit()
print("Materials загружены.")

# ------------------------------------------------------------
# 8. ProductMaterials (связь продуктов с первым материалом)
# ------------------------------------------------------------
cursor.execute("SELECT Id FROM Products")
products = cursor.fetchall()
cursor.execute("SELECT Id FROM Materials")
materials = cursor.fetchall()
if materials:
    default_material_id = materials[0][0]
    for prod_id, in products:
        cursor.execute("INSERT INTO ProductMaterials (ProductId, MaterialId, QuantityPerUnit) VALUES (?, ?, ?)", prod_id, default_material_id, 1.0)
    conn.commit()
    print("ProductMaterials загружены.")
else:
    print("Нет материалов, ProductMaterials пропущены.")

# ------------------------------------------------------------
# 9. Orders и OrderProducts (с OUTPUT и обработкой ошибок)
# ------------------------------------------------------------
df_requests = pd.read_excel(get_path("Partner_products_request_import.xlsx"))
df_requests = normalize_columns(df_requests)
print("Столбцы Partner_products_request_import:", list(df_requests.columns))

cursor.execute("SELECT Id, Name FROM Partners")
partners_db = {normalize_string(name): id for id, name in cursor.fetchall()}
cursor.execute("SELECT Id, Name, MinPartnerCost FROM Products")
products_db = {normalize_string(name): (id, float(price)) for id, name, price in cursor.fetchall()}

orders_data = {}
for _, row in df_requests.iterrows():
    partner_norm = normalize_string(row['Наименование_партнера'])
    product_norm = normalize_string(row['Продукция'])
    qty = int(row['Количество_продукции'])
    if partner_norm not in orders_data:
        orders_data[partner_norm] = []
    orders_data[partner_norm].append((product_norm, qty))

for partner_norm, items in orders_data.items():
    partner_id = partners_db.get(partner_norm)
    if partner_id is None:
        print(f"Пропуск: партнёр {partner_norm} не найден")
        continue
    # Вставка заявки с получением ID через OUTPUT
    try:
        cursor.execute("""
            INSERT INTO Orders (PartnerId, OrderDate, Status, TotalCost)
            OUTPUT INSERTED.Id
            VALUES (?, ?, 'Выполнена', NULL)
        """, partner_id, datetime.now())
        row = cursor.fetchone()
        if row is None:
            print(f"Ошибка: OUTPUT не вернул ID для {partner_norm}")
            conn.rollback()
            continue
        order_id = row[0]
    except pyodbc.Error as e:
        print(f"Ошибка SQL при вставке заявки для {partner_norm}: {e}")
        conn.rollback()
        continue
    total = 0.0
    for product_norm, qty in items:
        prod_info = products_db.get(product_norm)
        if prod_info is None:
            print(f"Продукт {product_norm} не найден, пропуск позиции")
            continue
        prod_id, price = prod_info
        cursor.execute("""
            INSERT INTO OrderProducts (OrderId, ProductId, Quantity, UnitPrice)
            VALUES (?, ?, ?, ?)
        """, order_id, prod_id, qty, price)
        total += qty * price
    cursor.execute("UPDATE Orders SET TotalCost = ? WHERE Id = ?", total, order_id)
    conn.commit()
    print(f"Заявка для '{partner_norm}' (ID={order_id}) создана, сумма {total:.2f}")

print("Импорт заявок завершён.")