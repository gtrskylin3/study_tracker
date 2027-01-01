import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from main import QApplication, QCheckBox, Tracker


class TrackerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.db"
        self.open_window()

    def open_window(self):
        self.w = Tracker(self.path)
        self.addCleanup(self.w.db.close)
        self.addCleanup(self.w.close)
        self.w.show()
        self.app.processEvents()

    def test_daily_time(self):
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        self.w.write("INSERT INTO study VALUES(0,?,90)", (yesterday,))
        self.w.hours.setValue(3)
        self.w.hours.setValue(2)
        self.w.minutes.setValue(45)
        self.assertIn("4 ч 15 мин", self.w.total.text())
        self.w.nav.button(2).click()
        self.assertEqual(self.w.hours.value(), 0)
        self.w.minutes.setValue(50)
        self.assertEqual(self.w.all_time.text(), "5 ч 05 мин")
        self.w.close()
        self.w.db.close()
        self.open_window()
        self.assertEqual((self.w.hours.value(), self.w.minutes.value()), (2, 45))

    def test_archive(self):
        self.w.nav.button(1).click()
        self.w.entry.setText("Решить задачи по графам")
        self.w.entry.returnPressed.emit()
        self.w.scroll.widget().findChild(QCheckBox).click()
        self.assertIsNone(self.w.scroll.widget().findChild(QCheckBox))
        self.w.close()
        self.w.db.close()
        self.open_window()
        self.w.tabs.button(1).click()
        self.assertIsNone(self.w.scroll.widget().findChild(QCheckBox))
        self.w.nav.button(1).click()
        self.w.tabs.button(1).click()
        check = self.w.scroll.widget().findChild(QCheckBox)
        self.assertTrue(check.isChecked())
        self.assertEqual(check.accessibleName(), "Решить задачи по графам")
        check.click()
        self.w.tabs.button(0).click()
        self.assertFalse(self.w.scroll.widget().findChild(QCheckBox).isChecked())
