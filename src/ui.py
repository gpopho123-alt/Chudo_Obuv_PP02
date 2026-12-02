"""Графический интерфейс Tkinter: каталог, корзина, заказы и роли."""
import tkinter as tk
from datetime import date
from decimal import Decimal
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

from PIL import Image, ImageTk

from src.config import PROJECT_ROOT
from src.repository import ValidationError, parse_positive_quantity


COLORS = {
    'navy': '#172b43', 'navy_soft': '#23415b', 'teal': '#087b82',
    'teal_light': '#e5f5f2', 'background': '#f5f7fb',
    'white': '#ffffff', 'muted': '#536475', 'red': '#ffe0e0',
}


def format_money(value):
    return f'{Decimal(str(value)):,.2f}'.replace(',', ' ').replace('.', ',') + ' ₽'


def safe_image_path(image_path):
    """Нельзя читать произвольный путь за пределами проекта."""
    if not image_path:
        return PROJECT_ROOT / 'resources' / 'picture.png'
    relative = Path(image_path)
    if relative.is_absolute() or '..' in relative.parts:
        return PROJECT_ROOT / 'resources' / 'picture.png'
    result = PROJECT_ROOT / relative
    if not result.is_file():
        return PROJECT_ROOT / 'resources' / 'picture.png'
    return result


