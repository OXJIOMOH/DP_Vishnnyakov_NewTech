import tkinter as tk
from tkinter import ttk, messagebox
import pyodbc
from datetime import datetime
from PIL import Image, ImageTk

DB_CONFIG = {
    'driver': '{ODBC Driver 17 for SQL Server}',
    'server': 'localhost',  
    'database': 'CompanyProductsDB',
    'trusted_connection': 'yes',
    'trust_server_certificate': 'yes'
}

def get_connection():
    conn_str = (f"DRIVER={DB_CONFIG['driver']};"
                f"SERVER={DB_CONFIG['server']};"
                f"DATABASE={DB_CONFIG['database']};"
                f"Trusted_Connection={DB_CONFIG['trusted_connection']};"
                f"TrustServerCertificate={DB_CONFIG['trust_server_certificate']};")
    return pyodbc.connect(conn_str)

class ToolTip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip_window = None
        widget.bind('<Enter>', self.show_tip)
        widget.bind('<Leave>', self.hide_tip)

    def show_tip(self, event=None):
        if self.tip_window or not self.text:
            return
        x, y, _, _ = self.widget.bbox("insert")
        x += self.widget.winfo_rootx() + 25
        y += self.widget.winfo_rooty() + 25
        self.tip_window = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        label = tk.Label(tw, text=self.text, justify=tk.LEFT,
                         background="#FFFFE0", relief=tk.SOLID, borderwidth=1,
                         font=("Bahnschrift Light SemiCondensed", 9))
        label.pack()

    def hide_tip(self, event=None):
        if self.tip_window:
            self.tip_window.destroy()
        self.tip_window = None


def load_partner_types():
    """Возвращает словарь {название_типа: id}"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT Id, Name FROM PartnerTypes")
    res = {name: id for id, name in cursor.fetchall()}
    conn.close()
    return res

def load_products():
    """Возвращает список (id, название, мин.цена)"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT Id, Name, MinPartnerCost FROM Products ORDER BY Name")
    res = cursor.fetchall()
    conn.close()
    return res


