from datetime import datetime
from data import VISITORS
from farms import available

STATUS = {"pending": "На рассмотрении", "confirmed": "Подтверждена",
          "rejected": "Отклонена", "cancelled": "Отменена"}


def check_time(slot):
    if datetime.fromisoformat(slot["starts"]) <= datetime.now():
        raise ValueError("Сеанс уже начался.")


def check_places(db, slot, size):
    seats = available(db, slot)
    if size > seats:
        raise ValueError(f"Недостаточно мест. Доступно {seats}, требуется {size}.")


def submit(db, visitor, slot, adults, children):
    if visitor not in VISITORS:
        raise ValueError("Неизвестный посетитель.")
    if type(adults) is not int or type(children) is not int or adults < 1 or children < 0:
        raise ValueError("Нужен хотя бы один взрослый. Число детей не может быть отрицательным.")
    with db:
        db.execute("BEGIN IMMEDIATE")
        s = db.execute("SELECT * FROM slots WHERE id=?", (slot,)).fetchone()
        if not s:
            raise ValueError("Сеанс не найден.")
        check_time(s)
        if adults + children > s["group_limit"]:
            raise ValueError(f"Максимальный размер группы — {s['group_limit']}.")
        if db.execute("""SELECT 1 FROM bookings WHERE visitor=? AND slot=?
                         AND status IN ('pending','confirmed')""", (visitor, slot)).fetchone():
            raise ValueError("У вас уже есть активная заявка на этот сеанс.")
        check_places(db, slot, adults + children)
        return db.execute("""INSERT INTO bookings(visitor,slot,adults,children)
                             VALUES (?,?,?,?)""", (visitor, slot, adults, children)).lastrowid


def change(db, bid, action, *, visitor=None, farm=None, reason=""):
    # Блокировка записи до чтения остатка исключает двойное подтверждение мест.
    with db:
        db.execute("BEGIN IMMEDIATE")
        b = db.execute("""SELECT b.*, s.farm, s.starts FROM bookings b
                          JOIN slots s ON b.slot=s.id WHERE b.id=?""", (bid,)).fetchone()
        if not b or (visitor is None) == (farm is None):
            raise ValueError("Заявка недоступна.")
        if visitor is not None:
            if visitor != b["visitor"] or action != "cancelled":
                raise ValueError("Можно отменить только свою заявку.")
        elif farm != b["farm"]:
            raise ValueError("Заявка другого хозяйства.")
        check_time(b)
        if action not in ("confirmed", "rejected", "cancelled"):
            raise ValueError("Неизвестное действие.")
        if b["status"] != "pending" and not (action == "cancelled" and b["status"] == "confirmed"):
            raise ValueError("Для текущего статуса действие недоступно.")
        number = b["number"]
        if action == "confirmed":
            check_places(db, b["slot"], b["adults"] + b["children"])
            number = f"{bid:06d}"
        if farm is not None and action == "cancelled" and not reason.strip():
            raise ValueError("Укажите причину отмены.")
        db.execute("UPDATE bookings SET status=?, number=?, reason=? WHERE id=?",
                   (action, number, reason.strip() or None, bid))
        return number


def show_bookings(db, *, visitor=None, farm=None):
    rows = db.execute("""SELECT b.*, s.starts, s.crop, f.name FROM bookings b
        JOIN slots s ON b.slot=s.id JOIN farms f ON s.farm=f.id
        WHERE b.visitor=? OR s.farm=? ORDER BY b.id DESC""", (visitor, farm)).fetchall()
    if not rows:
        print("Заявок пока нет.")
    for b in rows:
        print(f"Заявка №{b['id']} · {b['visitor']} · {b['name']} · {b['crop']} · {b['starts']}")
        print(f"  Взрослых {b['adults']}, детей {b['children']} · {STATUS[b['status']]}")
        if b["status"] == "confirmed":
            print("  Номер брони:", b["number"])
        if b["reason"]:
            print("  Причина:", b["reason"])
