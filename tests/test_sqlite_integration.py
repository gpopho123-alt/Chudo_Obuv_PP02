"""Проверки на настоящем SQLite: создаём изолированную временную БД."""
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from src.sqlite_repository import SQLiteShoeRepository, previous_month_bounds
from src.repository import ValidationError


class SQLiteIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'test.sqlite3'
        self.repo = SQLiteShoeRepository(self.path)

    def test_seed_and_roles(self):
        self.assertTrue(self.repo.test_connection())
        self.assertEqual(len(self.repo.list_products()),16)
        self.assertEqual(len(self.repo.list_users()),4)
        self.assertEqual(self.repo.get_user('ADMIN')['role'],'admin')
        self.assertEqual(len(self.repo.list_orders()),1)

    def test_discount_previous_calendar_month(self):
        by_sku = {p['sku']:p for p in self.repo.list_products()}
        self.assertFalse(by_sku['CO-001']['discount'])
        self.assertTrue(by_sku['CO-003']['discount'])
        self.assertEqual(by_sku['CO-003']['final_price'],by_sku['CO-003']['price']*Decimal('0.75'))

    def test_buy_persist_delete_restore(self):
        p = next(p for p in self.repo.list_products() if p['sku']=='CO-001')
        size = self.repo.list_sizes_for_product(p['id'])[0]
        old = size['quantity']
        order_id = self.repo.create_order(3,[{'product_id':p['id'],'size_id':size['size_id'],'quantity':2}])
        self.assertEqual(self.repo.list_sizes_for_product(p['id'])[0]['quantity'],old-2)
        self.assertEqual(len(self.repo.list_order_items(order_id)),1)
        reopened = SQLiteShoeRepository(self.path)
        self.assertTrue(any(x['id']==order_id for x in reopened.list_orders()))
        reopened.delete_order(order_id)
        self.assertEqual(self.repo.list_sizes_for_product(p['id'])[0]['quantity'],old)

    def test_atomic_rollback_on_invalid_second_line(self):
        products = self.repo.list_products()
        a = next(p for p in products if p['sku']=='CO-001')
        b = next(p for p in products if p['sku']=='CO-004')
        first_size = self.repo.list_sizes_for_product(a['id'])[0]
        second_size = self.repo.list_sizes_for_product(b['id'])[0]
        stock_before = first_size['quantity']
        orders_before = len(self.repo.list_orders())
        with self.assertRaises(ValidationError):
            self.repo.create_order(3,[
                {'product_id':a['id'],'size_id':first_size['size_id'],'quantity':1},
                {'product_id':b['id'],'size_id':second_size['size_id'],'quantity':99},
            ])
        self.assertEqual(self.repo.list_sizes_for_product(a['id'])[0]['quantity'],stock_before)
        self.assertEqual(len(self.repo.list_orders()),orders_before)

    def test_rollback_after_database_write_failure(self):
        p = next(p for p in self.repo.list_products() if p['sku']=='CO-001')
        size = self.repo.list_sizes_for_product(p['id'])[0]
        old_stock = size['quantity']
        old_orders = len(self.repo.list_orders())
        with self.repo._transaction() as db:
            db.execute("""CREATE TRIGGER fail_test_item BEFORE INSERT ON order_items
                BEGIN SELECT RAISE(ABORT, 'Сбой при сохранении'); END""")
        with self.assertRaises(Exception):
            self.repo.create_order(3,[{'product_id':p['id'], 'size_id':size['size_id'],'quantity':1}])
        self.assertEqual(len(self.repo.list_orders()),old_orders)
        self.assertEqual(self.repo.list_sizes_for_product(p['id'])[0]['quantity'],old_stock)

    def test_remove_single_line_and_change_date(self):
        p = next(p for p in self.repo.list_products() if p['sku']=='CO-001')
        size = self.repo.list_sizes_for_product(p['id'])[0]
        before = size['quantity']
        oid = self.repo.create_order(3,[{'product_id':p['id'],'size_id':size['size_id'],'quantity':1}])
        self.repo.update_order_date(oid,'2026-10-12')
        self.assertEqual(next(o for o in self.repo.list_orders() if o['id']==oid)['order_date'],'2026-10-12')
        iid = self.repo.list_order_items(oid)[0]['id']
        self.repo.delete_order_item(iid)
        self.assertEqual(self.repo.list_sizes_for_product(p['id'])[0]['quantity'],before)
        self.assertFalse(any(o['id']==oid for o in self.repo.list_orders()))

    def test_does_not_reset_db_on_restart(self):
        p = next(p for p in self.repo.list_products() if p['sku']=='CO-001')
        s = self.repo.list_sizes_for_product(p['id'])[0]
        before = s['quantity']
        self.repo.create_order(3,[{'product_id':p['id'],'size_id':s['size_id'],'quantity':1}])
        again = SQLiteShoeRepository(self.path)
        self.assertEqual(again.list_sizes_for_product(p['id'])[0]['quantity'],before-1)

    def test_month_transition_january(self):
        self.assertEqual(previous_month_bounds(date(2027,1,1)),('2026-12-01','2027-01-01'))


if __name__ == '__main__':
    unittest.main()
