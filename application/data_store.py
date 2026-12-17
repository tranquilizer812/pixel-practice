import hashlib
import hmac
import sqlite3
import sys
import uuid
import warnings
from datetime import date
from pathlib import Path
from decimal import Decimal
import re
from PIL import Image, ImageOps

root = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
folder = root.parent / 'database'
placeholder = 'picture.png'
product_sql = """SELECT p.id,p.sku,p.name,c.name,p.description,p.maker,s.name,
p.price,p.unit,p.stock,p.discount,p.photo FROM products p
JOIN categories c ON c.id=p.category_id JOIN suppliers s ON s.id=p.supplier_id"""
order_sql = """SELECT o.id,o.sku,s.name,o.address,o.placed,o.issued
FROM orders o JOIN statuses s ON s.id=o.status_id"""


def read_image(path, size):
    with Image.open(path) as source:
        if source.width * source.height > 30000000:
            raise ValueError('Фото слишком большое. Максимум 30 мегапикселей.')
        image = ImageOps.exif_transpose(source)
        image.thumbnail(size, Image.Resampling.LANCZOS)
        return image.convert('RGBA')


def digest(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 200000)


def cents(value, maximum):
    if not re.fullmatch(r'[0-9]{1,10}([.,][0-9]{1,2})?', value):
        raise ValueError('Введите неотрицательное число с точностью до сотых.')
    result = int(Decimal(value.replace(',', '.')) * 100)
    if result > maximum:
        raise ValueError('Скидка должна быть от 0 до 100 %.')
    return result


def total(row):
    return (row[7] * (10000 - row[10]) + 5000) // 10000


def background(row):
    if not row[9]:
        return '#dddddd'
    return '#D9EAD3' if row[10] > 2000 else '#ffffff'


class Store:
    def __init__(self, path=folder / 'pixel.db', images=root):
        self.images = images
        self.db = sqlite3.connect(path)
        self.db.execute('PRAGMA foreign_keys=ON')
        if not self.db.execute('PRAGMA user_version').fetchone()[0]:
            self.db.executescript((folder / 'init.sql').read_text(encoding='utf8'))
        self.role = 'Гость'
        self.name = ''

    def login(self, login='', password=''):
        self.role = 'Гость'
        self.name = ''
        login = login.strip()
        if login or password:
            row = self.db.execute('SELECT name,role,salt,hash FROM users WHERE login=?', (login,)).fetchone()
            if not row or not hmac.compare_digest(row[3], digest(password, row[2])):
                raise ValueError('Проверьте логин и пароль.')
            self.name, self.role = row[:2]

    @property
    def staff(self):
        return self.role in ('Администратор', 'Менеджер')

    def guard(self):
        if self.role != 'Администратор':
            raise PermissionError('Изменения доступны только администратору.')

    def choices(self, table):
        return {name: key for key, name in self.db.execute(f'SELECT id,name FROM {table}')}

    def rows(self, orders=False, search='', band=0, sort=0):
        if orders and not self.staff:
            raise PermissionError('Просмотр заказов запрещён.')
        if orders:
            return list(self.db.execute(order_sql))
        rows = list(self.db.execute(product_sql))
        if not self.staff:
            return rows
        words = search.casefold().replace(',', '.').split()
        def matches(row):
            fields = [*row[1:7], row[8], row[9], f'{row[7]/100:.2f}', f'{total(row)/100:.2f}', f'{row[10]/100:.2f}%']
            text = ' '.join(map(str, fields)).casefold().replace(',', '.')
            return (not band or min(3, row[10] // 1000 + 1) == band) and all(w in text for w in words)
        rows = list(filter(matches, rows))
        if sort:
            rows.sort(key=lambda r: r[7 if sort <= 2 else 9], reverse=sort in (2, 4))
        return rows

    def get(self, orders, key):
        self.guard()
        sql = order_sql + ' WHERE o.id=?' if orders else product_sql + ' WHERE p.id=?'
        row = self.db.execute(sql, (key,)).fetchone()
        if not row:
            raise ValueError('Запись уже удалена.')
        return row

    def cleanup(self, photo):
        if photo and re.fullmatch(r'[a-f0-9]{32}\.png', photo) and not self.db.execute(
                'SELECT 1 FROM products WHERE photo=?', (photo,)).fetchone():
            try:
                (self.images / photo).unlink(missing_ok=True)
            except OSError as error:
                warnings.warn(f'Не удалось убрать старое фото: {error}')

    def current(self, orders, key, expected):
        row = self.get(orders, key)
        if expected is not None and row != expected:
            raise ValueError('Запись изменена в другом окне. Вернитесь назад и откройте её заново.')
        return row

    def remove(self, orders, key, expected=None):
        self.guard()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row = self.current(orders, key, expected)
            if orders:
                self.db.execute('DELETE FROM orders WHERE id=?', (key,))
            else:
                if self.db.execute('SELECT 1 FROM items WHERE product_id=?', (key,)).fetchone():
                    raise ValueError('Товар входит в заказ. Удаление запрещено.')
                self.db.execute('DELETE FROM products WHERE id=?', (key,))
        if not orders:
            self.cleanup(row[-1])

    def save(self, orders, key, values, path=None, expected=None):
        self.guard()
        values = [v.strip() for v in values]
        if not all(values) or any('\x00' in v for v in values):
            raise ValueError('Заполните все обязательные поля.')
        old = None
        new = None
        try:
            with self.db:
                self.db.execute('BEGIN IMMEDIATE')
                if orders:
                    sku, status, address, start, end = values
                    try:
                        if any(not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', d) for d in (start, end)):
                            raise ValueError
                        dates = [date.fromisoformat(d) for d in (start, end)]
                    except ValueError:
                        raise ValueError('Проверьте даты. Формат ГГГГ-ММ-ДД.')
                    if dates[1] < dates[0]:
                        raise ValueError('Выдача не может быть раньше заказа.')
                    args = (sku, self.choices('statuses')[status], address, *(d.isoformat() for d in dates))
                    if key:
                        self.current(True, key, expected)
                        self.db.execute('UPDATE orders SET sku=?,status_id=?,address=?,placed=?,issued=? WHERE id=?', args+(key,))
                    else:
                        self.db.execute('INSERT INTO orders VALUES(NULL,?,?,?,?,?)', args)
                    return
                sku, name, category, desc, maker, supplier, price, unit, stock, discount = values
                if not re.fullmatch('[0-9]{1,10}', stock):
                    raise ValueError('Остаток должен быть целым числом от 0 до 9999999999.')
                if key:
                    row = self.current(False, key, expected)
                    if sku != row[1]:
                        raise ValueError('Артикул изменить нельзя.')
                    old = row[-1]
                if path:
                    image = read_image(path, (300, 200))
                    new = uuid.uuid4().hex + '.png'
                    image.save(self.images / new)
                args = (name, self.choices('categories')[category], desc, maker,
                        self.choices('suppliers')[supplier], cents(price, 10**12), unit,
                        int(stock), cents(discount, 10000), new or old or placeholder)
                if key:
                    self.db.execute('''UPDATE products SET name=?,category_id=?,description=?,maker=?,
                    supplier_id=?,price=?,unit=?,stock=?,discount=?,photo=? WHERE id=?''', args+(key,))
                else:
                    self.db.execute('INSERT INTO products VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?)', (sku,)+args)
        except Exception:
            self.cleanup(new)
            raise
        if new:
            self.cleanup(old)
