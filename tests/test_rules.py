"""Запуск: python -m unittest discover -s tests -v"""
import unittest
from decimal import Decimal
from src.repository import discounted_price, parse_positive_quantity, group_cart_lines, ValidationError
from src.ui import safe_image_path, format_money


class RuleTests(unittest.TestCase):
    def test_discount_when_no_orders(self):
        self.assertEqual(discounted_price('1000', False), Decimal('750.00'))

    def test_no_discount_after_order(self):
        self.assertEqual(discounted_price('1000', True), Decimal('1000.00'))

    def test_discount_rounding(self):
        self.assertEqual(discounted_price('99.99', False), Decimal('74.99'))

    def test_money_display(self):
        self.assertEqual(format_money(Decimal('12250.5')), '12 250,50 ₽')

    def test_positive_quantity(self):
        self.assertEqual(parse_positive_quantity('12'), 12)
        self.assertEqual(parse_positive_quantity(1), 1)

    def test_invalid_quantity(self):
        for value in ('0','-1','1.5','2a','', ' 2', '1e3','1_000','999999999'):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    parse_positive_quantity(value)

    def test_cart_grouping(self):
        self.assertEqual(group_cart_lines([
            {'product_id':1,'size_id':2,'quantity':2},
            {'product_id':1,'size_id':2,'quantity':3},
            {'product_id':3,'size_id':4,'quantity':1},
        ]), [(1,2,5),(3,4,1)])

    def test_cart_cannot_be_empty(self):
        with self.assertRaises(ValidationError):
            group_cart_lines([])

    def test_prevent_path_traversal(self):
        self.assertTrue(str(safe_image_path('../../secrets.txt')).endswith('resources/picture.png'))

    def test_placeholder_for_missing_file(self):
        self.assertTrue(safe_image_path('resources/does_not_exist.png').is_file())


if __name__ == '__main__':
    unittest.main()
