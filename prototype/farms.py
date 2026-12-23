from datetime import datetime


def farms(db):
    return db.execute("SELECT * FROM farms ORDER BY id").fetchall()


def available(db, slot):
    row = db.execute("""
        SELECT s.capacity - COALESCE(SUM(b.adults + b.children), 0)
        FROM slots s LEFT JOIN bookings b
            ON b.slot=s.id AND b.status='confirmed'
        WHERE s.id=? GROUP BY s.id
    """, (slot,)).fetchone()
    if not row:
        raise ValueError("Сеанс не найден.")
    return row[0]


def show_slots(db, farm=None):
    for s in db.execute("""
        SELECT s.*, f.name FROM slots s JOIN farms f ON f.id=s.farm
        WHERE ? IS NULL OR s.farm=? ORDER BY s.id
    """, (farm, farm)):
        start = datetime.fromisoformat(s["starts"])
        seats = f"свободно {available(db, s['id'])}/{s['capacity']}"
        if start <= datetime.now():
            seats = "запись закрыта"
        print(f"№{s['id']}  {s['name']} · {s['crop']} · {s['price']} ₽/кг")
        print(f"    {start:%d.%m.%Y %H:%M} · {seats} · до {s['group_limit']} в группе")
