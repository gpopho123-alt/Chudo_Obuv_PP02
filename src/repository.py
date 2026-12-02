"""Работа с PostgreSQL. Изменения заказов выполняются в одной транзакции."""
from contextlib import closing, contextmanager
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from src.config import connection_settings


class ValidationError(ValueError):
    """Ожидаемая ошибка данных пользователя, подходящая для MessageBox."""


def discounted_price(price, had_orders_previous_month):
    """Если заказов за прошлый КАЛЕНДАРНЫЙ месяц нет, скидка 25 %."""
    value = Decimal(str(price))
    if not had_orders_previous_month:
        value *= Decimal('0.75')
    return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def parse_positive_quantity(raw):
    """Не разрешаем 0, минус, дробь, пробелы и текст вместо количества."""
    text = str(raw)
    if not text.isascii() or not text.isdigit() or not text or int(text) < 1:
        raise ValidationError('Количество должно быть целым положительным числом.')
    result = int(text)
    if result > 100000:
        raise ValidationError('Слишком большое количество.')
    return result


def group_cart_lines(lines):
    """Объединяем одинаковые пары товар+размер для корректной проверки склада."""
    if not lines:
        raise ValidationError('Корзина пуста.')
    grouped = {}
    for line in lines:
        product_id = int(line['product_id'])
        size_id = int(line['size_id'])
        if product_id < 1 or size_id < 1:
            raise ValidationError('Некорректный товар или размер.')
        quantity = parse_positive_quantity(line['quantity'])
        key = (product_id, size_id)
        grouped[key] = grouped.get(key, 0) + quantity
        if grouped[key] > 100000:
            raise ValidationError('Слишком большое количество.')
    return sorted(((key[0], key[1], quantity) for key, quantity in grouped.items()))


