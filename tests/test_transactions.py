"""Тесты транзакций на имитации PostgreSQL (без внешнего сервера)."""
from copy import deepcopy
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
import unittest

from src.repository import ShoeRepository, ValidationError


class FakeCursor:
    def __init__(self, state):
        self.state = state
        self.one = None
        self.all_rows = []

    def fetchone(self):
        return self.one

    def fetchall(self):
        return self.all_rows

    def execute(self, query, parameters=None):
        sql = ' '.join(query.lower().split())
        params = parameters or ()
        self.one = None
        self.all_rows = []
        if 'select id from users where id=' in sql:
            self.one = {'id': params[0]} if params[0] in self.state['users'] else None
        elif 'from stock_items si join products p' in sql and 'for update' in sql:
            key = (params[0],params[1])
            item = self.state['stock'].get(key)
            if item is not None:
                self.one = {'available': item,
                            'price': self.state['price'][params[0]],
                            'had_orders_previous_month': self.state['ordered_prev'].get(params[0], False)}
        elif sql.startswith('insert into orders'):
            order_id = self.state['next_order']
            self.state['next_order'] += 1
            self.state['orders'][order_id] = {'user_id':params[0], 'order_date': date.today()}
            self.one = {'id': order_id}
        elif sql.startswith('insert into order_items'):
            if self.state.get('fail_insertion'):
                raise RuntimeError('Имитация обрыва БД во время записи позиции')
            item_id = self.state['next_item']
            self.state['next_item'] += 1
            self.state['items'][item_id] = {'id':item_id,'order_id':params[0],
                'product_id':params[1], 'size_id':params[2], 'quantity':params[3], 'unit_price':params[4]}
        elif sql.startswith('update stock_items set quantity=quantity-'):
            key = (params[1],params[2])
            if self.state['stock'].get(key, -1) >= params[0]:
                self.state['stock'][key] -= params[0]
                self.one = {'id':1}
        elif sql.startswith('update stock_items set quantity=quantity+'):
            key = (params[1],params[2])
            if key in self.state['stock']:
                self.state['stock'][key] += params[0]
                self.one = {'id':1}
        elif sql.startswith('select id from orders where id='):
            self.one = {'id':params[0]} if params[0] in self.state['orders'] else None
        elif sql.startswith('select product_id, size_id, quantity from order_items'):
            self.all_rows = [dict(p) for p in self.state['items'].values()
                             if p['order_id']==params[0]]
        elif sql.startswith('select order_id from order_items'):
            p = self.state['items'].get(params[0])
            self.one = {'order_id':p['order_id']} if p else None
        elif sql.startswith('select product_id,size_id,quantity from order_items'):
            p = self.state['items'].get(params[0])
            self.one = p.copy() if p else None
        elif sql.startswith('delete from order_items where id='):
            self.state['items'].pop(params[0],None)
        elif sql.startswith('select count(*) as count from order_items'):
            self.one = {'count':sum(p['order_id']==params[0] for p in self.state['items'].values())}
        elif sql.startswith('delete from orders where id='):
            self.state['orders'].pop(params[0],None)
            self.state['items'] = {k:v for k,v in self.state['items'].items() if v['order_id']!=params[0]}
        elif sql.startswith('update orders set order_date='):
            if params[1] in self.state['orders']:
                self.state['orders'][params[1]]['order_date'] = params[0]
                self.one = {'id':params[1]}
        else:
            raise AssertionError('Имитация не знает SQL: '+sql[:170])


class InMemoryTransactions(ShoeRepository):
    def __init__(self):
        super().__init__()
        self.state = {
            'users': {3}, 'stock':{(1,40):5,(2,39):4},
            'price':{1:Decimal('1000'), 2:Decimal('2000')},
            'ordered_prev':{1:False, 2:True},
            'orders':{},'items':{},'next_order':1,'next_item':1,
        }

    @contextmanager
    def _transaction(self):
        snapshot = deepcopy(self.state)
        try:
            yield FakeCursor(self.state)
        except Exception:
            self.state = snapshot
            raise


class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.repo = InMemoryTransactions()

    def test_successful_purchase_decrements_stock_and_saves_price(self):
        order_id = self.repo.create_order(3, [
            {'product_id':1,'size_id':40,'quantity':2},
            {'product_id':2,'size_id':39,'quantity':1},
        ])
        self.assertEqual(order_id, 1)
        self.assertEqual(self.repo.state['stock'][(1,40)], 3)
        self.assertEqual(self.repo.state['stock'][(2,39)], 3)
        self.assertEqual([x['unit_price'] for x in self.repo.state['items'].values()],
                         [Decimal('750.00'),Decimal('2000.00')])

    def test_cannot_buy_beyond_stock(self):
        with self.assertRaises(ValidationError):
            self.repo.create_order(3,[{'product_id':1,'size_id':40,'quantity':6}])
        self.assertEqual(self.repo.state['orders'],{})
        self.assertEqual(self.repo.state['stock'][(1,40)],5)

    def test_duplicated_lines_cannot_exceed_stock(self):
        with self.assertRaises(ValidationError):
            self.repo.create_order(3,[
                {'product_id':1,'size_id':40,'quantity':3},
                {'product_id':1,'size_id':40,'quantity':3},
            ])

    def test_rollback_after_insert_failure(self):
        self.repo.state['fail_insertion'] = True
        with self.assertRaises(RuntimeError):
            self.repo.create_order(3,[{'product_id':1,'size_id':40,'quantity':2}])
        self.assertEqual(self.repo.state['orders'],{})
        self.assertEqual(self.repo.state['items'],{})
        self.assertEqual(self.repo.state['stock'][(1,40)], 5)

    def test_delete_order_restores_all_stock(self):
        order_id = self.repo.create_order(3,[{'product_id':1,'size_id':40,'quantity':2}])
        self.repo.delete_order(order_id)
        self.assertEqual(self.repo.state['stock'][(1,40)],5)
        self.assertFalse(self.repo.state['orders'])

    def test_admin_delete_item_last_position_deletes_order(self):
        self.repo.create_order(3,[{'product_id':1,'size_id':40,'quantity':1}])
        self.repo.delete_order_item(1)
        self.assertEqual(self.repo.state['stock'][(1,40)],5)
        self.assertFalse(self.repo.state['orders'])

    def test_admin_edit_date(self):
        order_id = self.repo.create_order(3,[{'product_id':1,'size_id':40,'quantity':1}])
        self.repo.update_order_date(order_id,'2026-11-29')
        self.assertEqual(self.repo.state['orders'][1]['order_date'],date(2026,11,29))

    def test_invalid_date_does_not_change_order(self):
        self.repo.create_order(3,[{'product_id':1,'size_id':40,'quantity':1}])
        with self.assertRaises(ValidationError):
            self.repo.update_order_date(1,'29.11.2026')
        self.assertEqual(self.repo.state['orders'][1]['order_date'],date.today())


if __name__ == '__main__':
    unittest.main()