class ShoeApp(tk.Tk):
    def __init__(self, repository):
        super().__init__()
        self.repo = repository
        self.current_user = None
        self.products = []
        self.product_map = {}
        self.cart = {}
        self.images = {}
        self.order_map = {}
        self.order_item_map = {}
        self.search_var = tk.StringVar()
        self.category_var = tk.StringVar(value='Все категории')
        self.sort_var = tk.StringVar(value='По названию')
        self.search_var.trace_add('write', lambda *_: self.apply_filters())
        self.category_var.trace_add('write', lambda *_: self.apply_filters())
        self.sort_var.trace_add('write', lambda *_: self.apply_filters())
        self.title('Чудо Обувь — Менеджер заказов')
        self.geometry('1250x800')
        self.minsize(890, 600)
        self.configure(background=COLORS['background'])
        self._configure_theme()
        self._build_header()
        self._build_tabs()
        self.reload_catalog()

    def _configure_theme(self):
        style = ttk.Style(self)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('TFrame', background=COLORS['background'])
        style.configure('TLabel', background=COLORS['background'],
                        foreground=COLORS['navy'], font=('Segoe UI', 10))
        style.configure('TButton', font=('Segoe UI', 10), padding=(12, 9))
        style.configure('Accent.TButton', background=COLORS['teal'],
                        foreground='white', font=('Segoe UI', 10, 'bold'))
        style.map('Accent.TButton', background=[('active', '#0a9197')])
        style.configure('Treeview', rowheight=70, font=('Segoe UI', 10),
                        background='white', fieldbackground='white')
        style.configure('Compact.Treeview', rowheight=36, font=('Segoe UI', 10),
                        background='white', fieldbackground='white')
        style.configure('Treeview.Heading', font=('Segoe UI', 10, 'bold'),
                        background='#e9eef4', foreground=COLORS['navy'])
        style.configure('TNotebook', background=COLORS['background'])
        style.configure('TNotebook.Tab', padding=(20, 12), font=('Segoe UI', 10, 'bold'))
        style.configure('TEntry', padding=7)
        style.configure('TCombobox', padding=6)

    def _build_header(self):
        self.header = tk.Frame(self, bg=COLORS['navy'], height=92)
        self.header.pack(fill='x')
        self.header.pack_propagate(False)
        left = tk.Frame(self.header, bg=COLORS['navy'])
        left.pack(side='left', padx=26, pady=14)
        tk.Label(left, text='ЧУДО ОБУВЬ', bg=COLORS['navy'], fg='white',
                 font=('Segoe UI', 22, 'bold')).pack(anchor='w')
        tk.Label(left, text='Менеджер заказов • учебная система',
                 bg=COLORS['navy'], fg='#aac8ce',
                 font=('Segoe UI', 10)).pack(anchor='w')
        self.header_right = tk.Frame(self.header, bg=COLORS['navy'])
        self.header_right.pack(side='right', padx=20)
        self._update_header()

    def _header_button(self, parent, text, command, secondary=False):
        background = COLORS['navy_soft'] if secondary else COLORS['teal']
        button = tk.Button(parent, text=text, command=command, bg=background,
                           fg='white', activebackground='#147f83', activeforeground='white',
                           relief='flat', cursor='hand2', font=('Segoe UI', 10, 'bold'),
                           padx=15, pady=9)
        button.pack(side='right', padx=(6, 0))
        return button

    def _update_header(self):
        for child in self.header_right.winfo_children():
            child.destroy()
        if self.current_user:
            self._header_button(self.header_right, 'Выйти', self.logout, True)
            self._header_button(self.header_right, f'Корзина ({len(self.cart)})',
                                self.open_cart)
            info = tk.Frame(self.header_right, bg=COLORS['navy'])
            info.pack(side='right', padx=13)
            tk.Label(info, text=self.current_user['full_name'], bg=COLORS['navy'],
                     fg='white', font=('Segoe UI', 10, 'bold')).pack(anchor='e')
            tk.Label(info, text=f"Роль: {self.current_user['role']}",
                     bg=COLORS['navy'], fg='#aac8ce',
                     font=('Segoe UI', 9)).pack(anchor='e')
        else:
            self._header_button(self.header_right, 'Войти', self.open_login)
            tk.Label(self.header_right, text='Гостевой просмотр',
                     bg=COLORS['navy'], fg='#aac8ce',
                     font=('Segoe UI', 10)).pack(side='right', padx=12)

    def _build_tabs(self):
        if hasattr(self, 'tabs'):
            self.tabs.destroy()
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill='both', expand=True, padx=22, pady=(16, 18))
        self.catalog_tab = ttk.Frame(self.tabs)
        self.tabs.add(self.catalog_tab, text='Каталог товаров')
        self._build_catalog_tab()
        if self._is_staff():
            self.orders_tab = ttk.Frame(self.tabs)
            self.tabs.add(self.orders_tab, text='Управление заказами')
            self._build_orders_tab()
            self.refresh_orders()

    def _build_catalog_tab(self):
        title_row = tk.Frame(self.catalog_tab, bg=COLORS['background'])
        title_row.pack(fill='x', pady=(10, 15))
        tk.Label(title_row, text='Каталог обуви', bg=COLORS['background'],
                 fg=COLORS['navy'], font=('Segoe UI', 19, 'bold')).pack(side='left')
        self.catalog_summary = tk.Label(title_row, text='', bg=COLORS['background'],
                                        fg=COLORS['muted'], font=('Segoe UI', 10))
        self.catalog_summary.pack(side='left', padx=16)
        ttk.Button(title_row, text='↻  Обновить', command=self.reload_catalog).pack(side='right')
        filters = ttk.Frame(self.catalog_tab)
        filters.pack(fill='x', pady=(0, 14))
        ttk.Label(filters, text='Поиск:').pack(side='left', padx=(0, 7))
        self.search_entry = ttk.Entry(filters, textvariable=self.search_var, width=29)
        self.search_entry.pack(side='left', padx=(0, 16))
        ttk.Label(filters, text='Категория:').pack(side='left', padx=(0, 7))
        self.category_combo = ttk.Combobox(filters, textvariable=self.category_var,
                                            state='readonly', width=19)
        self.category_combo['values'] = ['Все категории']
        self.category_combo.pack(side='left', padx=(0, 16))
        ttk.Label(filters, text='Сортировка:').pack(side='left', padx=(0, 7))
        self.sort_combo = ttk.Combobox(filters, textvariable=self.sort_var,
                                      state='readonly', width=19,
                                      values=['По названию', 'Цена ↑', 'Цена ↓'])
        self.sort_combo.pack(side='left')
        table_area = ttk.Frame(self.catalog_tab)
        table_area.pack(fill='both', expand=True)
        self.catalog_tree = ttk.Treeview(
            table_area, columns=('category', 'name', 'manufacturer', 'composition', 'price', 'stock'),
            show='tree headings', selectmode='browse'
        )
        columns = [
            ('#0', 'Фото', 94, False),
            ('category', 'Категория', 110, False),
            ('name', 'Модель', 225, True),
            ('manufacturer', 'Производитель', 148, False),
            ('composition', 'Состав', 178, True),
            ('price', 'Цена с учётом скидки', 170, False),
            ('stock', 'Пар', 65, False),
        ]
        for key, title, width, stretch in columns:
            self.catalog_tree.heading(key, text=title)
            self.catalog_tree.column(key, width=width, minwidth=55, stretch=stretch,
                                     anchor='center' if key in ('#0', 'stock') else 'w')
        self.catalog_tree.tag_configure('low_stock', background=COLORS['red'])
        self.catalog_tree.tag_configure('normal', background='white')
        scrollbar = ttk.Scrollbar(table_area, orient='vertical', command=self.catalog_tree.yview)
        self.catalog_tree.configure(yscrollcommand=scrollbar.set)
        self.catalog_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        self.catalog_tree.bind('<Double-1>', lambda *_: self.show_selected_product())
        bottom = ttk.Frame(self.catalog_tab)
        bottom.pack(fill='x', pady=(11, 0))
        ttk.Label(bottom, text='Красный фон — на складе ≤ 3 пар.  '
                               'Скидка 25% — если не было заказов в прошлом месяце.').pack(side='left')
        ttk.Button(bottom, text='Открыть карточку товара', style='Accent.TButton',
                   command=self.show_selected_product).pack(side='right')

    def reload_catalog(self):
        try:
            self.products = self.repo.list_products()
            self.product_map = {int(p['id']): p for p in self.products}
            choices = ['Все категории'] + sorted(set(p['category'] for p in self.products))
            self.category_combo['values'] = choices
            if self.category_var.get() not in choices:
                self.category_var.set('Все категории')
            self.apply_filters()
        except Exception as error:
            self.products = []
            self.product_map = {}
            self.apply_filters()
            self._error('Ошибка загрузки каталога', error)

    def _thumbnail(self, image_path, size=62):
        key = (image_path, size)
        if key not in self.images:
            try:
                with Image.open(safe_image_path(image_path)) as source:
                    image = source.convert('RGBA')
                    image.thumbnail((size, size), Image.Resampling.LANCZOS)
                    backdrop = Image.new('RGBA', (size, size), '#eaf2f4')
                    backdrop.alpha_composite(image, ((size-image.width)//2,
                                                   (size-image.height)//2))
                    self.images[key] = ImageTk.PhotoImage(backdrop.convert('RGB'))
            except (OSError, ValueError):
                self.images[key] = None
        return self.images[key]

    def apply_filters(self):
        if not hasattr(self, 'catalog_tree'):
            return
        category = self.category_var.get()
        term = self.search_var.get().strip().casefold()
        items = [p for p in self.products
                 if (category == 'Все категории' or p['category'] == category)
                 and (not term or term in p['name'].casefold()
                      or term in p['description'].casefold())]
        sort_name = self.sort_var.get()
        if sort_name == 'Цена ↑':
            items.sort(key=lambda product: (product['final_price'], product['name']))
        elif sort_name == 'Цена ↓':
            items.sort(key=lambda product: (-product['final_price'], product['name']))
        else:
            items.sort(key=lambda product: product['name'].casefold())
        self.catalog_tree.delete(*self.catalog_tree.get_children())
        for product in items:
            label = format_money(product['final_price'])
            if product['discount']:
                label += '  −25%'
            image = self._thumbnail(product.get('image_path'))
            self.catalog_tree.insert(
                '', 'end', iid=str(product['id']), text='', image=image,
                values=(product['category'], product['name'], product['manufacturer'],
                        product['composition'], label, product['stock']),
                tags=('low_stock',) if product['stock'] <= 3 else ('normal',)
            )
        self.catalog_summary.config(text=f'Показано моделей: {len(items)} / {len(self.products)}')

    def open_login(self):
        dialog = tk.Toplevel(self)
        dialog.title('Вход по логину')
        dialog.geometry('400x230')
        dialog.transient(self)
        dialog.grab_set()
        frame = ttk.Frame(dialog, padding=23)
        frame.pack(fill='both', expand=True)
        ttk.Label(frame, text='Авторизация', font=('Segoe UI', 16, 'bold')).pack(anchor='w')
        ttk.Label(frame, text='Введите логин (пароль по ТЗ не нужен).').pack(anchor='w', pady=(10, 7))
        login_var = tk.StringVar()
        entry = ttk.Entry(frame, textvariable=login_var, width=31)
        entry.pack(anchor='w')
        ttk.Label(frame, text='Тестовые: admin, manager, user, user2',
                  foreground=COLORS['muted']).pack(anchor='w', pady=8)

        def sign_in():
            try:
                self.current_user = self.repo.get_user(login_var.get())
                self.cart.clear()
                dialog.destroy()
                self._update_header()
                self._build_tabs()
                self.reload_catalog()
            except Exception as error:
                self._error('Не удалось войти', error, dialog)
        ttk.Button(frame, text='Войти', style='Accent.TButton',
                   command=sign_in).pack(anchor='e', pady=(7, 0))
        entry.bind('<Return>', lambda *_: sign_in())
        entry.focus_set()

    def logout(self):
        self.current_user = None
        self.cart.clear()
        self._update_header()
        self._build_tabs()
        self.reload_catalog()

    def _is_staff(self):
        return bool(self.current_user and self.current_user['role'] in ('admin','manager'))

    def _is_admin(self):
        return bool(self.current_user and self.current_user['role'] == 'admin')

    def show_selected_product(self):
        selected = self.catalog_tree.selection()
        if not selected:
            messagebox.showinfo('Каталог', 'Сначала выберите товар.', parent=self)
            return
        self.show_product_card(int(selected[0]))

    def show_product_card(self, product_id):
        product = self.product_map.get(product_id)
        if product is None:
            self._error('Каталог', 'Товар не найден. Обновите список.')
            return
        try:
            sizes = self.repo.list_sizes_for_product(product_id)
        except Exception as error:
            self._error('Не удалось получить размеры', error)
            return
        window = tk.Toplevel(self)
        window.title(product['name'])
        window.geometry(f'620x520+{self.winfo_rootx()+max(30,(self.winfo_width()-620)//2)}'
                        f'+{self.winfo_rooty()+max(30,(self.winfo_height()-520)//2)}')
        window.transient(self)
        body = ttk.Frame(window, padding=24)
        body.pack(fill='both', expand=True)
        heading = ttk.Frame(body)
        heading.pack(fill='x')
        source = safe_image_path(product.get('image_path'))
        image = self._thumbnail(product.get('image_path'), 160)
        if image:
            visual = ttk.Label(heading, image=image)
            visual.image = image
            visual.pack(side='left', padx=(0, 22))
        right = ttk.Frame(heading)
        right.pack(side='left', fill='both', expand=True)
        ttk.Label(right, text=product['name'], font=('Segoe UI', 17, 'bold'),
                  wraplength=320).pack(anchor='w')
        ttk.Label(right, text=product['manufacturer']).pack(anchor='w', pady=5)
        ttk.Label(right, text=format_money(product['final_price']),
                  font=('Segoe UI', 16, 'bold'), foreground=COLORS['teal']).pack(anchor='w', pady=8)
        if product['discount']:
            ttk.Label(right, text='Скидка 25% • не было заказов в прошлом месяце',
                      foreground=COLORS['teal'], wraplength=300).pack(anchor='w')
        ttk.Separator(body).pack(fill='x', pady=17)
        ttk.Label(body, text=product['description'], wraplength=540,
                  font=('Segoe UI', 11)).pack(anchor='w')
        ttk.Label(body, text=f"Категория: {product['category']}   •   Состав: {product['composition']}",
                  wraplength=545).pack(anchor='w', pady=(10, 0))
        ttk.Label(body, text=f"Всего на складе: {product['stock']} пар").pack(anchor='w', pady=(4, 12))
        available = [s for s in sizes if int(s['quantity']) > 0]
        selection = ttk.Frame(body)
        selection.pack(anchor='w', fill='x')
        ttk.Label(selection, text='Размер:').grid(row=0, column=0, sticky='w')
        size_map = {f"{s['size_label']}  •  {s['quantity']} пар": s for s in available}
        size_var = tk.StringVar(value=next(iter(size_map), 'Нет в наличии'))
        size_box = ttk.Combobox(selection, state='readonly', values=list(size_map),
                                textvariable=size_var, width=24)
        size_box.grid(row=1, column=0, padx=(0, 20), pady=(4, 0))
        ttk.Label(selection, text='Количество:').grid(row=0, column=1, sticky='w')
        quantity_var = tk.StringVar(value='1')
        ttk.Spinbox(selection, textvariable=quantity_var, from_=1, to=100000,
                    width=10).grid(row=1, column=1, pady=(4, 0))

        def add_to_cart():
            if not self.current_user:
                messagebox.showwarning('Требуется вход',
                                       'Авторизуйтесь, чтобы оформить заказ.', parent=window)
                return
            if not size_map:
                messagebox.showwarning('Нет товара', 'Все размеры закончились.', parent=window)
                return
            try:
                size = size_map[size_var.get()]
                quantity = parse_positive_quantity(quantity_var.get())
                key = (product_id, int(size['size_id']))
                current = self.cart.get(key, {}).get('quantity', 0)
                if current + quantity > int(size['quantity']):
                    raise ValidationError(f"На складе доступно только {size['quantity']} пар.")
                self.cart[key] = {
                    'product_id': product_id, 'size_id': int(size['size_id']),
                    'name': product['name'], 'size_label': size['size_label'],
                    'quantity': current + quantity,
                    'unit_price': product['final_price'],
                }
                self._update_header()
                window.destroy()
                messagebox.showinfo('Корзина', 'Товар добавлен в корзину.', parent=self)
            except Exception as error:
                self._error('Не удалось добавить товар', error, window)

        add_button = ttk.Button(body, text='Добавить в корзину',
                                style='Accent.TButton', command=add_to_cart)
        add_button.pack(anchor='e', pady=(22, 0))
        if not available:
            add_button.configure(state='disabled')

    def open_cart(self):
        if not self.current_user:
            self.open_login()
            return
        window = tk.Toplevel(self)
        window.title('Оформление заказа')
        window.geometry(f'810x560+{self.winfo_rootx()+max(30,(self.winfo_width()-810)//2)}'
                        f'+{self.winfo_rooty()+max(30,(self.winfo_height()-560)//2)}')
        window.transient(self)
        body = ttk.Frame(window, padding=22)
        body.pack(fill='both', expand=True)
        ttk.Label(body, text='Корзина и оформление заказа',
                  font=('Segoe UI', 17, 'bold')).pack(anchor='w', pady=(0, 14))
        buyer_map = {}
        buyer_var = tk.StringVar()
        if self._is_staff():
            try:
                users = self.repo.list_users()
            except Exception as error:
                self._error('Покупатели', error, window)
                window.destroy()
                return
            buyer_map = {f"{item['full_name']} ({item['login']})": item['id'] for item in users}
            ttk.Label(body, text='Покупатель (менеджер может оформить заказ за клиента):').pack(anchor='w')
            buyer_box = ttk.Combobox(body, state='readonly', values=list(buyer_map),
                                     textvariable=buyer_var, width=64)
            buyer_box.pack(anchor='w', pady=(4, 12))
            for key, value in buyer_map.items():
                if value == self.current_user['id']:
                    buyer_var.set(key)
                    break
        tree = ttk.Treeview(body, columns=('size','quantity','price','total'), show='tree headings',
                            height=8, selectmode='browse', style='Compact.Treeview')
        tree.heading('#0', text='Товар')
        tree.column('#0', width=260)
        for key, caption, width in [('size','Размер',80), ('quantity','Кол-во',85),
                                    ('price','Цена',140), ('total','Сумма',140)]:
            tree.heading(key, text=caption)
            tree.column(key, width=width, anchor='center')
        tree.pack(fill='both', expand=True)
        total_var = tk.StringVar()
        ttk.Label(body, textvariable=total_var,
                  font=('Segoe UI', 13, 'bold')).pack(anchor='e', pady=10)

        def update_rows():
            tree.delete(*tree.get_children())
            total_sum = Decimal('0.00')
            for key, line in self.cart.items():
                row_total = line['unit_price'] * line['quantity']
                total_sum += row_total
                tree.insert('', 'end', iid=f'{key[0]}:{key[1]}', text=line['name'],
                            values=(line['size_label'],line['quantity'],
                                    format_money(line['unit_price']), format_money(row_total)))
            total_var.set('Итого (предварительно): ' + format_money(total_sum))

        def remove_line():
            selected = tree.selection()
            if selected:
                product_id, size_id = map(int, selected[0].split(':'))
                self.cart.pop((product_id, size_id), None)
                self._update_header()
                update_rows()

        def checkout():
            if not self.cart:
                messagebox.showwarning('Корзина', 'Добавьте хотя бы один товар.', parent=window)
                return
            user_id = buyer_map.get(buyer_var.get()) if self._is_staff() else self.current_user['id']
            if not user_id:
                messagebox.showwarning('Покупатель', 'Выберите покупателя.', parent=window)
                return
            if not messagebox.askyesno('Подтверждение',
                                       'Сохранить заказ и уменьшить остатки на складе?\n'
                                       'Итоговые цены будут пересчитаны по данным БД.', parent=window):
                return
            try:
                order_id = self.repo.create_order(user_id, list(self.cart.values()))
                self.cart.clear()
                self._update_header()
                window.destroy()
                self.reload_catalog()
                if self._is_staff():
                    self.refresh_orders()
                messagebox.showinfo('Заказ создан', f'Заказ №{order_id} сохранён в PostgreSQL.',
                                    parent=self)
            except Exception as error:
                self._error('Ошибка оформления — заказ отменён', error, window)
                self.reload_catalog()

        ttk.Label(body, text='Цена в корзине справочная: при покупке '
                             'сервер заново проверит цену и остаток.',
                  foreground=COLORS['muted']).pack(anchor='w', pady=7)
        buttons = ttk.Frame(body)
        buttons.pack(fill='x', pady=(8, 0))
        ttk.Button(buttons, text='Удалить позицию', command=remove_line).pack(side='left')
        ttk.Button(buttons, text='Оформить заказ', style='Accent.TButton',
                   command=checkout).pack(side='right')
        update_rows()

    def _build_orders_tab(self):
        top = ttk.Frame(self.orders_tab)
        top.pack(fill='x', pady=(12, 11))
        ttk.Label(top, text='Все заказы', font=('Segoe UI', 19, 'bold')).pack(side='left')
        ttk.Button(top, text='Создать заказ', style='Accent.TButton',
                   command=self.open_cart).pack(side='right', padx=(9, 0))
        ttk.Button(top, text='Обновить', command=self.refresh_orders).pack(side='right')
        self.order_tree = ttk.Treeview(self.orders_tab,
                                       columns=('date','client','count','total'),
                                       show='tree headings', height=7, style='Compact.Treeview')
        self.order_tree.heading('#0', text='Заказ №')
        self.order_tree.column('#0', width=90)
        for key, title, width in [('date','Дата',110), ('client','Покупатель',370),
                                   ('count','Пар',80), ('total','Сумма',160)]:
            self.order_tree.heading(key, text=title)
            self.order_tree.column(key, width=width, stretch=key == 'client')
        self.order_tree.pack(fill='x')
        self.order_tree.bind('<<TreeviewSelect>>', lambda *_: self.show_order_items())
        row_buttons = ttk.Frame(self.orders_tab)
        row_buttons.pack(fill='x', pady=(9, 14))
        ttk.Button(row_buttons, text='Удалить заказ и вернуть товар',
                   command=self.remove_selected_order).pack(side='left')
        if self._is_admin():
            ttk.Button(row_buttons, text='Изменить дату заказа',
                       command=self.edit_selected_order_date).pack(side='left', padx=9)
        ttk.Label(self.orders_tab, text='Состав выбранного заказа',
                  font=('Segoe UI', 13, 'bold')).pack(anchor='w', pady=(0, 7))
        self.order_items_tree = ttk.Treeview(self.orders_tab,
            columns=('size','qty','unit_price','total'), show='tree headings',
            height=5, style='Compact.Treeview')
        self.order_items_tree.heading('#0', text='Товар')
        self.order_items_tree.column('#0', width=340)
        for key, title, width in [('size','Размер',100), ('qty','Количество',120),
                                   ('unit_price','Цена за пару',130), ('total','Сумма',150)]:
            self.order_items_tree.heading(key, text=title)
            self.order_items_tree.column(key, width=width)
        self.order_items_tree.pack(fill='both', expand=True)
        if self._is_admin():
            ttk.Button(self.orders_tab, text='Удалить выбранную позицию из заказа',
                       command=self.remove_selected_order_item).pack(anchor='e', pady=8)

    def refresh_orders(self):
        if not self._is_staff() or not hasattr(self, 'order_tree'):
            return
        try:
            rows = self.repo.list_orders()
            self.order_map = {int(row['id']): row for row in rows}
            self.order_tree.delete(*self.order_tree.get_children())
            self.order_items_tree.delete(*self.order_items_tree.get_children())
            for item in rows:
                self.order_tree.insert('', 'end', iid=str(item['id']), text=str(item['id']),
                    values=(str(item['order_date']), item['full_name'],
                            item['total_quantity'], format_money(item['total_price'])))
        except Exception as error:
            self._error('Не удалось загрузить заказы', error)

    def show_order_items(self):
        if not hasattr(self, 'order_items_tree'):
            return
        self.order_items_tree.delete(*self.order_items_tree.get_children())
        selected = self.order_tree.selection()
        if not selected:
            return
        try:
            items = self.repo.list_order_items(int(selected[0]))
            self.order_item_map = {int(row['id']): row for row in items}
            for item in items:
                self.order_items_tree.insert('', 'end', iid=str(item['id']), text=item['name'],
                    values=(item['size_label'],item['quantity'],
                            format_money(item['unit_price']),format_money(item['total_price'])))
        except Exception as error:
            self._error('Не удалось показать состав заказа', error)

    def remove_selected_order(self):
        selected = self.order_tree.selection()
        if not selected:
            messagebox.showinfo('Заказы', 'Выберите заказ.', parent=self)
            return
        order_id = int(selected[0])
        if not messagebox.askyesno('Удаление заказа',
                                   f'Удалить заказ №{order_id} и вернуть все пары на склад?',
                                   parent=self):
            return
        try:
            self.repo.delete_order(order_id)
            self.refresh_orders()
            self.reload_catalog()
        except Exception as error:
            self._error('Не удалось удалить заказ', error)

    def edit_selected_order_date(self):
        if not self._is_admin():
            return
        selected = self.order_tree.selection()
        if not selected:
            messagebox.showinfo('Заказы', 'Выберите заказ.', parent=self)
            return
        order_id = int(selected[0])
        old_date = self.order_map[order_id]['order_date']
        new_date = simpledialog.askstring('Дата заказа',
             f'Новая дата для заказа №{order_id} (ГГГГ-ММ-ДД):',
             initialvalue=str(old_date), parent=self)
        if new_date is None:
            return
        try:
            self.repo.update_order_date(order_id, new_date)
            self.refresh_orders()
            self.reload_catalog()
        except Exception as error:
            self._error('Не удалось изменить дату', error)

    def remove_selected_order_item(self):
        if not self._is_admin():
            return
        selected = self.order_items_tree.selection()
        if not selected:
            messagebox.showinfo('Позиции', 'Выберите позицию заказа.', parent=self)
            return
        if not messagebox.askyesno('Удаление позиции',
                 'Удалить позицию и вернуть её количество на склад?\n'
                 'Если это последняя позиция, заказ тоже будет удалён.', parent=self):
            return
        try:
            self.repo.delete_order_item(int(selected[0]))
            self.refresh_orders()
            self.reload_catalog()
        except Exception as error:
            self._error('Не удалось удалить позицию', error)

    def _error(self, title, error, parent=None):
        messagebox.showerror(title, str(error), parent=parent or self)