class ShoeRepository:
    def __init__(self, connection_factory=None):
        self.connection_factory = connection_factory

    def _connect(self):
        if self.connection_factory is not None:
            return self.connection_factory()
        import psycopg2
        return psycopg2.connect(**connection_settings())

    @contextmanager
    def _cursor(self):
        """Считывание данных: закрываем cursor/connection, rollback при ошибке."""
        from psycopg2.extras import RealDictCursor
        with closing(self._connect()) as conn:
            with conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                    yield cursor

    @contextmanager
    def _transaction(self):
        """Любая ошибка внутри with автоматически вызывает rollback."""
        from psycopg2.extras import RealDictCursor
        with closing(self._connect()) as conn:
            with conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                    yield cursor

    def test_connection(self):
        with self._cursor() as cur:
            cur.execute('SELECT 1 AS ok')
            return cur.fetchone()['ok'] == 1

    def list_users(self):
        with self._cursor() as cur:
            cur.execute('''
                SELECT u.id, u.login, u.full_name, r.code AS role
                FROM users u JOIN roles r ON r.id=u.role_id
                ORDER BY u.full_name
            ''')
            return [dict(row) for row in cur.fetchall()]

    def get_user(self, login):
        login = login.strip()
        if not login:
            raise ValidationError('Введите логин.')
        with self._cursor() as cur:
            cur.execute('''
                SELECT u.id, u.login, u.full_name, r.code AS role
                FROM users u JOIN roles r ON r.id=u.role_id
                WHERE lower(u.login)=lower(%s)
            ''', (login,))
            row = cur.fetchone()
        if row is None:
            raise ValidationError('Пользователь с таким логином не найден.')
        return dict(row)

    def list_products(self):
        """Заказы прошлого месяца: с первого числа по первое число текущего."""
        with self._cursor() as cur:
            cur.execute('''
                SELECT p.id, p.sku, p.category, p.name, p.manufacturer,
                       p.composition, p.description, p.price, p.image_path,
                       COALESCE(st.total_quantity, 0) AS stock,
                       EXISTS (
                           SELECT 1 FROM order_items oi
                           JOIN orders o ON o.id=oi.order_id
                           WHERE oi.product_id=p.id
                             AND o.order_date >=
                                 (date_trunc('month', CURRENT_DATE) - INTERVAL '1 month')::date
                             AND o.order_date < date_trunc('month', CURRENT_DATE)::date
                       ) AS had_orders_previous_month
                FROM products p
                LEFT JOIN (
                    SELECT product_id, SUM(quantity) AS total_quantity
                    FROM stock_items GROUP BY product_id
                ) st ON st.product_id=p.id
                ORDER BY p.name, p.id
            ''')
            rows = cur.fetchall()
        products = []
        for row in rows:
            product = dict(row)
            product['final_price'] = discounted_price(
                product['price'], product['had_orders_previous_month']
            )
            product['discount'] = not product['had_orders_previous_month']
            product['stock'] = int(product['stock'])
            products.append(product)
        return products

    def list_sizes_for_product(self, product_id):
        with self._cursor() as cur:
            cur.execute('''
                SELECT s.id AS size_id, s.size_label,
                       COALESCE(si.quantity, 0) AS quantity
                FROM sizes s
                JOIN stock_items si ON si.size_id=s.id AND si.product_id=%s
                ORDER BY s.sort_order, s.id
            ''', (product_id,))
            return [dict(row) for row in cur.fetchall()]

    def list_orders(self):
        with self._cursor() as cur:
            cur.execute('''
                SELECT o.id, o.order_date, o.created_at, u.full_name, u.login,
                       COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS total_price,
                       COALESCE(SUM(oi.quantity), 0) AS total_quantity
                FROM orders o
                JOIN users u ON u.id=o.user_id
                LEFT JOIN order_items oi ON oi.order_id=o.id
                GROUP BY o.id, u.id
                ORDER BY o.order_date DESC, o.id DESC
            ''')
            return [dict(row) for row in cur.fetchall()]

    def list_order_items(self, order_id):
        with self._cursor() as cur:
            cur.execute('''
                SELECT oi.id, oi.product_id, p.name, s.size_label,
                       oi.quantity, oi.unit_price,
                       oi.quantity * oi.unit_price AS total_price
                FROM order_items oi
                JOIN products p ON p.id=oi.product_id
                JOIN sizes s ON s.id=oi.size_id
                WHERE oi.order_id=%s
                ORDER BY oi.id
            ''', (order_id,))
            return [dict(row) for row in cur.fetchall()]

    def create_order(self, user_id, lines):
        """Атомарная покупка. FOR UPDATE защищает от двойной продажи пар."""
        if int(user_id) < 1:
            raise ValidationError('Не выбран покупатель.')
        grouped_lines = group_cart_lines(lines)
        with self._transaction() as cur:
            cur.execute('SELECT id FROM users WHERE id=%s', (user_id,))
            if cur.fetchone() is None:
                raise ValidationError('Покупатель не найден.')

            validated = []
            # Одинаковый порядок блокировки строк снижает риск deadlock.
            for product_id, size_id, quantity in grouped_lines:
                cur.execute('''
                    SELECT si.quantity AS available, p.price,
                           EXISTS (
                               SELECT 1 FROM order_items oi
                               JOIN orders o ON o.id=oi.order_id
                               WHERE oi.product_id=p.id
                                 AND o.order_date >=
                                     (date_trunc('month', CURRENT_DATE) - INTERVAL '1 month')::date
                                 AND o.order_date < date_trunc('month', CURRENT_DATE)::date
                           ) AS had_orders_previous_month
                    FROM stock_items si
                    JOIN products p ON p.id=si.product_id
                    WHERE si.product_id=%s AND si.size_id=%s
                    FOR UPDATE OF si
                ''', (product_id, size_id))
                row = cur.fetchone()
                if row is None:
                    raise ValidationError('Товар или размер отсутствует на складе.')
                if row['available'] < quantity:
                    raise ValidationError(
                        f'Недостаточно товара на складе: доступно {row["available"]}, '
                        f'запрошено {quantity}.'
                    )
                unit_price = discounted_price(row['price'], row['had_orders_previous_month'])
                validated.append((product_id, size_id, quantity, unit_price))

            cur.execute('INSERT INTO orders(user_id) VALUES (%s) RETURNING id', (user_id,))
            order_id = cur.fetchone()['id']
            for product_id, size_id, quantity, unit_price in validated:
                cur.execute('''
                    INSERT INTO order_items(order_id, product_id, size_id,
                                            quantity, unit_price)
                    VALUES (%s,%s,%s,%s,%s)
                ''', (order_id, product_id, size_id, quantity, unit_price))
                cur.execute('''
                    UPDATE stock_items SET quantity=quantity-%s
                    WHERE product_id=%s AND size_id=%s AND quantity >= %s
                    RETURNING id
                ''', (quantity, product_id, size_id, quantity))
                if cur.fetchone() is None:
                    raise ValidationError('Остаток изменился. Заказ отменён, повторите попытку.')
        return order_id

    def delete_order(self, order_id):
        """Удаление заказа возвращает все пары на склад в одной транзакции."""
        with self._transaction() as cur:
            cur.execute('SELECT id FROM orders WHERE id=%s FOR UPDATE', (order_id,))
            if cur.fetchone() is None:
                raise ValidationError('Заказ не найден.')
            cur.execute('''
                SELECT product_id, size_id, quantity FROM order_items
                WHERE order_id=%s ORDER BY product_id,size_id FOR UPDATE
            ''', (order_id,))
            for row in cur.fetchall():
                cur.execute('''
                    UPDATE stock_items SET quantity=quantity+%s
                    WHERE product_id=%s AND size_id=%s RETURNING id
                ''', (row['quantity'], row['product_id'], row['size_id']))
                if cur.fetchone() is None:
                    raise ValidationError('Не найден остаток для возврата товара.')
            cur.execute('DELETE FROM orders WHERE id=%s', (order_id,))

    def delete_order_item(self, item_id):
        """Если удалена последняя позиция, пустой заказ удаляется целиком."""
        with self._transaction() as cur:
            cur.execute('SELECT order_id FROM order_items WHERE id=%s', (item_id,))
            item = cur.fetchone()
            if item is None:
                raise ValidationError('Позиция уже удалена.')
            order_id = item['order_id']
            cur.execute('SELECT id FROM orders WHERE id=%s FOR UPDATE', (order_id,))
            if cur.fetchone() is None:
                raise ValidationError('Заказ уже удалён.')
            cur.execute('''
                SELECT product_id,size_id,quantity FROM order_items
                WHERE id=%s FOR UPDATE
            ''', (item_id,))
            row = cur.fetchone()
            if row is None:
                raise ValidationError('Позиция уже удалена.')
            cur.execute('''
                UPDATE stock_items SET quantity=quantity+%s
                WHERE product_id=%s AND size_id=%s RETURNING id
            ''', (row['quantity'], row['product_id'], row['size_id']))
            if cur.fetchone() is None:
                raise ValidationError('Не найден остаток для возврата товара.')
            cur.execute('DELETE FROM order_items WHERE id=%s', (item_id,))
            cur.execute('SELECT count(*) AS count FROM order_items WHERE order_id=%s', (order_id,))
            if cur.fetchone()['count'] == 0:
                cur.execute('DELETE FROM orders WHERE id=%s', (order_id,))
        return order_id

    def update_order_date(self, order_id, new_date):
        """Изменение даты может повлиять на скидку в каталоге."""
        try:
            parsed_date = date.fromisoformat(str(new_date))
        except (ValueError, TypeError) as error:
            raise ValidationError('Дата должна быть формата ГГГГ-ММ-ДД.') from error
        with self._transaction() as cur:
            cur.execute('UPDATE orders SET order_date=%s WHERE id=%s RETURNING id',
                        (parsed_date, order_id))
            if cur.fetchone() is None:
                raise ValidationError('Заказ не найден.')
