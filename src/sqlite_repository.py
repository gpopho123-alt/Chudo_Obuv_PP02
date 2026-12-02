"""SQLite-режим для демонстрации без PostgreSQL (учебный, локальный)."""
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
import json
import sqlite3

from src.config import PROJECT_ROOT
from src.repository import ValidationError, discounted_price, group_cart_lines


def previous_month_bounds(today=None):
    """Первый день прошлого и текущего календарных месяцев."""
    today = today or date.today()
    current = today.replace(day=1)
    previous = date(current.year - 1, 12, 1) if current.month == 1 else date(current.year, current.month - 1, 1)
    return previous.isoformat(), current.isoformat()


class SQLiteShoeRepository:
    def __init__(self, path=None):
        self.path = Path(path) if path else PROJECT_ROOT / 'data' / 'chudo_obuv.sqlite3'
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        conn = sqlite3.connect(str(self.path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA busy_timeout=10000')
        return conn

    @contextmanager
    def _cursor(self):
        connection = self._connect()
        try:
            yield connection
        finally:
            connection.close()

    @contextmanager
    def _transaction(self):
        """BEGIN IMMEDIATE: параллельные покупки ждут завершения транзакции."""
        connection = self._connect()
        try:
            connection.execute('BEGIN IMMEDIATE')
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self):
        """При первом запуске создаём БД и учебный каталог, позже данные сохраняются."""
        with self._transaction() as db:
            schema = (PROJECT_ROOT / 'db' / '01_sqlite_schema.sql').read_text(encoding='utf-8')
            # Отдельные операторы не разрывают открытую транзакцию.
            for statement in schema.split(';'):
                sql = statement.strip()
                if sql:
                    db.execute(sql)
            if db.execute('SELECT COUNT(*) FROM users').fetchone()[0]:
                return
            # Тестовая база. При следующих запусках не сбрасываем заказы пользователя.
            db.executemany('INSERT INTO roles(code,name) VALUES (?,?)', [
                ('admin','Администратор'),('manager','Менеджер'),('user','Покупатель')
            ])
            db.executemany('INSERT INTO users(login,full_name,role_id) VALUES (?,?,?)', [
                ('admin','Иванова Анна Сергеевна',1),
                ('manager','Петров Максим Игоревич',2),
                ('user','Смирнова Елена Андреевна',3),
                ('user2','Кузнецов Артём Павлович',3),
            ])
            db.executemany('INSERT INTO sizes(size_label,sort_order) VALUES (?,?)',
                           [(str(size),size) for size in range(36,46)])
            products = json.loads((PROJECT_ROOT / 'db' / 'seed_products.json').read_text(encoding='utf-8'))
            db.executemany('''INSERT INTO products(sku,category,name,manufacturer,
                             composition,description,price,image_path)
                             VALUES (?,?,?,?,?,?,?,?)''', products)
            # Создаём размеры 38–40 для чётных товаров и 40–42 для нечётных.
            for product_id in range(1,len(products)+1):
                for size in (range(38,41) if product_id % 2 == 0 else range(40,43)):
                    if products[product_id-1][0] == 'CO-004':
                        qty = 1 if size == 39 else 0
                    elif products[product_id-1][0] == 'CO-013':
                        qty = 0
                    elif products[product_id-1][0] == 'CO-015':
                        qty = 1
                    else:
                        qty = 3 + (product_id+size)%7
                    db.execute('INSERT INTO stock_items(product_id,size_id,quantity) VALUES (?,?,?)',
                               (product_id,size-35,qty))
            prev_start, _ = previous_month_bounds()
            previous_order_date = date.fromisoformat(prev_start).replace(day=11).isoformat()
            db.execute('INSERT INTO orders(user_id,order_date) VALUES (?,?)', (3,previous_order_date))
            db.executemany('''INSERT INTO order_items(order_id,product_id,size_id,quantity,unit_price)
                              VALUES (?,?,?,?,?)''',[(1,1,5,1,4590),(1,2,4,1,6490)])
            db.execute('UPDATE stock_items SET quantity=quantity-1 WHERE product_id=1 AND size_id=5')
            db.execute('UPDATE stock_items SET quantity=quantity-1 WHERE product_id=2 AND size_id=4')

    def test_connection(self):
        with self._cursor() as db:
            return db.execute('SELECT 1').fetchone()[0] == 1

    def list_users(self):
        with self._cursor() as db:
            return [dict(row) for row in db.execute('''
                SELECT u.id,u.login,u.full_name,r.code AS role
                FROM users u JOIN roles r ON r.id=u.role_id ORDER BY u.full_name
            ''').fetchall()]

    def get_user(self, login):
        login = str(login).strip()
        if not login:
            raise ValidationError('Введите логин.')
        with self._cursor() as db:
            row = db.execute('''SELECT u.id,u.login,u.full_name,r.code AS role
                FROM users u JOIN roles r ON r.id=u.role_id
                WHERE lower(u.login)=lower(?)''',(login,)).fetchone()
        if row is None:
            raise ValidationError('Пользователь с таким логином не найден.')
        return dict(row)

    def _has_previous_orders(self, db, product_id):
        start, end = previous_month_bounds()
        return bool(db.execute('''SELECT 1 FROM order_items oi
            JOIN orders o ON o.id=oi.order_id
            WHERE oi.product_id=? AND o.order_date>=? AND o.order_date<? LIMIT 1''',
            (product_id,start,end)).fetchone())

    def list_products(self):
        with self._cursor() as db:
            rows = db.execute('''SELECT p.id,p.sku,p.category,p.name,p.manufacturer,
                p.composition,p.description,p.price,p.image_path,
                COALESCE(SUM(si.quantity),0) AS stock
                FROM products p LEFT JOIN stock_items si ON si.product_id=p.id
                GROUP BY p.id ORDER BY p.name,p.id''').fetchall()
            result = []
            for row in rows:
                item = dict(row)
                had_orders = self._has_previous_orders(db,item['id'])
                item['price'] = Decimal(str(item['price']))
                item['final_price'] = discounted_price(item['price'],had_orders)
                item['discount'] = not had_orders
                item['stock'] = int(item['stock'])
                result.append(item)
            return result

    def list_sizes_for_product(self, product_id):
        with self._cursor() as db:
            return [dict(row) for row in db.execute('''
                SELECT s.id AS size_id,s.size_label,si.quantity
                FROM sizes s JOIN stock_items si ON si.size_id=s.id AND si.product_id=?
                ORDER BY s.sort_order,s.id''',(product_id,)).fetchall()]

    def list_orders(self):
        with self._cursor() as db:
            rows = db.execute('''SELECT o.id,o.order_date,o.created_at,u.full_name,u.login,
                COALESCE(SUM(oi.quantity*oi.unit_price),0) AS total_price,
                COALESCE(SUM(oi.quantity),0) AS total_quantity
                FROM orders o JOIN users u ON u.id=o.user_id
                LEFT JOIN order_items oi ON oi.order_id=o.id
                GROUP BY o.id,u.id ORDER BY o.order_date DESC,o.id DESC''').fetchall()
        return [dict(row) for row in rows]

    def list_order_items(self, order_id):
        with self._cursor() as db:
            return [dict(row) for row in db.execute('''
                SELECT oi.id,oi.product_id,p.name,s.size_label,oi.quantity,oi.unit_price,
                oi.quantity*oi.unit_price AS total_price
                FROM order_items oi JOIN products p ON p.id=oi.product_id
                JOIN sizes s ON s.id=oi.size_id WHERE oi.order_id=? ORDER BY oi.id''',
                (order_id,)).fetchall()]

    def create_order(self, user_id, lines):
        if int(user_id) < 1:
            raise ValidationError('Не выбран покупатель.')
        grouped = group_cart_lines(lines)
        with self._transaction() as db:
            if db.execute('SELECT id FROM users WHERE id=?',(user_id,)).fetchone() is None:
                raise ValidationError('Покупатель не найден.')
            validated = []
            for product_id,size_id,qty in grouped:
                row = db.execute('''SELECT si.quantity AS available,p.price
                    FROM stock_items si JOIN products p ON p.id=si.product_id
                    WHERE si.product_id=? AND si.size_id=?''',(product_id,size_id)).fetchone()
                if row is None:
                    raise ValidationError('Товар или размер отсутствует на складе.')
                if row['available'] < qty:
                    raise ValidationError(f'Недостаточно товара на складе: доступно {row["available"]}, запрошено {qty}.')
                price = discounted_price(row['price'],self._has_previous_orders(db,product_id))
                validated.append((product_id,size_id,qty,price))
            cursor = db.execute('INSERT INTO orders(user_id,order_date) VALUES (?,?)',
                                (user_id,date.today().isoformat()))
            order_id = cursor.lastrowid
            for product_id,size_id,qty,price in validated:
                db.execute('''INSERT INTO order_items(order_id,product_id,size_id,quantity,unit_price)
                    VALUES (?,?,?,?,?)''',(order_id,product_id,size_id,qty,str(price)))
                result = db.execute('''UPDATE stock_items SET quantity=quantity-?
                    WHERE product_id=? AND size_id=? AND quantity>=?''',
                    (qty,product_id,size_id,qty))
                if result.rowcount != 1:
                    raise ValidationError('Остаток изменился. Заказ отменён, повторите попытку.')
        return order_id

    def delete_order(self, order_id):
        with self._transaction() as db:
            if db.execute('SELECT 1 FROM orders WHERE id=?',(order_id,)).fetchone() is None:
                raise ValidationError('Заказ не найден.')
            lines = db.execute('''SELECT product_id,size_id,quantity FROM order_items
                WHERE order_id=? ORDER BY product_id,size_id''',(order_id,)).fetchall()
            for item in lines:
                cursor = db.execute('''UPDATE stock_items SET quantity=quantity+?
                    WHERE product_id=? AND size_id=?''',
                    (item['quantity'],item['product_id'],item['size_id']))
                if cursor.rowcount != 1:
                    raise ValidationError('Не найден остаток для возврата товара.')
            db.execute('DELETE FROM orders WHERE id=?',(order_id,))

    def delete_order_item(self, item_id):
        with self._transaction() as db:
            item = db.execute('''SELECT order_id,product_id,size_id,quantity
                FROM order_items WHERE id=?''',(item_id,)).fetchone()
            if item is None:
                raise ValidationError('Позиция уже удалена.')
            cursor = db.execute('''UPDATE stock_items SET quantity=quantity+?
                WHERE product_id=? AND size_id=?''',
                (item['quantity'],item['product_id'],item['size_id']))
            if cursor.rowcount != 1:
                raise ValidationError('Не найден остаток для возврата товара.')
            order_id = item['order_id']
            db.execute('DELETE FROM order_items WHERE id=?',(item_id,))
            if db.execute('SELECT count(*) FROM order_items WHERE order_id=?',
                          (order_id,)).fetchone()[0] == 0:
                db.execute('DELETE FROM orders WHERE id=?',(order_id,))
        return order_id

    def update_order_date(self, order_id, new_date):
        try:
            parsed_date = date.fromisoformat(str(new_date)).isoformat()
        except (ValueError,TypeError) as error:
            raise ValidationError('Дата должна быть формата ГГГГ-ММ-ДД.') from error
        with self._transaction() as db:
            cursor = db.execute('UPDATE orders SET order_date=? WHERE id=?',(parsed_date,order_id))
            if cursor.rowcount != 1:
                raise ValidationError('Заказ не найден.')
