import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

from PyQt6.QtCore import QStandardPaths, Qt, QTimer, QLocale, QDate
from PyQt6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget
)

SUBJECTS = ["Матанализ", "Дискретная математика", "Линейная алгебра"]
ACCENTS = ["#b6a0ff", "#78deca", "#ffba89"]
RU = QLocale("ru_RU")
STYLE = """
QWidget { color:#f2effa; font: 14px "Segoe UI"; }
#root { background:#101117; }
#side { background:#171820; border-right:1px solid #292a35; }
#panel { background:#1c1d28; border:1px solid #30313f; border-radius:18px; }
#brand { font-size:21px; font-weight:700; }
#title { font-size:29px; font-weight:700; }
#heading { font-size:17px; font-weight:600; }
#muted { color:#a5a6bc; font-size:13px; }
#accent { color:ACCENT; font-weight:600; }
QPushButton { background:#292b39; border:none; border-radius:10px; padding:11px 15px; }
QPushButton:hover { background:#393b4e; }
QPushButton:checked { background:#383447; color:ACCENT; font-weight:600; }
#nav { text-align:left; padding:16px 10px; background:transparent; }
#nav:hover { background:#242531; }
#nav:checked { background:#302e40; color:ACCENT; }
#add { background:ACCENT; color:#161521; font-weight:700; }
#add:hover { background:#e4deff; }
QLineEdit,QSpinBox { background:#13141d; border:1px solid #383948; border-radius:10px; padding:11px; }
QLineEdit:focus,QSpinBox:focus { border-color:ACCENT; }
QSpinBox { font-size:22px; font-weight:600; }
QSpinBox::up-button,
QSpinBox::down-button {
    width: 22px;
    height: 18px;
}
QScrollArea, #rows { border:none; background:transparent; }
QCheckBox::indicator { width:18px; height:18px; border:2px solid #74758a; border-radius:6px; }
QCheckBox::indicator:hover { border-color:ACCENT; }
QCheckBox::indicator:checked { background:ACCENT; border-color:ACCENT; }
#tick { color:#161521; font-weight:bold; }
#row { background:#242532; border-radius:10px; }
QScrollBar:vertical { width:7px; background:transparent; }
QScrollBar::handle:vertical { background:#505167; border-radius:3px; min-height:25px; }
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical { height:0; }
"""


def label(text, name="muted"):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setObjectName(name)
    return item


def button(text, name=""):
    item = QPushButton(text)
    item.setObjectName(name)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    return item


def box(parent, name="", horizontal=False, margin=0, stretch=0):
    frame = QFrame()
    frame.setObjectName(name)
    parent.addWidget(frame, stretch)
    layout = QHBoxLayout(frame) if horizontal else QVBoxLayout(frame)
    layout.setContentsMargins(*([margin] * 4))
    layout.setSpacing(10)
    return layout


def duration(minutes):
    return f"{minutes // 60} ч {minutes % 60:02} мин"


