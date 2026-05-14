def calculate_material(product_type_id, material_type_id, required_product_qty, stock_product_qty, param1, param2):
    import pyodbc, math
    # Подключение к БД (используйте свои параметры)
    conn_str = (
        r"DRIVER={ODBC Driver 17 for SQL Server};"
        r"SERVER=localhost\SQLEXPRESS;"
        r"DATABASE=CompanyProductsDB;"
        r"Trusted_Connection=yes;"
        r"TrustServerCertificate=yes;"
    )
    try:
        conn = pyodbc.connect(conn_str)
        cursor = conn.cursor()
        # Получаем коэффициент типа продукции
        cursor.execute("SELECT Coefficient FROM ProductTypes WHERE Id = ?", (product_type_id,))
        row = cursor.fetchone()
        if not row:
            return -1
        coeff = float(row[0])
        # Получаем процент брака типа материала
        cursor.execute("SELECT DefectPercent FROM MaterialTypes WHERE Id = ?", (material_type_id,))
        row = cursor.fetchone()
        if not row:
            return -1
        defect_percent = float(row[0])  # например, 5.5 (процентов)
        conn.close()
    except:
        return -1

    if required_product_qty < 0 or stock_product_qty < 0 or param1 <= 0 or param2 <= 0:
        return -1
    produce_qty = required_product_qty - stock_product_qty
    if produce_qty <= 0:
        return 0
    material_per_unit = param1 * param2 * coeff
    needed_material = produce_qty * material_per_unit
    # Увеличиваем на процент брака (превращаем проценты в доли)
    needed_material_with_defect = needed_material * (1 + defect_percent / 100.0)
    return math.ceil(needed_material_with_defect)