class ProductsViewWindow:
    def __init__(self, parent, order_id):
        self.window = tk.Toplevel(parent)
        self.window.title("Продукция в заявке")
        self.window.geometry("950x600")
        self.window.configure(bg="#FFFFFF")
       
        tk.Label(self.window, text="Состав заявки", font=("Bahnschrift Light SemiCondensed", 14, "bold"),
                 bg="#FFFFFF", fg="#0C4882").pack(pady=10)
        # Таблица
        columns = ("Продукт", "Количество", "Цена за ед.", "Сумма")
        self.tree = ttk.Treeview(self.window, columns=columns, show="headings")
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=140)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        # Загрузка данных
        self.load_data(order_id)
        
        btn_frame = tk.Frame(self.window, bg="#FFFFFF")
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="Назад", command=self.window.destroy,
                bg="#BBDCFA", fg="#0C4882", font=("Bahnschrift Light SemiCondensed", 10)).pack(side=tk.LEFT, padx=5)

    def load_data(self, order_id):
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT p.Name, op.Quantity, op.UnitPrice, (op.Quantity * op.UnitPrice) AS Sum
                FROM OrderProducts op
                JOIN Products p ON op.ProductId = p.Id
                WHERE op.OrderId = ?
            """, (order_id,))
            total = 0
            for row in cursor.fetchall():
                self.tree.insert("", tk.END, values=(row[0], row[1], f"{row[2]:.2f}", f"{row[3]:.2f}"))
                total += row[3]
            conn.close()
            # Общая сумма
            tk.Label(self.window, text=f"Общая стоимость: {total:.2f} руб.",
                     font=("Bahnschrift Light SemiCondensed", 12, "bold"), bg="#FFFFFF", fg="#0C4882").pack(pady=5)
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить продукцию: {e}")


class SuggestedProductsWindow:
    def __init__(self, parent, partner_id, partner_name):
        self.window = tk.Toplevel(parent)
        self.window.title(f"Предлагаемая продукция для {partner_name}")
        self.window.geometry("900x650")
        self.window.configure(bg="#FFFFFF")
        
        tk.Label(self.window, text=f"Каталог продукции для партнёра: {partner_name}",
                 font=("Bahnschrift Light SemiCondensed", 14, "bold"),
                 bg="#FFFFFF", fg="#0C4882").pack(pady=10)
        
        columns = ("Наименование", "Мин. цена (руб)", "Описание")
        self.tree = ttk.Treeview(self.window, columns=columns, show="headings", height=15)
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=200)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        tk.Button(self.window, text="Назад", command=self.window.destroy,
                  bg="#BBDCFA", fg="#0C4882", font=("Bahnschrift Light SemiCondensed", 10)).pack(pady=10)
        
        self.load_products()
    
    def load_products(self):
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT Name, MinPartnerCost, Description FROM Products ORDER BY Name")
            for name, cost, desc in cursor.fetchall():
                self.tree.insert("", tk.END, values=(name, f"{float(cost):.2f}", desc or ""))
            conn.close()
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить продукцию: {e}")

# ---------- Окно добавления/редактирования заявки ----------
class OrderEditWindow:
    def __init__(self, parent, refresh_callback, order_id=None):
        self.parent = parent
        self.refresh_callback = refresh_callback
        self.order_id = order_id
        self.partner_id = None
        self.products_data = []  

        self.window = tk.Toplevel(parent)
        self.window.title("Редактирование заявки" if order_id else "Новая заявка")
        self.window.geometry("950x600")
        self.window.configure(bg="#FFFFFF")

        tk.Label(self.window, text="Данные партнёра", font=("Bahnschrift Light SemiCondensed", 12, "bold"),
                 bg="#FFFFFF", fg="#0C4882").grid(row=0, column=0, columnspan=2, pady=10, sticky="w", padx=20)

        # Поля формы
        fields = [
            ("Тип партнёра:", "partner_type", ttk.Combobox),
            ("Наименование партнёра:", "partner_name", tk.Entry),
            ("ФИО директора:", "director", tk.Entry),
            ("Юридический адрес:", "address", tk.Entry),
            ("Рейтинг (целое ≥0):", "rating", tk.Entry),
            ("Телефон:", "phone", tk.Entry),
            ("Email:", "email", tk.Entry)
        ]
        self.widgets = {}
        for i, (label_text, key, widget_class) in enumerate(fields):
            tk.Label(self.window, text=label_text, bg="#FFFFFF", font=("Bahnschrift Light SemiCondensed", 10)).grid(
                row=i+1, column=0, sticky="e", padx=10, pady=5)
            if widget_class == ttk.Combobox:
                w = ttk.Combobox(self.window, state="readonly", width=40)
                
                partner_types = load_partner_types()
                self.partner_type_id_map = partner_types
                w['values'] = list(partner_types.keys())
            else:
                w = tk.Entry(self.window, width=42)
            w.grid(row=i+1, column=1, sticky="w", padx=10, pady=5)
            self.widgets[key] = w

        ToolTip(self.widgets['partner_type'], "Выберите тип партнёра из списка")
        ToolTip(self.widgets['partner_name'], "Полное наименование организации")
        ToolTip(self.widgets['director'], "ФИО директора полностью")
        ToolTip(self.widgets['address'], "Юридический адрес компании")
        ToolTip(self.widgets['rating'], "Целое число от 0 и выше (рейтинг надёжности)")
        ToolTip(self.widgets['phone'], "Номер телефона в формате +7XXXXXXXXXX")
        ToolTip(self.widgets['email'], "Корпоративный email")

        # Таблица продукции в заявке
        tk.Label(self.window, text="Продукция в заявке", font=("Bahnschrift Light SemiCondensed", 12, "bold"),
                 bg="#FFFFFF", fg="#0C4882").grid(row=8, column=0, columnspan=2, pady=10, sticky="w", padx=20)
        
        self.products_tree = ttk.Treeview(self.window, columns=("product", "qty", "price"), show="headings", height=6)
        self.products_tree.heading("product", text="Наименование")
        self.products_tree.heading("qty", text="Количество")
        self.products_tree.heading("price", text="Цена за ед.")
        self.products_tree.column("product", width=300)
        self.products_tree.column("qty", width=80)
        self.products_tree.column("price", width=100)
        self.products_tree.grid(row=9, column=0, columnspan=2, padx=20, pady=5, sticky="nsew")

        # Кнопки управления продуктами
        btn_frame = tk.Frame(self.window, bg="#FFFFFF")
        btn_frame.grid(row=10, column=0, columnspan=2, pady=5)
        tk.Button(btn_frame, text="Добавить продукт", command=self.add_product,
                  bg="#BBDCFA", fg="#0C4882", font=("Bahnschrift Light SemiCondensed", 9)).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Удалить выбранный", command=self.remove_product,
                  bg="#BBDCFA", fg="#0C4882", font=("Bahnschrift Light SemiCondensed", 9)).pack(side=tk.LEFT, padx=5)

        # Кнопки сохранения и отмены
        save_btn = tk.Button(self.window, text="Сохранить заявку", command=self.save_order,
                             bg="#0C4882", fg="white", font=("Bahnschrift Light SemiCondensed", 10, "bold"))
        save_btn.grid(row=11, column=0, columnspan=2, pady=20)
        
        back_btn = tk.Button(self.window, text="Назад", command=self.window.destroy,
                             bg="#BBDCFA", fg="#0C4882", font=("Bahnschrift Light SemiCondensed", 10))
        back_btn.grid(row=12, column=0, columnspan=2, pady=(0,10))  

        if order_id:
            self.load_order_data()

    def load_order_data(self):
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT o.PartnerId, p.PartnerTypeId, p.Name, p.DirectorFullName, p.LegalAddress,
                       p.Rating, p.Phone, p.Email
                FROM Orders o
                JOIN Partners p ON o.PartnerId = p.Id
                WHERE o.Id = ?
            """, (self.order_id,))
            row = cursor.fetchone()
            if row:
                self.partner_id = row[0]
                partner_type_id = row[1]
                for name, tid in self.partner_type_id_map.items():
                    if tid == partner_type_id:
                        self.widgets['partner_type'].set(name)
                        break
                self.widgets['partner_name'].insert(0, row[2] or "")
                self.widgets['director'].insert(0, row[3] or "")
                self.widgets['address'].insert(0, row[4] or "")
                self.widgets['rating'].insert(0, str(row[5]))
                self.widgets['phone'].insert(0, row[6] or "")
                self.widgets['email'].insert(0, row[7] or "")
            cursor.execute("""
                SELECT op.ProductId, p.Name, op.Quantity, op.UnitPrice
                FROM OrderProducts op
                JOIN Products p ON op.ProductId = p.Id
                WHERE op.OrderId = ?
            """, (self.order_id,))
            for prod_id, prod_name, qty, price in cursor.fetchall():
                self.products_data.append((prod_id, prod_name, qty, price))
                self.products_tree.insert("", tk.END, values=(prod_name, qty, f"{price:.2f}"))
            conn.close()
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить данные: {e}")

    def add_product(self):
        AddProductDialog(self.window, self.add_product_callback)

    def add_product_callback(self, product_id, product_name, quantity, unit_price):
        self.products_data.append((product_id, product_name, quantity, unit_price))
        self.products_tree.insert("", tk.END, values=(product_name, quantity, f"{unit_price:.2f}"))

    def remove_product(self):
        selected = self.products_tree.selection()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите продукт для удаления")
            return
        # Находим индекс в self.products_data по выделенному элементу
        item = self.products_tree.item(selected[0])
        values = item['values']
        # Удаляем из data и из tree
        for i, (pid, pname, qty, price) in enumerate(self.products_data):
            if pname == values[0] and qty == int(values[1]) and price == float(values[2]):
                del self.products_data[i]
                break
        self.products_tree.delete(selected[0])



    def save_order(self):
        # Валидация полей партнёра
        partner_type_name = self.widgets['partner_type'].get()
        if not partner_type_name:
            messagebox.showerror("Ошибка", "Выберите тип партнёра")
            return
        partner_name = self.widgets['partner_name'].get().strip()
        if not partner_name:
            messagebox.showerror("Ошибка", "Введите наименование партнёра")
            return
        try:
            rating = int(self.widgets['rating'].get().strip())
            if rating < 0:
                raise ValueError
        except:
            messagebox.showerror("Ошибка", "Рейтинг должен быть целым неотрицательным числом")
            return

        if not self.products_data:
            messagebox.showerror("Ошибка", "Добавьте хотя бы один продукт в заявку")
            return

        try:
            conn = get_connection()
            cursor = conn.cursor()
            # Получаем id типа партнёра
            partner_type_id = self.partner_type_id_map[partner_type_name]

            # --- Работа с партнёром ---
            if hasattr(self, 'partner_id') and self.partner_id is not None:
                # Обновляем существующего партнёра
                cursor.execute("""
                    UPDATE Partners
                    SET PartnerTypeId=?, Name=?, DirectorFullName=?, LegalAddress=?, Rating=?, Phone=?, Email=?
                    WHERE Id=?
                """, (partner_type_id, partner_name, self.widgets['director'].get().strip(),
                    self.widgets['address'].get().strip(), rating, self.widgets['phone'].get().strip(),
                    self.widgets['email'].get().strip(), self.partner_id))
                if cursor.rowcount == 0:
                    raise Exception(f"Партнёр с ID {self.partner_id} не найден")
                partner_id = self.partner_id
            else:
                # Проверяем, нет ли уже партнёра с таким именем
                cursor.execute("SELECT Id FROM Partners WHERE Name = ?", (partner_name,))
                existing = cursor.fetchone()
                if existing:
                    partner_id = existing[0]
                    self.partner_id = partner_id
                    # Можно обновить данные существующего партнёра, если нужно
                    cursor.execute("""
                        UPDATE Partners
                        SET PartnerTypeId=?, DirectorFullName=?, LegalAddress=?, Rating=?, Phone=?, Email=?
                        WHERE Id=?
                    """, (partner_type_id, self.widgets['director'].get().strip(),
                        self.widgets['address'].get().strip(), rating, self.widgets['phone'].get().strip(),
                        self.widgets['email'].get().strip(), partner_id))
                else:
                    # Вставляем нового партнёра
                    insert_partner_sql = """
                        INSERT INTO Partners (PartnerTypeId, Name, DirectorFullName, LegalAddress, Rating, Phone, Email)
                        OUTPUT INSERTED.Id
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """
                    cursor.execute(insert_partner_sql, (partner_type_id, partner_name,
                        self.widgets['director'].get().strip(),
                        self.widgets['address'].get().strip(), rating,
                        self.widgets['phone'].get().strip(), self.widgets['email'].get().strip()))
                    row = cursor.fetchone()
                    if row and row[0]:
                        partner_id = row[0]
                        self.partner_id = partner_id
                    else:
                        raise Exception("Не удалось получить ID нового партнёра")

                    # cursor.execute("""
                    #     INSERT INTO Partners (PartnerTypeId, Name, DirectorFullName, LegalAddress, Rating, Phone, Email)
                    #     VALUES (?, ?, ?, ?, ?, ?, ?)
                    # """, (partner_type_id, partner_name, self.widgets['director'].get().strip(),
                    #     self.widgets['address'].get().strip(), rating, self.widgets['phone'].get().strip(),
                    #     self.widgets['email'].get().strip()))
                    # # Получаем ID через SCOPE_IDENTITY()
                    # cursor.execute("SELECT SCOPE_IDENTITY()")
                    # row = cursor.fetchone()
                    # if row and row[0]:
                    #     partner_id = row[0]
                    #     self.partner_id = partner_id
                    # else:
                    #     # Альтернативный способ: @@IDENTITY
                    #     cursor.execute("SELECT @@IDENTITY")
                    #     row2 = cursor.fetchone()
                    #     if row2 and row2[0]:
                    #         partner_id = row2[0]
                    #         self.partner_id = partner_id
                    #     else:
                    #         raise Exception("Не удалось получить ID нового партнёра. Возможно, вставка не выполнена.")

            # Фиксируем изменения по партнёру
            conn.commit()

            # --- Работа с заявкой ---
            if self.order_id:
                # Обновляем существующую заявку: удаляем старый состав
                cursor.execute("DELETE FROM OrderProducts WHERE OrderId=?", (self.order_id,))
            else:
                # Создаём новую заявку и сразу получаем Id через OUTPUT INSERTED
                insert_sql = """
                    INSERT INTO Orders (PartnerId, OrderDate, Status, TotalCost)
                    OUTPUT INSERTED.Id
                    VALUES (?, GETDATE(), 'Черновик', NULL)
                """
                cursor.execute(insert_sql, (partner_id,))
                row = cursor.fetchone()
                if row and row[0]:
                    self.order_id = row[0]
                else:
                    # Запасной вариант: SCOPE_IDENTITY()
                    cursor.execute("SELECT SCOPE_IDENTITY()")
                    row2 = cursor.fetchone()
                    if row2 and row2[0]:
                        self.order_id = row2[0]
                    else:
                        raise Exception("Не удалось получить ID новой заявки")


            # --- Вставка продуктов ---
            total_cost = 0.0
            for prod_id, prod_name, qty, price in self.products_data:
                price_float = float(price)   # преобразуем Decimal в float
                cursor.execute("""
                    INSERT INTO OrderProducts (OrderId, ProductId, Quantity, UnitPrice)
                    VALUES (?, ?, ?, ?)
                """, (self.order_id, prod_id, qty, price_float))
                total_cost += qty * price_float     

            # Обновляем общую стоимость заявки
            cursor.execute("UPDATE Orders SET TotalCost=? WHERE Id=?", (total_cost, self.order_id))
            conn.commit()
            conn.close()
            messagebox.showinfo("Успех", "Заявка сохранена")
            self.window.destroy()
            self.refresh_callback()
        except pyodbc.Error as ex:
            messagebox.showerror("SQL Ошибка", f"{ex}")     


