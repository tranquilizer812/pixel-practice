# Пиксель

Настольное приложение для каталога компьютерной периферии и управления заказами.

## Запуск в Windows

Скачайте архив через Code → Download ZIP, распакуйте всю папку в доступное для записи место и запустите application/pixel.exe. При первом запуске SQLite создаст database/pixel.db из database/init.sql. Сохраняйте папки application и database вместе.

| Роль | Логин | Пароль |
|---|---|---|
| Администратор | admin | admin26 |
| Менеджер | manager | manager26 |
| Клиент | client | client26 |

Данные и пароли демонстрационные. Гость может открыть каталог без входа.

## Запуск из исходников

Python 3.15 с Tkinter. В корне проекта выполните команды по очереди.

```bat
python -m pip install -r requirements.txt
python application/pixel.py
```

Команда `python tests/check.py` запускает проверки с тестовой базой на открытом рабочем столе и сохраняет снимки окон в screenshots.
