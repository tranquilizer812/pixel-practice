import sys
import tempfile
import shutil
import time
from pathlib import Path
from unittest.mock import patch
from PIL import ImageGrab, Image
base = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(base/'application'))
from pixel import Pixel, Store, tk, background, total
import sqlite3

def denied(action):
    try:
        action()
    except (ValueError, PermissionError, sqlite3.IntegrityError):
        return
    raise AssertionError('Операция должна быть запрещена')

def click(name, parent=None):
    def children(widget):
        for child in widget.winfo_children():
            yield child
            yield from children(child)
    next(w for w in children(parent or app) if isinstance(w,tk.Button) and w['text']==name).invoke()
    app.update()
    assert not errors, errors

def shot(name):
    (base / 'screenshots').mkdir(exist_ok=True)
    app.update()
    time.sleep(.35)
    window = app.editor or app
    x,y = window.winfo_rootx(),window.winfo_rooty()
    ImageGrab.grab((x,y,x+window.winfo_width(),y+window.winfo_height())).save(base/'screenshots'/(name+'.png'))

def login(user):
    for entry,value in zip(app.credentials,[user,user+'26']):
        entry.insert(0,value)
    click('Войти')

with tempfile.TemporaryDirectory() as temp:
    folder = Path(temp)
    for file in (base/'application').glob('*.png'):
        shutil.copy(file, folder)
    s = Store(':memory:', folder)
    errors = []
    app = Pixel(s)
    app.report_callback_exception = lambda a,b,c: errors.append(str(b))
    app.attributes('-topmost',True)
    shot('01')
    denied(lambda:s.login('admin','bad'))
    login('1234')
    assert app.login_error['text'] and not app.credentials[1].get()
    app.credentials[0].delete(0,'end')
    assert len({r[-1] for r in s.rows() if (folder/r[-1]).exists()}) == 7
    print('OK  Неизвестный логин, очистка пароля, семь иллюстраций')
    click('Продолжить как гость')
    for role in ['Гость','Клиент','Менеджер']:
        assert s.role == role
        denied(lambda:s.remove(False,1))
        denied(lambda:s.save(True,None,[]))
        if not s.staff:
            denied(lambda:s.rows(True))
            assert len(s.rows(False,'missing'))==7
        else:
            click('Заказы')
            assert len(s.rows(True))==3
            click('← Каталог')
        click('Выйти')
        login({'Гость':'client','Клиент':'manager','Менеджер':'admin'}[role])
    print('OK  Вход, отказ, выход, четыре роли и ограничения')
    shot('02')
    for i in range(1,5):
        rows = s.rows(False,'',0,i)
        values = [r[7 if i<3 else 9] for r in rows]
        assert values==sorted(values,reverse=i%2==0)
    assert [len(s.rows(False,'',b)) for b in (1,2,3)]==[2,2,3]
    assert len(s.rows(False,'мыШи Nova',3,2))==1
    assert [background(s.rows()[i]) for i in (0,2,5)]==['#D9EAD3','#dddddd','#ffffff']
    assert total(s.rows()[0])==186750
    app.query.set('Axis')
    app.band.set('10–19,99 %')
    app.sort.set('Цена ↓')
    assert len(app.body.winfo_children())==1
    shot('03')
    click('Заказы')
    click('← Каталог')
    assert (app.query.get(),app.band.get(),app.sort.get()) == ('Axis','10–19,99 %','Цена ↓')
    assert len(s.rows(False,'Nova 1867,50')) == 1
    assert not s.rows(False,'249000')
    print('OK  Сохранение отбора и поиск по цене в рублях')
    app.query.set('')
    app.band.set('Все диапазоны')
    print('OK  Поиск, фильтры, четыре сортировки, приоритет цвета и цена')
    denied(lambda:s.remove(False,1))
    click('Добавить товар')
    data = ['X','Модель','Мыши','USB','Test','Контур','10,01','шт.', '4','100']
    for var,v in zip(app.fields,data):
        var.set(v)
    for i,v in [(6,'-1'),(6,'1.111'),(8,'2.4'),(8,'-1'),(9,'100.01'),(0,'PX-101')]:
        bad = data.copy()
        bad[i]=v
        denied(lambda:s.save(False,None,bad))
    image = folder/'test.png'
    Image.new('RGB',(800,400),'blue').save(image)
    app.path = image
    click('Сохранить',app.editor)
    old = folder/s.get(False,8)[-1]
    with Image.open(old) as im:
        assert im.size==(300,150)
    s.save(False,8,data,image)
    assert not old.exists()
    s.remove(False,8)
    app.refresh()
    click('Изменить')
    first = app.editor
    app.edit(1)
    assert first is app.editor
    shot('04')
    click('Назад',first)
    print('OK  Товары, ID, проверка полей, фото, защита связей и одно окно')
    click('Заказы')
    shot('05')
    click('Добавить заказ')
    order = ['Z','Новый','Мира','2026-01-01','2026-01-02']
    for wrong in ['20260101','2026-W01-1','2026-02-29']:
        denied(lambda:s.save(True,None,order[:3]+[wrong,'2026-12-31']))
    print('OK  Компактная дата, номер недели и несуществующий день отклонены')
    denied(lambda:s.save(True,None,order[:3]+order[:2:-1]))
    for var,v in zip(app.fields,order):
        var.set(v)
    click('Сохранить',app.editor)
    assert len(s.rows(True))==4
    denied(lambda:s.save(True,None,order))
    click('Изменить')
    app.fields[1].set('Выдан')
    shot('06')
    click('Сохранить',app.editor)
    assert s.rows(True)[0][2]=='Выдан'
    click('Изменить')
    with patch('pixel.messagebox.askyesno',return_value=False):
        click('Удалить',app.editor)
    assert len(s.rows(True))==4
    with patch('pixel.messagebox.askyesno',return_value=True):
        click('Удалить',app.editor)
    assert len(s.rows())==7 and len(s.rows(True))==3
    assert s.db.execute('select count(*) from items').fetchone()[0]==2
    assert not s.db.execute('pragma foreign_key_check').fetchall()
    print('OK  Заказы, даты, уникальность, изменение, отмена, каскад и внешние ключи')
    click('← Каталог')
    app.query.set('Nova')
    click('Добавить товар')
    for var,v in zip(app.fields,data):
        var.set(v)
    click('Сохранить',app.editor)
    assert app.query.get() == '' and s.get(False,8)[-1]=='picture.png'
    app.edit(8)
    app.fields[1].set('Новая модель')
    click('Сохранить',app.editor)
    assert s.get(False,8)[2] == 'Новая модель'
    app.edit(8)
    with patch('pixel.messagebox.askyesno', return_value=True):
        click('Удалить',app.editor)
    assert len(s.rows()) == 7 and (folder/'picture.png').exists()
    print('OK  Добавление под фильтром, изменение и удаление кнопками, общая заглушка')
    app.destroy()
    a = Store(folder/'second.db',folder)
    b = Store(folder/'second.db',folder)
    for client in (a,b):
        client.login(' admin ','admin26')
    for orders in (True,False):
        before = a.get(orders,1)
        update = list(before[1:]) if orders else [*before[1:7],'12.34',before[8],'1','10']
        update[2 if orders else 1] = 'Обновлено'
        b.save(orders,1,update,expected=before)
        denied(lambda:a.save(orders,1,update,expected=before))
        denied(lambda:a.remove(orders,1,expected=before))
        assert a.get(orders,1) != before
    for client in (a,b):
        client.db.close()
    print('OK  Два подключения, защита от устаревших изменений и удаления')
    s.db.close()