# ---------- Диалог добавления продукта ----------
class AddProductDialog:
    def __init__(self, parent, callback):
        self.callback = callback
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Выбор продукции")
        self.dialog.geometry("650x300")
        self.dialog.configure(bg="#FFFFFF")
        tk.Label(self.dialog, text="Продукт:", bg="#FFFFFF").grid(row=0, column=0, padx=10, pady=10, sticky="e")
        self.product_combo = ttk.Combobox(self.dialog, state="readonly", width=35)
        self.product_combo.grid(row=0, column=1, padx=10, pady=10)
        tk.Label(self.dialog, text="Количество:", bg="#FFFFFF").grid(row=1, column=0, padx=10, pady=5, sticky="e")
        self.qty_entry = tk.Entry(self.dialog, width=10)
        self.qty_entry.grid(row=1, column=1, sticky="w", padx=10, pady=5)
        tk.Label(self.dialog, text="Цена за ед. (оставьте пустым для минимальной):", bg="#FFFFFF").grid(row=2, column=0, padx=10, pady=5, sticky="e")
        self.price_entry = tk.Entry(self.dialog, width=15)
        self.price_entry.grid(row=2, column=1, sticky="w", padx=10, pady=5)
        tk.Button(self.dialog, text="Добавить", command=self.add, bg="#0C4882", fg="white").grid(row=3, column=0, columnspan=2, pady=15)
        self.load_products()

    def load_products(self):
        products = load_products()
        self.product_list = products  
        self.product_combo['values'] = [p[1] for p in products]
        self.product_price_map = {p[1]: p[2] for p in products}

    def add(self):
        product_name = self.product_combo.get()
        if not product_name:
            messagebox.showerror("Ошибка", "Выберите продукт")
            return
        try:
            qty = int(self.qty_entry.get())
            if qty <= 0:
                raise ValueError
        except:
            messagebox.showerror("Ошибка", "Количество должно быть положительным целым числом")
            return
        price_str = self.price_entry.get().strip()
        if price_str:
            try:
                price = float(price_str)
                if price < 0:
                    raise ValueError
            except:
                messagebox.showerror("Ошибка", "Цена должна быть неотрицательным числом")
                return
        else:
            price = self.product_price_map[product_name]
        # Найдём id продукта
        prod_id = None
        for pid, pname, _ in self.product_list:
            if pname == product_name:
                prod_id = pid
                break
        if prod_id is None:
            messagebox.showerror("Ошибка", "Продукт не найден")
            return
        self.callback(prod_id, product_name, qty, price)
        self.dialog.destroy()

