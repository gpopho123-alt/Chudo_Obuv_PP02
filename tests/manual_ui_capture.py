"""Только для демонстрационных скриншотов без сервера БД.
НЕ является интеграционным тестом PostgreSQL.
"""
import os
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.ui import ShoeApp
from PIL import ImageGrab

ROOT = Path(__file__).resolve().parents[1]
SCREEN = ROOT / 'docs' / 'screenshots'


class SampleRepository:
    def __init__(self):
        names = [
            ('Кроссовки','Кроссовки «Город»','Чудо Обувь','Текстиль, резина','sneaker_blue',4590),
            ('Ботинки','Ботинки «Север»','Чудо Обувь','Экокожа, мех','boot_brown',6490),
            ('Туфли','Туфли «Классика»','Чудо Обувь','Натуральная кожа','shoe_black',7990),
            ('Кеды','Кеды «Стрит»','Чудо Обувь','Хлопок, резина','sneaker_purple',3290),
            ('Кроссовки','Кроссовки «Спринт»','RunStep','Сетка, ЭВА','sneaker_orange',5290),
            ('Сандалии','Сандалии «Лето»','Чудо Обувь','Текстиль','sandal_green',2490),
            ('Ботинки','Ботинки «Трек»','MountainWay','Нубук, резина','boot_green',8990),
            ('Туфли','Туфли «Элегант»','Чудо Обувь','Экокожа','shoe_red',5490),
            ('Кроссовки','Кроссовки «Моно»','StepLab','Текстиль','sneaker_gray',3890),
            ('Кеды','Кеды «Вектор»','StreetFox','Канвас','sneaker_red',3190),
            ('Ботинки','Ботинки «Графит»','Чудо Обувь','Экокожа, флис','boot_dark',6990),
            ('Сандалии','Сандалии «Бриз»','SummerWalk','Синтетика','sandal_blue',2690),
            ('Туфли','Туфли «Офис»','StepLab','Кожа, резина','shoe_blue',6290),
        ]
        self.products=[]
        for i,(category,name,maker,composition,image,price) in enumerate(names,1):
            ordered=i in (1,2)
            self.products.append({
                'id':i,'sku':f'CO-{i:03d}','category':category,'name':name,
                'manufacturer':maker,'composition':composition,
                'description':'Удобная модель для повседневной носки, прогулок и учебы.',
                'price':Decimal(price),'image_path':f'resources/products/{image}.png',
                'stock':1 if i in (4,13) else 7+i%6,
                'had_orders_previous_month':ordered,
                'final_price':Decimal(price if ordered else price*.75).quantize(Decimal('.01')),
                'discount':not ordered,
            })
        self.users=[
            {'id':1,'full_name':'Иванова Анна Сергеевна','role':'admin','login':'admin'},
            {'id':2,'full_name':'Петров Максим Игоревич','role':'manager','login':'manager'},
            {'id':3,'full_name':'Смирнова Елена Андреевна','role':'user','login':'user'},
        ]

    def list_products(self):
        return self.products

    def get_user(self, login):
        return next(p for p in self.users if p['login']==login)

    def list_users(self):
        return self.users

    def list_sizes_for_product(self, product_id):
        return [{'size_id':7,'size_label':'40','quantity':3},
                {'size_id':8,'size_label':'41','quantity':5},
                {'size_id':9,'size_label':'42','quantity':1}]

    def list_orders(self):
        return [
            {'id':3,'order_date':date(2026,12,2),'full_name':'Смирнова Елена Андреевна',
             'total_quantity':2,'total_price':Decimal('3442.50')},
            {'id':2,'order_date':date(2026,11,26),'full_name':'Кузнецов Артём Павлович',
             'total_quantity':1,'total_price':Decimal('6490')},
            {'id':1,'order_date':date(2026,11,12),'full_name':'Смирнова Елена Андреевна',
             'total_quantity':3,'total_price':Decimal('9180')},
        ]

    def list_order_items(self, order_id):
        return [{'id':10,'name':'Кроссовки «Город»', 'size_label':'40','quantity':2,
                 'unit_price':Decimal('1721.25'),'total_price':Decimal('3442.50')}]


def capture(app, path):
    app.update_idletasks()
    app.update()
    app.after(300, app.quit)
    app.mainloop()
    app.update()
    ImageGrab.grab(bbox=(0,0,1300,830)).convert('RGB').save(path,quality=92)


def main():
    app=ShoeApp(SampleRepository())
    app.geometry('1300x830+0+0')
    capture(app,SCREEN / '01_catalog.png')
    app.current_user=app.repo.get_user('admin')
    app._update_header()
    app._build_tabs()
    app.reload_catalog()
    app.catalog_tree.selection_set('1')
    app.show_product_card(1)
    capture(app,SCREEN / '02_product_card.png')
    for child in list(app.winfo_children()):
        if child.winfo_toplevel() != app and isinstance(child, type(app)):
            child.destroy()
    for child in app.winfo_children():
        if str(child).startswith('.!toplevel'):
            child.destroy()
    app.tabs.select(app.orders_tab)
    app.order_tree.selection_set('3')
    app.show_order_items()
    capture(app,SCREEN / '03_orders_admin.png')
    app.destroy()


if __name__ == '__main__':
    main()
