import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
from PIL import Image, ImageTk
from data_store import Store, root, total, background, read_image

blue = '#1841ad'
ink = '#172745'
paper = '#eff3fa'
bands = ['Все диапазоны', '0–9,99 %', '10–19,99 %', '20 % и более']
sorts = ['По умолчанию', 'Цена ↑', 'Цена ↓', 'Остаток ↑', 'Остаток ↓']


def frame(parent, color=paper, **pack):
    box = tk.Frame(parent, bg=color)
    box.pack(**pack)
    return box


def label(parent, text, size=11, color=ink, bold=False, **pack):
    widget = tk.Label(parent, text=text, bg=parent['bg'], fg=color,
                      font=('Segoe UI', size, 'bold' if bold else 'normal'), justify='left')
    widget.pack(**pack)
    return widget


def button(parent, text, action, color=blue, **pack):
    widget = tk.Button(parent, text=text, command=action, bg=color, fg='white',
                       activebackground='#345bd2', activeforeground='white', cursor='hand2',
                       relief='flat', padx=14, pady=6, font=('Segoe UI', 10, 'bold'))
    widget.pack(**pack)
    return widget


def photo(path, size):
    return ImageTk.PhotoImage(read_image(path, size))


class Pixel(tk.Tk):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.geometry('1040x690')
        self.minsize(910, 570)
        self.configure(bg=paper)
        self.option_add('*Font', '{Segoe UI} 11')
        self.logo = photo(root / 'logo.png', (46, 46))
        self.iconphoto(True, self.logo)
        self.editor = None
        self.login()

    def report_callback_exception(self, kind, error, trace):
        if isinstance(error, sqlite3.OperationalError):
            error = 'База занята или недоступна. Закройте второй экземпляр и проверьте доступ к папке.'
        elif isinstance(error, (Image.UnidentifiedImageError, Image.DecompressionBombError)):
            error = 'Не удалось прочитать изображение. Выберите исправный файл меньшего размера.'
        elif isinstance(error, sqlite3.IntegrityError):
            error = 'Артикул уже занят или нарушена связь записей.'
        messagebox.showerror('Операция не выполнена', str(error), parent=self.editor or self)

    def clear(self, title):
        self.title(title + '  •  Пиксель')
        for child in self.winfo_children():
            child.destroy()
        self.unbind('<Return>')
        self.unbind_all('<MouseWheel>')

    def brand(self, parent):
        tk.Label(parent, image=self.logo, bg='white').pack(side='left')
        label(parent, 'Пиксель', 18, blue, True, side='left', padx=10)

    def login(self):
        self.store.login()
        self.filters = ('', bands[0], sorts[0])
        self.clear('Вход')
        card = frame(self, 'white', expand=True)
        self.brand(frame(card, 'white', padx=44, pady=28))
        label(card, 'Вход в систему', 19, bold=True, anchor='w', padx=44)
        self.login_error = label(card, '', 10, '#aa2436', anchor='w', padx=44)
        self.credentials = []
        for name in ['Логин', 'Пароль']:
            label(card, name, anchor='w', padx=44, pady=(14, 4))
            entry = ttk.Entry(card, width=32, show='•' if self.credentials else '')
            entry.pack(ipady=5, padx=44)
            self.credentials.append(entry)
        label(card, 'Учебные логины: admin, manager, client\nПароль: логин и цифры 26, например client26',
              10, '#475675', anchor='w', padx=44, pady=(12, 0))
        self.credentials[0].focus_set()
        button(card, 'Войти', self.enter, fill='x', padx=44, pady=(24, 8))
        button(card, 'Продолжить как гость', self.catalog, ink, fill='x', padx=44, pady=(0, 40))
        self.bind('<Return>', lambda e: self.enter())

    def enter(self):
        values = [e.get() for e in self.credentials]
        values[0] = values[0].strip()
        try:
            if not all(values):
                raise ValueError('Укажите логин и пароль.')
            self.store.login(*values)
        except ValueError as error:
            self.login_error.configure(text=str(error))
            self.credentials[1].delete(0, 'end')
            self.credentials[1 if values[0] else 0].focus_set()
            return
        self.catalog()

    def catalog(self, orders=False):
        if orders and not self.store.staff:
            raise PermissionError('Просмотр заказов запрещён.')
        if orders:
            self.filters = (self.query.get(), self.band.get(), self.sort.get())
        self.orders = orders
        title = 'Заказы' if orders else 'Каталог товаров'
        self.clear(title)
        header = frame(self, 'white', fill='x')
        header.configure(padx=26, pady=12)
        self.brand(header)
        label(header, self.store.name or 'Гость', bold=True, side='right')
        if self.store.name:
            label(header, self.store.role, 10, blue, side='right', padx=14)
        bar = frame(self, fill='x', padx=26, pady=15)
        label(bar, title, 19, bold=True, side='left')
        button(bar, 'Выйти', self.login, '#506381', side='right')
        if self.store.staff:
            button(bar, '← Каталог' if orders else 'Заказы', lambda: self.catalog(not orders),
                   ink, side='right', padx=10)
        if self.store.role == 'Администратор':
            button(bar, 'Добавить заказ' if orders else 'Добавить товар', self.edit, side='right')
        self.query = tk.StringVar(value=self.filters[0])
        self.band = tk.StringVar(value=self.filters[1])
        self.sort = tk.StringVar(value=self.filters[2])
        if self.store.staff and not orders:
            tools = frame(self, fill='x', padx=26, pady=(0, 14))
            label(tools, 'Поиск', side='left')
            ttk.Entry(tools, textvariable=self.query).pack(side='left', fill='x', expand=True, padx=10, ipady=3)
            for name, var, options in [('Скидка', self.band, bands), ('Сортировка', self.sort, sorts)]:
                label(tools, name, side='left', padx=6)
                ttk.Combobox(tools, textvariable=var, values=options, state='readonly', width=17).pack(side='left', ipady=3)
            for var in [self.query, self.band, self.sort]:
                var.trace_add('write', self.refresh)
        self.canvas = tk.Canvas(self, bg=paper, highlightthickness=0)
        scroll = ttk.Scrollbar(self, command=self.canvas.yview)
        scroll.pack(side='right', fill='y')
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(fill='both', expand=True, padx=(26, 10))
        self.body = tk.Frame(self.canvas, bg=paper)
        window = self.canvas.create_window(0, 0, window=self.body, anchor='nw')
        self.canvas.bind('<Configure>', lambda e: self.canvas.itemconfigure(window, width=e.width))
        self.body.bind('<Configure>', lambda e: self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind_all('<MouseWheel>', self.wheel)
        self.refresh()

    def wheel(self, event):
        if self.canvas.winfo_exists() and self.body.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-int(event.delta / 120), 'units')

    def refresh(self, *args):
        for widget in self.body.winfo_children():
            widget.destroy()
        self.canvas.yview_moveto(0)
        rows = self.store.rows(self.orders, self.query.get(), bands.index(self.band.get()), sorts.index(self.sort.get()))
        if not rows:
            label(self.body, 'Нет совпадений. Очистите поиск и выберите «Все диапазоны».'
                  if not self.orders and (self.query.get() or self.band.get() != bands[0])
                  else 'Записей нет', pady=30)
        for row in rows:
            color = 'white' if self.orders else background(row)
            card = frame(self.body, color, fill='x', pady=(0, 10))
            card.configure(padx=16, pady=12)
            if self.store.role == 'Администратор':
                button(card, 'Изменить', lambda k=row[0]: self.edit(k), ink, side='right', padx=6)
            if self.orders:
                key, sku, status, address, start, end = row
                label(card, f'Выдача\n{end}', 12, blue, True, side='right', padx=24)
                label(card, f'{sku}    /    {status}', 14, bold=True, anchor='w')
                label(card, address, anchor='w').configure(wraplength=480)
                label(card, 'Дата заказа  ' + start, 10, anchor='w')
            else:
                key, sku, name, category, desc, maker, supplier, price, unit, stock, discount, path = row
                pic = label(card, '', side='left', padx=(0, 20))
                try:
                    pic.image = photo(self.store.images / path, (130, 96))
                except (OSError, ValueError, Image.DecompressionBombError):
                    pic.image = photo(root / 'picture.png', (130, 96))
                pic.configure(image=pic.image)
                label(card, f'Скидка\n{discount/100:g} %', 12, blue, True, side='right', padx=18)
                label(card, f'{category}  |  {name}', 13, bold=True, anchor='w').configure(wraplength=430)
                label(card, desc, anchor='w').configure(wraplength=430)
                label(card, f'{sku}   •   Производитель: {maker}   •   Поставщик: {supplier}', 10, anchor='w').configure(wraplength=430)
                line = frame(card, color, fill='x')
                if discount:
                    label(line, f'{price/100:.2f} ₽', 11, 'red', side='left').configure(font=('Segoe UI', 11, 'overstrike'))
                label(line, f'{total(row)/100:.2f} ₽ / {unit}', 11, 'black', True, side='left')
                label(line, f'    На складе: {stock}', 10, side='left')
            if self.store.role == 'Администратор':
                self.link(card, key)

    def link(self, widget, key):
        if isinstance(widget, tk.Button):
            return
        widget.configure(cursor='hand2')
        widget.bind('<Button-1>', lambda e: self.edit(key))
        for child in widget.winfo_children():
            self.link(child, key)

    def edit(self, key=None):
        self.store.guard()
        if self.editor:
            self.editor.lift()
            return
        orders = self.orders
        row = self.store.get(orders, key) if key else None
        names = ['Артикул', 'Статус', 'Адрес выдачи', 'Заказ • ГГГГ-ММ-ДД', 'Выдача • ГГГГ-ММ-ДД'] if orders else [
            'Артикул', 'Наименование', 'Категория', 'Описание', 'Производитель', 'Поставщик',
            'Цена, ₽', 'Единица', 'Остаток', 'Скидка, %']
        choices = {1:'statuses'} if orders else {2:'categories', 5:'suppliers'}
        options = {i: list(self.store.choices(table)) for i, table in choices.items()}
        dialog = tk.Toplevel(self, bg=paper)
        self.editor = dialog
        dialog.transient(self)
        dialog.grab_set()
        dialog.resizable(False, False)
        title = ('Изменение ' if key else 'Добавление ') + ('заказа' if orders else 'товара')
        dialog.title(title)
        label(dialog, title + (f'   ID {key}' if key else ''), 16, bold=True, pady=10)
        self.fields = []
        for i, name in enumerate(names):
            line = frame(dialog, fill='x', padx=20, pady=3)
            label(line, name, side='left')
            value = row[i+1] if row else ''
            if row and not orders and i in (6, 9):
                value = f'{value/100:.2f}'
            var = tk.StringVar(value=value)
            self.fields.append(var)
            if i in choices:
                field = ttk.Combobox(line, textvariable=var, values=options[i], state='readonly', width=34)
            else:
                field = ttk.Entry(line, textvariable=var, width=36)
                if key and not orders and not i:
                    field.configure(state='readonly')
            field.pack(side='right', padx=(20, 0))
        self.path = None
        if not orders:
            line = frame(dialog, fill='x', padx=20)
            preview = label(line, '', side='right')
            def show(path):
                preview.image = photo(path, (96, 62))
                preview.configure(image=preview.image)
            def choose():
                path = filedialog.askopenfilename(parent=dialog, filetypes=[('Изображения','*.jpg *.jpeg *.png *.webp *.bmp')])
                if path:
                    show(path)
                    self.path = path
            button(line, 'Выбрать фото', choose, ink, side='left')
            try:
                show(self.store.images / row[-1] if row else root / 'picture.png')
            except (OSError, ValueError, Image.DecompressionBombError):
                show(root / 'picture.png')
        def close():
            dialog.destroy()
            self.editor = None
        def save():
            self.store.save(orders, key, [v.get() for v in self.fields], self.path, expected=row)
            close()
            self.refresh()
            if not orders and self.fields[0].get().strip() not in {
                    r[1] for r in self.store.rows(False, self.query.get(), bands.index(self.band.get()))}:
                self.query.set('')
                self.band.set(bands[0])
        def remove():
            if messagebox.askyesno('Подтверждение удаления', f'Удалить {row[1]} без возможности восстановления?', icon='warning', parent=dialog):
                self.store.remove(orders, key, expected=row)
                close()
                self.refresh()
        def cancel():
            close()
            self.refresh()
        dialog.protocol('WM_DELETE_WINDOW', cancel)
        dialog.bind('<Escape>', lambda event: cancel())
        actions = frame(dialog, fill='x', padx=20, pady=14)
        button(actions, 'Назад', cancel, ink, side='left')
        if key:
            button(actions, 'Удалить', remove, '#ae3046', side='left', padx=8)
        button(actions, 'Сохранить', save, side='right')
        dialog.update_idletasks()
        left = self.winfo_rootx() + (self.winfo_width() - dialog.winfo_reqwidth()) // 2
        top = self.winfo_rooty() + (self.winfo_height() - dialog.winfo_reqheight()) // 2
        dialog.geometry(f'+{max(0, left)}+{max(32, top)}')


if __name__ == '__main__':
    try:
        Pixel(Store()).mainloop()
    except Exception as error:
        messagebox.showerror('Ошибка запуска', str(error))