# ---------- Главное окно ----------
class MainApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Управление заявками партнёров")
        self.root.geometry("1450x650")
        self.root.configure(bg="#FFFFFF")

        # Иконка
        try:
            self.root.iconbitmap("data/res/Новые технологии.ico")
        except:
            print('icon error')

        # Логотип
        try:
            img = Image.open("data/res/Новые технологии.png")
            img = img.resize((120, 120), Image.Resampling.LANCZOS)
            self.logo_img = ImageTk.PhotoImage(img)
            tk.Label(root, image=self.logo_img, bg="#FFFFFF").pack(pady=5)
        except:
            pass

        # Заголовок
        title = tk.Label(root, text="Список заявок партнёров", font=("Bahnschrift Light SemiCondensed", 18, "bold"),
                         bg="#FFFFFF", fg="#0C4882")
        title.pack(pady=10)

        # Таблица
        columns = ("id", "partner", "date", "status", "total")
        self.tree = ttk.Treeview(root, columns=columns, show="headings", height=15)
        self.tree.heading("id", text="№")
        self.tree.heading("partner", text="Партнёр")
        self.tree.heading("date", text="Дата")
        self.tree.heading("status", text="Статус")
        self.tree.heading("total", text="Сумма (руб)")
        self.tree.column("id", width=50)
        self.tree.column("partner", width=250)
        self.tree.column("date", width=150)
        self.tree.column("status", width=120)
        self.tree.column("total", width=120)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        # Кнопки
        btn_frame = tk.Frame(root, bg="#FFFFFF")
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="Добавить заявку", command=self.add_order,
                  bg="#0C4882", fg="white", font=("Bahnschrift Light SemiCondensed", 10)).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Редактировать выбранную", command=self.edit_order,
                  bg="#0C4882", fg="white", font=("Bahnschrift Light SemiCondensed", 10)).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Удалить выбранную", command=self.delete_order,
                  bg="#BBDCFA", fg="#0C4882", font=("Bahnschrift Light SemiCondensed", 10)).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Показать продукцию", command=self.show_products,
                  bg="#0C4882", fg="white", font=("Bahnschrift Light SemiCondensed", 10)).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Предложить продукцию", command=self.suggest_products,
                  bg="#0C4882", fg="white", font=("Bahnschrift Light SemiCondensed", 10)).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Обновить список", command=self.load_orders,
                  bg="#BBDCFA", fg="#0C4882", font=("Bahnschrift Light SemiCondensed", 10)).pack(side=tk.LEFT, padx=5)
        
        # ToolTip(btn_edit, "Редактировать выбранную заявку")
        # ToolTip(btn_show, "Показать продукцию в заявке")
        # ToolTip(btn_refresh, "Обновить список заявок")

        self.load_orders()

    def delete_order(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите заявку для удаления")
            return
        order_id = self.tree.item(selected[0])['values'][0]
        
        # Подтверждение удаления
        if messagebox.askyesno("Подтверждение", f"Удалить заявку №{order_id}?\nЭто действие необратимо.", icon='warning'):
            try:
                conn = get_connection()
                cursor = conn.cursor()
                # Удаляем заявку (каскадно удалятся связанные OrderProducts благодаря ON DELETE CASCADE)
                cursor.execute("DELETE FROM Orders WHERE Id = ?", (order_id,))
                if cursor.rowcount == 0:
                    messagebox.showerror("Ошибка", "Заявка не найдена")
                else:
                    conn.commit()
                    messagebox.showinfo("Успех", "Заявка удалена")
                    self.load_orders()  # обновляем список
                conn.close()
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось удалить заявку: {e}")

    def suggest_products(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите заявку, чтобы предложить продукцию партнёру")
            return
        values = self.tree.item(selected[0])['values']
        partner_name = values[1]  # второй столбец - название партнёра
        # Чтобы получить partner_id, нужно сделать отдельный запрос
        order_id = values[0]
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT PartnerId FROM Orders WHERE Id = ?", (order_id,))
            row = cursor.fetchone()
            conn.close()
            if row:
                partner_id = row[0]
                SuggestedProductsWindow(self.root, partner_id, partner_name)
            else:
                messagebox.showerror("Ошибка", "Партнёр не найден")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось получить данные: {e}")

    def load_orders(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT o.Id, p.Name, o.OrderDate, o.Status, o.TotalCost
                FROM Orders o
                JOIN Partners p ON o.PartnerId = p.Id
                ORDER BY o.OrderDate DESC
            """)
            for row in cursor.fetchall():
                self.tree.insert("", tk.END, values=(
                    row[0], row[1], row[2].strftime("%Y-%m-%d %H:%M"), row[3],
                    f"{row[4]:.2f}" if row[4] else "0.00"
                ))
            conn.close()
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить заявки: {e}")

    def add_order(self):
        OrderEditWindow(self.root, self.load_orders)

    def edit_order(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите заявку для редактирования")
            return
        order_id = self.tree.item(selected[0])['values'][0]
        OrderEditWindow(self.root, self.load_orders, order_id)

    def show_products(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите заявку")
            return
        order_id = self.tree.item(selected[0])['values'][0]
        ProductsViewWindow(self.root, order_id)

if __name__ == "__main__":
    root = tk.Tk()
    app = MainApp(root)
    root.mainloop()