class Tracker(QWidget):
    def __init__(self, path):
        super().__init__()
        self.db = sqlite3.connect(path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS study(
                subject INTEGER, day TEXT, minutes INTEGER, PRIMARY KEY(subject, day));
            CREATE TABLE IF NOT EXISTS goals(
                id INTEGER PRIMARY KEY, subject INTEGER, title TEXT, completed TEXT);
        """)
        self.day = date.today()
        self.subject = 0
        self.setWindowTitle("Study Tracker • Подготовка к сессии")
        self.setObjectName("root")
        self.resize(1100, 740)
        self.setMinimumSize(980, 640)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        side = box(root, "side", margin=18)
        side.parentWidget().setFixedWidth(267)
        side.addSpacing(15)
        side.addWidget(label("◈   Study Tracker", "brand"))
        side.addSpacing(34)
        side.addWidget(label("ПРЕДМЕТЫ"))
        self.nav = QButtonGroup(self)
        for i, symbol in enumerate(["∫", "∩", "Σ"]):
            b = button(f"{symbol}    {SUBJECTS[i]}", "nav")
            b.setCheckable(True)
            self.nav.addButton(b, i)
            side.addWidget(b)
        self.nav.idClicked.connect(self.select)
        side.addStretch()
        side.addWidget(label("Всего по всем предметам"))
        self.all_time = label("", "brand")
        side.addWidget(self.all_time)
        side.addWidget(label("●  Автосохранение", "accent"))
        body = box(root, margin=30, stretch=1)
        body.setSpacing(18)
        header = box(body, horizontal=True)
        self.title = label("", "title")
        self.today = label("")
        header.addWidget(self.title)
        header.addStretch()
        header.addWidget(self.today)
        stats = box(body, "panel", True, 22)
        time = box(stats, stretch=1)
        time.addWidget(label("Время за сегодня", "heading"))
        fields = box(time, horizontal=True)
        self.hours, self.minutes = QSpinBox(), QSpinBox()
        for field, limit, suffix in [(self.hours, 24, " ч"), (self.minutes, 59, " мин")]:
            field.setRange(0, limit)
            field.setSuffix(suffix)
            field.setButtonSymbols(QSpinBox.ButtonSymbols.PlusMinus)
            field.setKeyboardTracking(False)
            field.valueChanged.connect(self.save_time)
            fields.addWidget(field)
        self.total = label("", "accent")
        time.addWidget(self.total)
        stats.addSpacing(24)
        chart = box(stats, stretch=1)
        chart.addWidget(label("Последние 7 дней", "heading"))
        chart.parentWidget().setMinimumHeight(132)
        bars = box(chart, horizontal=True)
        self.bars = []
        for _ in range(7):
            col = box(bars, stretch=1)
            col.addStretch()
            bar, day = QLabel(), label("")
            bar.setFixedWidth(19)
            col.addWidget(bar, alignment=Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(day, alignment=Qt.AlignmentFlag.AlignHCenter)
            self.bars.append((bar, day))

        tasks = box(body, "panel", margin=20, stretch=1)
        tabs = box(tasks, horizontal=True)
        self.tabs = QButtonGroup(self)
        for i in range(2):
            b = button("")
            b.setCheckable(True)
            self.tabs.addButton(b, i)
            tabs.addWidget(b)
        self.tabs.button(0).setChecked(True)
        self.tabs.idClicked.connect(self.show_goals)
        tabs.addStretch()
        entry = box(tasks, horizontal=True)
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("Что хотите сделать сегодня?")
        self.entry.setMaxLength(300)
        self.entry.returnPressed.connect(self.add_goal)
        entry.addWidget(self.entry)
        add = button("+  Добавить", "add")
        add.clicked.connect(self.add_goal)
        entry.addWidget(add)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        tasks.addWidget(self.scroll, 1)
        self.select(0)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check_day)
        self.timer.start(10000)

    def check_day(self):
        if date.today() != self.day:
            self.day = date.today()
            self.load_time()

    def select(self, index):
        self.subject = index
        self.nav.button(index).setChecked(True)
        self.setStyleSheet(STYLE.replace("ACCENT", ACCENTS[index]))
        self.title.setText(SUBJECTS[index])
        self.entry.clear()
        self.tabs.button(0).setChecked(True)
        self.load_time()
        self.show_goals()

    def load_time(self):
        self.today.setText(RU.toString(QDate.currentDate(), "dddd, d MMMM"))
        row = self.db.execute("SELECT minutes FROM study WHERE subject=? AND day=?",
                              (self.subject, self.day.isoformat())).fetchone()
        h, m = divmod(row[0] if row else 0, 60)
        for field, value, limit in [(self.hours, h, 24), (self.minutes, m, 0 if h == 24 else 59)]:
            field.blockSignals(True)
            field.setMaximum(limit)
            field.setValue(value)
            field.blockSignals(False)
        self.refresh_stats()

    def write(self, query, args):
        try:
            with self.db:
                self.db.execute(query, args)
            return True
        except sqlite3.Error as error:
            QMessageBox.warning(self, "Не удалось сохранить", str(error))
            return False

    def save_time(self):
        if self.day != date.today():
            self.check_day()
            return
        hours = self.hours.value()
        self.minutes.blockSignals(True)
        self.minutes.setMaximum(0 if hours == 24 else 59)
        self.minutes.blockSignals(False)
        value = hours * 60 + self.minutes.value()
        if self.write("INSERT OR REPLACE INTO study VALUES(?,?,?)",
                      (self.subject, self.day.isoformat(), value)):
            self.refresh_stats()
        else:
            self.load_time()

    def refresh_stats(self):
        data = dict(self.db.execute("SELECT day, minutes FROM study WHERE subject=?", (self.subject,)))
        self.total.setText("За всё время   " + duration(sum(data.values())))
        self.all_time.setText(duration(self.db.execute("SELECT coalesce(sum(minutes),0) FROM study").fetchone()[0]))
        days = [self.day - timedelta(days=i) for i in range(6, -1, -1)]
        values = [data.get(d.isoformat(), 0) for d in days]
        for (bar, caption), d, value in zip(self.bars, days, values):
            caption.setText(RU.dayName(d.isoweekday(), QLocale.FormatType.ShortFormat))
            bar.setFixedHeight(6 + round(57 * value / max(1, max(values))))
            color = ACCENTS[self.subject] if value else "#3b3c4d"
            bar.setStyleSheet(f"background:{color}; border-radius:3px")
            bar.setToolTip(f"{d:%d.%m} · {duration(value)}")

    def add_goal(self):
        title = self.entry.text().strip()
        if title and self.write("INSERT INTO goals(subject,title) VALUES(?,?)", (self.subject, title)):
            self.entry.clear()
            self.tabs.button(0).setChecked(True)
            self.show_goals()

    def toggle(self, key, done):
        self.write("UPDATE goals SET completed=? WHERE id=?", (date.today().isoformat() if done else None, key))
        self.show_goals()

    def show_goals(self):
        done = self.tabs.checkedId()
        records = self.db.execute("SELECT id,title,completed FROM goals WHERE subject=? ORDER BY completed DESC,id DESC",
                                  (self.subject,)).fetchall()
        completed = sum(bool(r[2]) for r in records)
        self.tabs.button(0).setText(f"Цели на день   {len(records)-completed}")
        self.tabs.button(1).setText(f"Выполнено   {completed}")
        content = QWidget()
        content.setObjectName("rows")
        rows = QVBoxLayout(content)
        rows.setContentsMargins(0, 5, 6, 0)
        for key, title, stamp in records:
            if bool(stamp) != done:
                continue
            row = box(rows, "row", True, 12)
            check = QCheckBox()
            check.setAccessibleName(title)
            check.setChecked(bool(stamp))
            check.clicked.connect(lambda state, k=key: self.toggle(k, state))
            if stamp:
                tick = label("✓", "tick")
                tick.setParent(check)
                tick.setGeometry(0, 0, 22, 22)
                tick.setAlignment(Qt.AlignmentFlag.AlignCenter)
                tick.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            row.addWidget(check)
            text = label(title, "task")
            text.setWordWrap(True)
            row.addWidget(text, 1)
            if stamp:
                row.addWidget(label(date.fromisoformat(stamp).strftime("%d.%m.%Y")))
        if not rows.count():
            rows.addStretch()
            rows.addWidget(label("Выполненные цели появятся здесь" if done else "Добавьте первую цель на сегодня" if not records else "Все цели выполнены!"),
                           alignment=Qt.AlignmentFlag.AlignCenter)
        rows.addStretch()
        self.scroll.setWidget(content)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("StudyTracker")
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    try:
        folder.mkdir(parents=True, exist_ok=True)
        window = Tracker(folder / "study.sqlite3")
    except (OSError, sqlite3.Error) as exc:
        QMessageBox.critical(None, "Ошибка открытия данных", str(exc))
        sys.exit(1)
    window.show()
    sys.exit(app.exec())
