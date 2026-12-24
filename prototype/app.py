"""Запуск: python3 prototype/app.py. С ключом --demo данные хранятся в памяти."""
import argparse
import sqlite3

from bookings import change, show_bookings, submit
from data import connect, DB, VISITORS
from farms import farms, show_slots


def number(prompt):
    text = input(prompt + ": ").strip()
    if not text.isdecimal() or len(text) > 12:
        raise ValueError("Введите целое неотрицательное число.")
    return int(text)


def menu(title, actions):
    while True:
        print(f"\n── {title} ──")
        for i, (label, _) in enumerate(actions, 1):
            print(i, label)
        print("0 Назад" if title != "PickPoint" else "0 Выход")
        try:
            choice = number("Ваш выбор")
            if choice == 0:
                return
            if choice > len(actions):
                raise ValueError("Такого пункта нет.")
            actions[choice - 1][1]()
        except ValueError as exc:
            print("Ошибка:", exc)
        except sqlite3.OperationalError as exc:
            print("Не удалось выполнить операцию с базой:", exc)


def list_farms(db):
    for f in farms(db):
        print(f"{f['id']} {f['name']} · {f['region']}")


def visitor_menu(db):
    for i, name in enumerate(VISITORS, 1):
        print(i, name)
    i = number("Номер демопрофиля")
    if not 1 <= i <= len(VISITORS):
        raise ValueError("Профиль не найден.")
    visitor = VISITORS[i - 1]

    def create():
        show_slots(db)
        bid = submit(db, visitor, number("Сеанс"), number("Взрослых"), number("Детей"))
        print(f"Заявка №{bid} на рассмотрении. Места пока не закреплены.")

    def cancel():
        show_bookings(db, visitor=visitor)
        change(db, number("Номер заявки"), "cancelled", visitor=visitor)
        print("Заявка отменена.")

    menu(visitor, [
        ("Хозяйства", lambda: list_farms(db)),
        ("Предложения и свободные места", lambda: show_slots(db)),
        ("Подать заявку", create),
        ("Мои заявки", lambda: show_bookings(db, visitor=visitor)),
        ("Отменить заявку", cancel),
    ])


def farmer_menu(db):
    list_farms(db)
    farm = number("Номер вашего хозяйства")
    names = {f["id"]: f["name"] for f in farms(db)}
    if farm not in names:
        raise ValueError("Хозяйство не найдено.")

    def decide(action):
        show_bookings(db, farm=farm)
        bid = number("Номер заявки")
        reason = input("Причина отмены: ") if action == "cancelled" else ""
        code = change(db, bid, action, farm=farm, reason=reason)
        print("Номер брони: " + code if action == "confirmed" else "Статус заявки изменён.")

    menu("Фермер · " + names[farm], [
        ("Заявки хозяйства", lambda: show_bookings(db, farm=farm)),
        ("Подтвердить заявку", lambda: decide("confirmed")),
        ("Отклонить заявку", lambda: decide("rejected")),
        ("Свободные места", lambda: show_slots(db, farm)),
        ("Отменить бронь", lambda: decide("cancelled")),
    ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Учебный прототип записи на самосбор")
    parser.add_argument("--demo", action="store_true", help="Новый сеанс без сохранения")
    args = parser.parse_args()
    db = connect(":memory:" if args.demo else DB)
    print("Демонстрационные профили без паролей.")
    print("Без сохранения." if args.demo else f"Данные сохраняются в {DB.name}.")
    try:
        menu("PickPoint", [("Посетитель", lambda: visitor_menu(db)),
                          ("Фермер", lambda: farmer_menu(db))])
    except (EOFError, KeyboardInterrupt):
        print()
    finally:
        db.close()
