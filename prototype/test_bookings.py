import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from bookings import change, submit
from data import connect, VISITORS
from farms import available

A, B, C = VISITORS


class BookingTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.sqlite3"
        self.db = connect(self.path)
        self.addCleanup(self.db.close)

    def test_pending_and_cancel(self):
        db = self.db
        first = submit(db, A, 1, 2, 2)
        second = submit(db, B, 1, 2, 2)
        self.assertEqual(available(db, 1), 5)
        self.assertEqual(change(db, first, "confirmed", farm=1), "000001")
        with self.assertRaisesRegex(ValueError, "Недостаточно"):
            change(db, second, "confirmed", farm=1)
        self.assertEqual(available(db, 1), 1)
        with self.assertRaises(ValueError):
            submit(db, C, 1, 2, 0)
        change(db, first, "cancelled", visitor=A)
        self.assertEqual(change(db, second, "confirmed", farm=1), "000002")
        self.assertEqual(available(db, 2), 12)

    def test_size(self):
        for args in [(0, 2), (1, -1), (3, 2), (1.5, 0)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                submit(self.db, A, 1, *args)

    def test_duplicate_and_retry(self):
        bid = submit(self.db, A, 1, 1, 0)
        with self.assertRaises(ValueError):
            submit(self.db, A, 1, 1, 0)
        change(self.db, bid, "rejected", farm=1)
        with self.assertRaises(ValueError):
            change(self.db, bid, "confirmed", farm=1)
        self.assertNotEqual(bid, submit(self.db, A, 1, 1, 0))

    def test_permissions(self):
        bid = submit(self.db, A, 1, 1, 0)
        with self.assertRaises(ValueError):
            change(self.db, bid, "cancelled", visitor=B)
        with self.assertRaises(ValueError):
            change(self.db, bid, "confirmed", visitor=A)
        with self.assertRaises(ValueError):
            change(self.db, bid, "confirmed", farm=2)

    def test_reason_and_persistence(self):
        bid = submit(self.db, A, 1, 2, 0)
        change(self.db, bid, "confirmed", farm=1)
        with self.assertRaises(ValueError):
            change(self.db, bid, "cancelled", farm=1)
        change(self.db, bid, "cancelled", farm=1, reason="Дождь")
        other = connect(self.path)
        self.addCleanup(other.close)
        self.assertEqual(available(other, 1), 5)
        self.assertEqual(tuple(other.execute("SELECT status, reason FROM bookings").fetchone()),
                         ("cancelled", "Дождь"))

    def test_past(self):
        with self.db:
            self.db.execute("UPDATE slots SET starts='2000-01-01 09:00'")
        with self.assertRaisesRegex(ValueError, "начался"):
            submit(self.db, A, 1, 1, 0)

    def test_parallel_confirmations(self):
        ids = [submit(self.db, user, 1, 2, 2) for user in (A, B)]
        barrier = Barrier(2, timeout=5)

        def confirm(bid):
            db = connect(self.path)
            try:
                barrier.wait()
                change(db, bid, "confirmed", farm=1)
                return True
            except ValueError as exc:
                self.assertIn("Недостаточно", str(exc))
                return False
            finally:
                db.close()

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(confirm, ids)), 1)
        self.assertEqual(available(self.db, 1), 1)
