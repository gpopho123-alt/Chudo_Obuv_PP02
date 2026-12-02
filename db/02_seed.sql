-- ТЕСТОВЫЕ ДАННЫЕ. ВНИМАНИЕ: сбрасывает содержимое этих 7 таблиц!
-- Выполнять только в учебной базе chudo_obuv.
BEGIN;
TRUNCATE TABLE order_items, orders, stock_items, sizes, products, users, roles RESTART IDENTITY CASCADE;
INSERT INTO roles(code, name) VALUES
    ('admin', 'Администратор'),
    ('manager', 'Менеджер'),
    ('user', 'Покупатель');
INSERT INTO users(login, full_name, role_id) VALUES
    ('admin', 'Иванова Анна Сергеевна', (SELECT id FROM roles WHERE code='admin')),
    ('manager', 'Петров Максим Игоревич', (SELECT id FROM roles WHERE code='manager')),
    ('user', 'Смирнова Елена Андреевна', (SELECT id FROM roles WHERE code='user')),
    ('user2', 'Кузнецов Артём Павлович', (SELECT id FROM roles WHERE code='user'));
INSERT INTO sizes(size_label, sort_order) VALUES
    ('36',36),('37',37),('38',38),('39',39),('40',40),
    ('41',41),('42',42),('43',43),('44',44),('45',45);
INSERT INTO products(sku, category, name, manufacturer, composition, description, price, image_path) VALUES
    ('CO-001','Кроссовки','Кроссовки «Город»','Чудо Обувь','Текстиль, резина','Лёгкие повседневные кроссовки для прогулок и учёбы.',4590,'resources/products/sneaker_blue.png'),
    ('CO-002','Ботинки','Ботинки «Север»','Чудо Обувь','Искусственная кожа, мех','Утеплённые ботинки для прохладной погоды.',6490,'resources/products/boot_brown.png'),
    ('CO-003','Туфли','Туфли «Классика»','Чудо Обувь','Натуральная кожа','Классическая модель для работы и мероприятий.',7990,'resources/products/shoe_black.png'),
    ('CO-004','Кеды','Кеды «Стрит»','Чудо Обувь','Хлопок, резина','Удобная обувь на каждый день.',3290,'resources/products/sneaker_purple.png'),
    ('CO-005','Кроссовки','Кроссовки «Спринт»','RunStep','Сетка, ЭВА','Дышащая модель для активного движения.',5290,'resources/products/sneaker_orange.png'),
    ('CO-006','Сандалии','Сандалии «Лето»','Чудо Обувь','Текстиль, полиуретан','Летняя открытая модель.',2490,'resources/products/sandal_green.png'),
    ('CO-007','Ботинки','Ботинки «Трек»','MountainWay','Нубук, резина','Высокая подошва для городской осени.',8990,'resources/products/boot_green.png'),
    ('CO-008','Туфли','Туфли «Элегант»','Чудо Обувь','Искусственная кожа','Аккуратная модель на каждый день.',5490,'resources/products/shoe_red.png'),
    ('CO-009','Кроссовки','Кроссовки «Моно»','StepLab','Текстиль, полиуретан','Минималистичные универсальные кроссовки.',3890,'resources/products/sneaker_gray.png'),
    ('CO-010','Кеды','Кеды «Вектор»','StreetFox','Канвас, резина','Низкие городские кеды.',3190,'resources/products/sneaker_red.png'),
    ('CO-011','Ботинки','Ботинки «Графит»','Чудо Обувь','Экокожа, флис','Универсальная межсезонная модель.',6990,'resources/products/boot_dark.png'),
    ('CO-012','Сандалии','Сандалии «Бриз»','SummerWalk','Синтетика, ЭВА','Лёгкие сандалии для отдыха.',2690,'resources/products/sandal_blue.png'),
    ('CO-013','Туфли','Туфли «Офис»','StepLab','Кожа, резина','Удобные туфли для рабочего дня.',6290,'resources/products/shoe_blue.png'),
    ('CO-014','Кроссовки','Кроссовки «Неон»','RunStep','Сетка, ЭВА','Яркие кроссовки для прогулок.',4990,'resources/products/sneaker_lime.png'),
    ('CO-015','Кеды','Кеды «Белые»','StreetFox','Текстиль, резина','Базовая повседневная пара.',3590,'resources/products/missing_white.png'),
    ('CO-016','Ботинки','Ботинки «Альфа»','MountainWay','Нубук, флис','Надёжная обувь для прохладных дней.',7690,NULL);
-- По три размера на модель. У CO-004 маленький остаток, у CO-013 нулевой.
INSERT INTO stock_items(product_id,size_id,quantity)
SELECT p.id, s.id,
    CASE
        WHEN p.sku='CO-004' THEN CASE WHEN s.size_label='39' THEN 1 ELSE 0 END
        WHEN p.sku='CO-013' THEN 0
        WHEN p.sku='CO-015' THEN 1
        ELSE 3 + (p.id + s.sort_order) % 7
    END
FROM products p
CROSS JOIN sizes s
WHERE (s.sort_order BETWEEN 38 AND 40 AND p.id % 2 = 0)
   OR (s.sort_order BETWEEN 40 AND 42 AND p.id % 2 = 1);
-- Заказ прошлого календарного месяца: CO-001 и CO-002 НЕ получают скидку 25%.
INSERT INTO orders(user_id,order_date)
VALUES ((SELECT id FROM users WHERE login='user'),
        (date_trunc('month', CURRENT_DATE) - INTERVAL '1 month' + INTERVAL '10 day')::date);
INSERT INTO order_items(order_id, product_id, size_id, quantity, unit_price) VALUES
    (1, (SELECT id FROM products WHERE sku='CO-001'), (SELECT id FROM sizes WHERE size_label='40'), 1, 4590),
    (1, (SELECT id FROM products WHERE sku='CO-002'), (SELECT id FROM sizes WHERE size_label='39'), 1, 6490);
UPDATE stock_items SET quantity=quantity-1
WHERE (product_id,size_id) IN (
    ((SELECT id FROM products WHERE sku='CO-001'),(SELECT id FROM sizes WHERE size_label='40')),
    ((SELECT id FROM products WHERE sku='CO-002'),(SELECT id FROM sizes WHERE size_label='39'))
);
COMMIT;
