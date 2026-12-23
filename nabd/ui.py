# -*- coding: utf-8 -*-
"""واجهة نبض شورتس: كابشن من فيديو، سكريبت بصوت، ولقطات من فيديو طويل."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import traceback

from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import asr, config, highlights, render, tts
from .library import Library

QSS = f"""
QWidget {{
    background: {config.C_BG};
    color: {config.C_TEXT};
    font-family: "IBM Plex Sans Arabic", "Segoe UI", sans-serif;
    font-size: 13px;
}}
QFrame#sidebar {{ background: {config.C_SIDEBAR}; border: none; border-left: 1px solid #1A2130; }}
QLabel {{ background: transparent; }}
QFrame#card QLabel {{ background: transparent; }}
QWidget#pagebody {{ background: transparent; }}
QFrame#card {{ background: {config.C_CARD}; border: 1px solid {config.C_LINE}; border-radius: 14px; }}
QLabel#title {{ font-size: 22px; font-weight: 700; }}
QLabel#sub {{ color: {config.C_MUTED}; font-size: 12px; }}
QLabel#cardtitle {{ font-size: 14px; font-weight: 700; color: {config.C_TEXT}; }}
QLabel#muted {{ color: {config.C_MUTED}; }}
QLabel#dim {{ color: {config.C_DIM}; font-size: 11px; }}
QLabel#brand {{ font-size: 17px; font-weight: 700; }}
QLabel#pill {{ background: #17202B; color: {config.C_MUTED}; border-radius: 9px; padding: 3px 9px; font-size: 11px; }}
QLabel#pillok {{ background: #10281F; color: {config.C_OK}; border-radius: 9px; padding: 3px 9px; font-size: 11px; }}
QLabel#pillwarn {{ background: #2A1E10; color: {config.C_ACCENT_2}; border-radius: 9px; padding: 3px 9px; font-size: 11px; }}
QPushButton {{
    background: {config.C_CARD_HI}; border: 1px solid #2A3444; border-radius: 9px;
    padding: 8px 14px; color: {config.C_TEXT};
}}
QPushButton:hover {{ background: #202836; }}
QPushButton:pressed {{ background: #1B2230; }}
QPushButton:disabled {{ color: #4C566A; border-color: #1E2634; background: #131924; }}
QPushButton#primary {{ background: {config.C_ACCENT}; color: #05231F; border: none; font-weight: 700; }}
QPushButton#primary:hover {{ background: #3AE0CB; }}
QPushButton#primary:disabled {{ background: #1C3B38; color: #4E7A75; }}
QPushButton#nav {{
    text-align: right; padding: 11px 14px; border-radius: 10px;
    background: transparent; border: 1px solid transparent; color: {config.C_MUTED};
}}
QPushButton#nav:hover {{ background: #121924; color: {config.C_TEXT}; }}
QPushButton#nav:checked {{ background: #16202B; color: {config.C_ACCENT}; border-color: #1E3A3A; }}
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox {{
    background: #0F141C; border: 1px solid {config.C_LINE}; border-radius: 9px;
    padding: 7px 10px; color: {config.C_TEXT};
    selection-background-color: {config.C_ACCENT}; selection-color: #05231F;
}}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: #121924; border: 1px solid {config.C_LINE}; selection-background-color: #1C2634; }}
QTableWidget {{
    background: #0F141C; border: 1px solid {config.C_LINE}; border-radius: 10px;
    gridline-color: #1B2230; selection-background-color: #17222E;
}}
QHeaderView::section {{ background: #131A24; color: {config.C_MUTED}; border: none; padding: 8px; font-weight: 600; }}
QProgressBar {{
    background: #0F141C; border: 1px solid {config.C_LINE}; border-radius: 6px;
    height: 8px; text-align: center; color: transparent;
}}
QProgressBar::chunk {{ background: {config.C_ACCENT}; border-radius: 6px; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #253040; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QSlider::groove:horizontal {{ height: 4px; background: {config.C_LINE}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 15px; height: 15px; margin: -6px 0; border-radius: 8px; background: {config.C_ACCENT}; }}
QCheckBox {{ color: {config.C_MUTED}; }}
"""


# ------------------------------------------------------------------ أدوات UI
class Worker(QThread):
    progress = Signal(int, str)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self._fn = fn

    def run(self):
        try:
            result = self._fn(lambda pct, msg="": self.progress.emit(int(pct), msg))
        except Exception as exc:  # noqa: BLE001
            detail = str(exc).strip() or exc.__class__.__name__
            print(traceback.format_exc(), file=sys.stderr)
            self.failed.emit(detail)
            return
        self.done.emit(result)


def card(parent=None):
    f = QFrame(parent)
    f.setObjectName("card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(10)
    return f, lay


def card_title(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("cardtitle")
    return lb


def make_button(text: str, primary: bool = False) -> QPushButton:
    b = QPushButton(text)
    if primary:
        b.setObjectName("primary")
    b.setCursor(Qt.PointingHandCursor)
    return b


def make_progress() -> QProgressBar:
    p = QProgressBar()
    p.setRange(0, 100)
    p.setValue(0)
    p.setTextVisible(False)
    p.setFixedHeight(8)
    return p


def open_path(path: str):
    if not path or not os.path.exists(path):
        return
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))


def open_folder(path: str):
    if path and os.path.exists(path):
        open_path(os.path.dirname(path))


class NavButton(QPushButton):
    """زر السايدبار بأيقونة مرسومة جوه الزر نفسه."""

    def __init__(self, text: str, kind: str, parent=None):
        super().__init__("", parent)
        self.label = text
        self.kind = kind
        self.setObjectName("nav")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(44)
        self.setLayoutDirection(Qt.RightToLeft)

    def paintEvent(self, event):  # noqa: N802
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing)
        f = self.font()
        f.setPointSizeF(10.5)
        f.setBold(self.isChecked())
        p.setFont(f)
        p.setPen(QColor(config.C_ACCENT if self.isChecked() else config.C_TEXT))
        p.drawText(self.rect().adjusted(10, 0, -44, 0), Qt.AlignRight | Qt.AlignVCenter, self.label)
        p.setRenderHint(QPainter.Antialiasing)
        col = QColor(config.C_ACCENT if self.isChecked() else config.C_MUTED)
        pen = QPen(col, 1.8)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        # الأيقونة على أقصى اليمين في واجهة RTL
        x = self.width() - 26
        y = self.height() / 2
        if self.kind == "caption":
            p.drawRoundedRect(x - 9, y - 7, 18, 14, 3, 3)
            p.drawLine(int(x - 5), int(y + 3), int(x + 5), int(y + 3))
            p.drawLine(int(x - 5), int(y - 2), int(x + 1), int(y - 2))
        elif self.kind == "script":
            p.drawLine(int(x - 9), int(y - 6), int(x + 9), int(y - 6))
            p.drawLine(int(x - 9), int(y), int(x + 4), int(y))
            p.drawLine(int(x - 9), int(y + 6), int(x + 7), int(y + 6))
        elif self.kind == "library":
            for i, off in enumerate((-7, -1, 5)):
                p.drawRoundedRect(x - 8, int(y + off - 3), 13, 6, 2, 2)
            p.drawLine(int(x + 6), int(y - 9), int(x + 6), int(y + 9))
        elif self.kind == "clips":
            p.drawRoundedRect(x - 9, y - 7, 12, 14, 2, 2)
            p.drawRoundedRect(x - 2, y - 7, 11, 14, 2, 2)
        else:
            p.drawEllipse(int(x - 3), int(y - 3), 6, 6)
            p.drawEllipse(int(x - 9), int(y - 9), 18, 18)
            for dx, dy in ((0, -11), (0, 11), (-11, 0), (11, 0)):
                p.drawLine(int(x + dx * 0.75), int(y + dy * 0.75), int(x + dx), int(y + dy))
        p.end()


def page_header(title: str, sub: str) -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 6)
    lay.setSpacing(2)
    t = QLabel(title)
    t.setObjectName("title")
    s = QLabel(sub)
    s.setObjectName("sub")
    lay.addWidget(t)
    lay.addWidget(s)
    return w


def scrollable(inner: QWidget) -> QScrollArea:
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setWidget(inner)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    return sa


def hline() -> QFrame:
    f = QFrame()
    f.setFixedHeight(1)
    f.setStyleSheet(f"background: {config.C_LINE};")
    return f


# ------------------------------------------------------------------ صفحة الكابشن
class CaptionPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.video_path = ""
        self.segs = []
        self.project_id = ""
        self._worker = None
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(22, 18, 22, 22)
        lay.setSpacing(14)
        lay.addWidget(page_header("اكتب الكلام اللي في الفيديو", "بتختار فيديو، والبرنامج يسمعه ويكتب اللي بيتقال فيه، وانت تصلّح الكلام، والشورت يطلع جاهز."))

        # 1) الفيديو
        c1, l1 = card()
        l1.addWidget(card_title("١. اختار الفيديو"))
        row = QHBoxLayout()
        self.btn_pick = make_button("اختار فيديو")
        self.btn_pick.clicked.connect(self.pick_video)
        self.lbl_video = QLabel("مفيش فيديو لسه")
        self.lbl_video.setObjectName("muted")
        row.addWidget(self.btn_pick)
        row.addWidget(self.lbl_video, 1)
        self.lbl_info = QLabel("")
        self.lbl_info.setObjectName("dim")
        row.addWidget(self.lbl_info)
        l1.addLayout(row)

        # 2) الكلام
        c2, l2 = card()
        top = QHBoxLayout()
        top.addWidget(card_title("٢. الكلام اللي بيتقال"))
        top.addStretch(1)
        self.pill_model = QLabel("ملف تفريغ الكلام")
        self.pill_model.setObjectName("pillwarn")
        top.addWidget(self.pill_model)
        l2.addLayout(top)

        row2 = QHBoxLayout()
        self.combo_model = QComboBox()
        for key, info in asr.MODELS.items():
            self.combo_model.addItem(info["label"], key)
        _mk = config.load_settings().get("model_key", "egyptian")
        _mi = self.combo_model.findData(_mk)
        self.combo_model.setCurrentIndex(_mi if _mi >= 0 else 0)
        self.combo_model.currentIndexChanged.connect(self._on_model_change)
        self.combo_lang = QComboBox()
        for key, label in asr.LANGS.items():
            self.combo_lang.addItem(label, key)
        self.btn_download = make_button("نزّل ملف تفريغ الكلام")
        self.btn_download.clicked.connect(self.download_model)
        self.btn_asr = make_button("اسمع الفيديو واكتب الكلام", primary=True)
        self.btn_asr.clicked.connect(self.run_asr)
        self.btn_asr.setEnabled(False)
        row2.addWidget(self.combo_model)
        row2.addWidget(self.combo_lang)
        row2.addWidget(self.btn_download)
        row2.addStretch(1)
        self.btn_asr.setMinimumWidth(250)
        row2.addWidget(self.btn_asr)
        l2.addLayout(row2)

        self.pbar = make_progress()
        self.pbar.setVisible(False)
        self.status = QLabel("")
        self.status.setObjectName("dim")
        self.status.setVisible(False)
        l2.addWidget(self.pbar)
        l2.addWidget(self.status)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["من", "إلى", "الكلام"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(False)
        self.table.setMinimumHeight(210)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Fixed)
        hh.setSectionResizeMode(1, QHeaderView.Fixed)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 82)
        self.table.setColumnWidth(1, 82)
        self.table.setEditTriggers(
            QAbstractItemView.DoubleClicked | QAbstractItemView.SelectedClicked | QAbstractItemView.EditKeyPressed
        )
        l2.addWidget(self.table)

        row3 = QHBoxLayout()
        b_del = make_button("امسح اللقطة المختارة")
        b_del.clicked.connect(self.delete_row)
        b_add = make_button("+ لقطة")
        b_add.clicked.connect(self.add_row)
        self.lbl_count = QLabel("مفيش لقطات")
        self.lbl_count.setObjectName("dim")
        row3.addWidget(b_del)
        row3.addWidget(b_add)
        row3.addStretch(1)
        row3.addWidget(self.lbl_count)
        l2.addLayout(row3)

        # 3) الشكل والتصدير
        c3, l3 = card()
        l3.addWidget(card_title("٣. شكل الفيديو"))
        row4 = QHBoxLayout()
        row4.addWidget(QLabel("طريقة العرض:"))
        self.combo_mode = QComboBox()
        self.combo_mode.addItem("الخلفية", "blur")
        self.combo_mode.addItem("الفيديو يملأ الشاشة", "crop")
        row4.addWidget(self.combo_mode)
        row4.addSpacing(12)
        row4.addWidget(QLabel("كبر الخط:"))
        self.spin_size = QSpinBox()
        self.spin_size.setRange(64, 132)
        self.spin_size.setSingleStep(4)
        self.spin_size.setValue(int(config.load_settings().get("caption_size", 96)))
        row4.addWidget(self.spin_size)
        row4.addStretch(1)
        self.btn_render = make_button("اعمل الشورت", primary=True)
        self.btn_render.clicked.connect(self.run_render)
        self.btn_render.setEnabled(False)
        row4.addWidget(self.btn_render)
        l3.addLayout(row4)

        self.pbar2 = make_progress()
        self.pbar2.setVisible(False)
        self.status2 = QLabel("")
        self.status2.setObjectName("dim")
        self.status2.setVisible(False)
        l3.addWidget(self.pbar2)
        l3.addWidget(self.status2)

        self.result = ResultBox()
        l3.addWidget(self.result)

        lay.addWidget(c1)
        lay.addWidget(c2)
        lay.addWidget(c3)
        lay.addStretch(1)
        outer.addWidget(scrollable(inner))

    # ------------------------------------------------------------ منطق
    def _settings(self):
        return config.load_settings()

    def _on_model_change(self):
        s = self._settings()
        s["model_key"] = self.combo_model.currentData()
        config.save_settings(s)
        self.refresh_model_state()

    def refresh_model_state(self):
        s = self._settings()
        key = self.combo_model.currentData()
        ok = asr.ready(s["model_dir"], key)
        if ok:
            self.pill_model.setText("ملف تفريغ الكلام جاهز")
            self.pill_model.setObjectName("pillok")
            self.btn_download.setVisible(False)
        else:
            self.pill_model.setText("ملف تفريغ الكلام مش موجود")
            self.pill_model.setObjectName("pillwarn")
            self.btn_download.setVisible(True)
        self.pill_model.style().unpolish(self.pill_model)
        self.pill_model.style().polish(self.pill_model)
        self.btn_asr.setEnabled(bool(self.video_path) and ok)

    def pick_video(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "اختار الفيديو", "", "فيديوهات (*.mp4 *.mov *.mkv *.avi *.webm *.m4v)"
        )
        if not path:
            return
        self._set_video(path)

    def _set_video(self, path: str):
        self.video_path = path
        info = config.probe(path)
        self.lbl_video.setText(os.path.basename(path))
        self.lbl_video.setToolTip(path)
        self.lbl_info.setText(
            _size_line(info)
        )
        self.btn_asr.setEnabled(asr.ready(self._settings()["model_dir"], self.combo_model.currentData()))
        p = self.win.library.upsert_project(path, info)
        self.project_id = p["id"]
        self.segs = [dict(s) for s in p.get("segments", [])]
        if self.segs:
            self.fill_table()
            self.lbl_count.setText(
                f"{len(self.segs)} لقطة محفوظة من قبل — عدّل أو اسمع الفيديو من جديد"
            )
        else:
            self.table.setRowCount(0)
            self.lbl_count.setText("مفيش لقطات")
        if p.get("settings"):
            st = p["settings"]
            idx = self.combo_mode.findData(st.get("mode", "blur"))
            if idx >= 0:
                self.combo_mode.setCurrentIndex(idx)
            if st.get("size"):
                self.spin_size.setValue(int(st["size"]))

    def download_model(self):
        key = self.combo_model.currentData()
        s = self._settings()
        self.pbar.setVisible(True)
        self.status.setVisible(True)
        self.status.setText("بينزّل ملف تفريغ الكلام…")
        self.btn_download.setEnabled(False)

        def job(prog):
            asr.ensure_all(s["model_dir"], key, on_progress=prog)
            return True

        self._run(job, self._download_done, self._failed)

    def _download_done(self, _):
        self.pbar.setVisible(False)
        self.status.setVisible(False)
        self.btn_download.setEnabled(True)
        self.refresh_model_state()
        QMessageBox.information(self, "تم", "ملف تفريغ الكلام اتحمّل. تقدر تسمع الفيديو دلوقتي.")

    def run_asr(self):
        if not self.video_path:
            return
        key = self.combo_model.currentData()
        lang = self.combo_lang.currentData()
        s = self._settings()
        self.pbar.setVisible(True)
        self.status.setVisible(True)
        self.btn_asr.setEnabled(False)
        self.pbar.setValue(0)
        self._asr_key, self._asr_lang = key, lang

        def job(prog):
            work = tempfile.mkdtemp(prefix="nabd_asr_")
            prog(1, "بيطلع الصوت من الفيديو…")
            audio = os.path.join(work, "audio.wav")
            render.extract_audio(self.video_path, audio)
            prog(3, "بيسمع الكلام…")
            segs = asr.transcribe(
                s["model_dir"], key, audio, work, threads=s["threads"], lang=lang,
                on_progress=lambda p: prog(3 + int(0.96 * p), "بيسمع الكلام…"),
            )
            return segs

        self._run(job, self._asr_done, self._failed)

    def _asr_done(self, segs):
        self.pbar.setVisible(False)
        self.status.setVisible(False)
        self.btn_asr.setEnabled(True)
        self.segs = segs or []
        self.fill_table()
        if self.project_id and self.segs:
            self.win.library.set_segments(
                self.project_id, self.segs,
                getattr(self, "_asr_key", None), getattr(self, "_asr_lang", None),
            )

    def fill_table(self):
        self.table.setRowCount(len(self.segs))
        for i, s in enumerate(self.segs):
            a = QTableWidgetItem(_fmt_time(s["start"]))
            a.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            a.setTextAlignment(Qt.AlignCenter)
            b = QTableWidgetItem(_fmt_time(s["end"]))
            b.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            b.setTextAlignment(Qt.AlignCenter)
            c = QTableWidgetItem(s["text"])
            c.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(i, 0, a)
            self.table.setItem(i, 1, b)
            self.table.setItem(i, 2, c)
            self.table.setRowHeight(i, 34)
        self.lbl_count.setText(f"{len(self.segs)} لقطة — عدّل الكلام براحتك قبل ما تعمل الفيديو")
        self.btn_render.setEnabled(bool(self.segs))

    def delete_row(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for r in rows:
            self.table.removeRow(r)
            if 0 <= r < len(self.segs):
                self.segs.pop(r)
        self.lbl_count.setText(f"{len(self.segs)} لقطة")
        self.btn_render.setEnabled(bool(self.table.rowCount()))

    def add_row(self):
        last_end = 0.0
        if self.table.rowCount():
            last = self.table.item(self.table.rowCount() - 1, 1)
            if last:
                last_end = _parse_time(last.text())
        self.table.insertRow(self.table.rowCount())
        r = self.table.rowCount() - 1
        for col, val in enumerate([_fmt_time(last_end), _fmt_time(last_end + 3), ""]):
            it = QTableWidgetItem(val)
            if col < 2:
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                it.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(r, col, it)
        self.table.setRowHeight(r, 34)
        self.table.editItem(self.table.item(r, 2))

    def collect_captions(self):
        caps = []
        for r in range(self.table.rowCount()):
            a = self.table.item(r, 0)
            b = self.table.item(r, 1)
            t = self.table.item(r, 2)
            if not (a and b and t):
                continue
            text = t.text().strip()
            if not text:
                continue
            caps.append((_parse_time(a.text()), _parse_time(b.text()), text))
        return caps

    def run_render(self):
        caps = self.collect_captions()
        if not caps or not self.video_path:
            return
        s = self._settings()
        mode = self.combo_mode.currentData()
        size = self.spin_size.value()
        out_dir = s["output_dir"]
        os.makedirs(out_dir, exist_ok=True)
        base = os.path.splitext(os.path.basename(self.video_path))[0]
        out = os.path.join(out_dir, f"{base}_short.mp4")
        n = 2
        while os.path.exists(out):
            out = os.path.join(out_dir, f"{base}_short{n}.mp4")
            n += 1
        self.pbar2.setVisible(True)
        self.status2.setVisible(True)
        self.btn_render.setEnabled(False)

        def job(prog):
            return render.render_captioned_video(
                self.video_path, caps, out, mode=mode, size=size, on_progress=prog
            )

        self._render_out = out
        self._run(job, self._render_done, self._failed)

    def _render_done(self, result):
        self.pbar2.setVisible(False)
        self.status2.setVisible(False)
        self.btn_render.setEnabled(True)
        out = self._render_out
        self.result.show_video(out)
        self.win.library.add_output(out, "caption", self.project_id)
        if self.project_id:
            self.win.library.set_settings(self.project_id, {
                "mode": self.combo_mode.currentData(),
                "size": self.spin_size.value(),
            })

    def load_project(self, proj: dict):
        """يفتح مشروع محفوظ بتفريغه وإعداداته."""
        self.project_id = proj.get("id", "")
        self.video_path = proj.get("path", "")
        info = config.probe(self.video_path) if os.path.exists(self.video_path) else {}
        self.lbl_video.setText(proj.get("name") or os.path.basename(self.video_path))
        self.lbl_video.setToolTip(self.video_path)
        dur = info.get("duration") or proj.get("duration") or 0
        w = info.get("width") or proj.get("width") or 0
        h = info.get("height") or proj.get("height") or 0
        self.lbl_info.setText(_size_line({"duration": dur, "width": w, "height": h}))
        self.segs = [dict(s) for s in proj.get("segments", [])]
        if self.segs:
            self.fill_table()
        else:
            self.table.setRowCount(0)
            self.lbl_count.setText("مفيش لقطات — دوس «اسمع الفيديو واكتب الكلام»")
        key = proj.get("model_key")
        if key:
            i = self.combo_model.findData(key)
            if i >= 0:
                self.combo_model.setCurrentIndex(i)
        st = proj.get("settings") or {}
        i = self.combo_mode.findData(st.get("mode", "blur"))
        if i >= 0:
            self.combo_mode.setCurrentIndex(i)
        if st.get("size"):
            self.spin_size.setValue(int(st["size"]))
        self.refresh_model_state()

    # ------------------------------------------------------------ مشترك
    def _run(self, job, on_done, on_fail):
        self._worker = Worker(job, self)
        self._worker.progress.connect(self._on_progress)
        self._worker.done.connect(on_done)
        self._worker.failed.connect(on_fail)
        self._worker.start()

    def _on_progress(self, pct, msg):
        for bar, lbl in ((self.pbar, self.status), (self.pbar2, self.status2)):
            if bar.isVisible():
                bar.setValue(pct)
                if msg:
                    lbl.setText(msg)

    def _failed(self, msg):
        for bar, lbl in ((self.pbar, self.status), (self.pbar2, self.status2)):
            bar.setVisible(False)
            lbl.setVisible(False)
        self.btn_asr.setEnabled(bool(self.video_path))
        self.btn_render.setEnabled(bool(self.table.rowCount()))
        self.btn_download.setEnabled(True)
        QMessageBox.warning(self, "حصلت مشكلة", msg)


def _size_line(info: dict) -> str:
    """مدة الفيديو وشكله بكلام عادي."""
    dur = config.human_dur(info.get("duration") or 0)
    w = info.get("width") or 0
    h = info.get("height") or 0
    if not w or not h:
        return dur
    if h > w:
        shape = "عمودي"
    elif h == w:
        shape = "مربع"
    else:
        shape = "بالعرض"
    return f"{dur} • {shape}"


_BIDI = "\u2066\u2067\u2068\u2069\u200e\u200f\u202a\u202b\u202c\u202d\u202e"
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def _fmt_time(sec: float) -> str:
    """وقت بصيغة 0:02.6 — بالعُشر عشان اللقطة القصيرة متضيعش."""
    sec = max(0.0, float(sec or 0))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec - h * 3600 - m * 60
    if h:
        return config.L(f"{h}:{m:02d}:{s:04.1f}")
    return config.L(f"{m}:{s:04.1f}")


def _parse_time(text: str) -> float:
    t = (text or "").translate({ord(c): None for c in _BIDI}).translate(_AR_DIGITS)
    t = t.strip().replace("٫", ".").replace("،", "").replace(",", "")
    if not t:
        return 0.0
    try:
        nums = [float(p) for p in t.split(":")]
    except ValueError:
        return 0.0
    if len(nums) == 3:
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    if len(nums) == 2:
        return nums[0] * 60 + nums[1]
    return nums[0]


class ResultBox(QFrame):
    """صندوق نتيجة الرندر: صورة + مسار + أزرار فتح."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setVisible(False)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 6, 0, 0)
        lay.setSpacing(14)
        self.thumb = QLabel()
        self.thumb.setFixedSize(126, 224)
        self.thumb.setStyleSheet(f"background: #0B1017; border: 1px solid {config.C_LINE}; border-radius: 10px;")
        self.thumb.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.thumb)
        right = QVBoxLayout()
        self.title = QLabel("الفيديو جاهز")
        self.title.setObjectName("cardtitle")
        self.path = QLabel("")
        self.path.setObjectName("muted")
        self.path.setWordWrap(True)
        right.addWidget(self.title)
        right.addWidget(self.path)
        right.addStretch(1)
        btns = QHBoxLayout()
        self.b_play = make_button("شغّل الفيديو", primary=True)
        self.b_open = make_button("افتح مكان الملف")
        btns.addWidget(self.b_play)
        btns.addWidget(self.b_open)
        btns.addStretch(1)
        right.addLayout(btns)
        lay.addLayout(right, 1)
        self._path = ""
        self.b_play.clicked.connect(lambda: open_path(self._path))
        self.b_open.clicked.connect(lambda: open_folder(self._path))

    def show_video(self, path: str):
        self._path = path
        self.path.setText(path)
        frame = os.path.join(tempfile.gettempdir(), "nabd_preview.jpg")
        try:
            render.extract_frame(path, 2.0, frame, width=240)
            pm = QPixmap(frame)
            if not pm.isNull():
                self.thumb.setPixmap(pm.scaled(126, 224, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        except Exception:
            pass
        self.setVisible(True)


# ------------------------------------------------------------------ صفحة السكريبت
class ScriptPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.bg_kind = "gradient"
        self.bg_file = ""
        self._worker = None
        self._out = ""
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(22, 18, 22, 22)
        lay.setSpacing(14)
        lay.addWidget(page_header("اعمل فيديو من كلام بتكتبه", "بتكتب الكلام اللي عايز تقوله، والبرنامج يعمل الصوت ويحطه على الفيديو مع الكتابة."))

        c1, l1 = card()
        l1.addWidget(card_title("الكلام"))
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText(
            "اكتب كل جملة في سطر لوحدها…\nمثال:\nجربت أكتر من برنامج عشان أعمل شورتس\nالبرنامج ده بيعمل كل حاجة لوحده\nنزّلوه من اللينك اللي في الوصف"
        )
        self.edit.setMinimumHeight(190)
        self.edit.setLayoutDirection(Qt.RightToLeft)
        self.edit.setStyleSheet("QPlainTextEdit { padding: 10px 12px; }")
        l1.addWidget(self.edit)
        self.lbl_lines = QLabel("0 سطر")
        self.lbl_lines.setObjectName("dim")
        self.edit.textChanged.connect(self._count)
        l1.addWidget(self.lbl_lines)

        c2, l2 = card()
        l2.addWidget(card_title("الصوت والخلفية"))
        row = QHBoxLayout()
        row.addWidget(QLabel("الصوت:"))
        self.combo_voice = QComboBox()
        for key, (_v, label) in tts.VOICES.items():
            self.combo_voice.addItem(label, key)
        row.addWidget(self.combo_voice)
        row.addSpacing(10)
        row.addWidget(QLabel("السرعة:"))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(-20, 30)
        self.slider.setValue(int(config.load_settings().get("rate", 0)))
        self.slider.setFixedWidth(150)
        self.slider.valueChanged.connect(self._rate_label)
        row.addWidget(self.slider)
        self.lbl_rate = QLabel("عادي")
        self.lbl_rate.setObjectName("dim")
        row.addWidget(self.lbl_rate)
        row.addStretch(1)
        l2.addLayout(row)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("الخلفية:"))
        self.combo_bg = QComboBox()
        self.combo_bg.addItem("خلفية جاهزة من البرنامج", "gradient")
        self.combo_bg.addItem("صورة من جهازك", "image")
        self.combo_bg.addItem("فيديو من جهازك", "video")
        self.combo_bg.currentIndexChanged.connect(self._bg_changed)
        row2.addWidget(self.combo_bg)
        self.lbl_bg = QLabel("")
        self.lbl_bg.setObjectName("dim")
        row2.addWidget(self.lbl_bg, 1)
        l2.addLayout(row2)

        c3, l3 = card()
        row3 = QHBoxLayout()
        l3.addWidget(card_title("اعمل الفيديو"))
        self.btn_make = make_button("اعمل الفيديو", primary=True)
        self.btn_make.clicked.connect(self.run)
        row3.addStretch(1)
        row3.addWidget(self.btn_make)
        l3.addLayout(row3)
        self.pbar = make_progress()
        self.pbar.setVisible(False)
        self.status = QLabel("")
        self.status.setObjectName("dim")
        self.status.setVisible(False)
        l3.addWidget(self.pbar)
        l3.addWidget(self.status)
        self.result = ResultBox()
        l3.addWidget(self.result)

        lay.addWidget(c1)
        lay.addWidget(c2)
        lay.addWidget(c3)
        lay.addStretch(1)
        outer.addWidget(scrollable(inner))

    def _count(self):
        n = len([x for x in self.edit.toPlainText().splitlines() if x.strip()])
        self.lbl_lines.setText(f"{n} سطر — كل سطر هيطلع لوحده على الشاشة")

    def _rate_label(self, v):
        self.lbl_rate.setText("عادي" if v == 0 else (f"أسرع {v}%" if v > 0 else f"أبطأ {abs(v)}%"))

    def _bg_changed(self):
        kind = self.combo_bg.currentData()
        self.bg_kind = kind
        if kind == "gradient":
            self.bg_file = ""
            self.lbl_bg.setText("")
            return
        if kind == "image":
            path, _ = QFileDialog.getOpenFileName(self, "اختار صورة", "", "صور (*.png *.jpg *.jpeg *.webp)")
        else:
            path, _ = QFileDialog.getOpenFileName(self, "اختار فيديو", "", "فيديوهات (*.mp4 *.mov *.mkv *.webm)")
        if not path:
            self.combo_bg.setCurrentIndex(0)
            self.bg_kind = "gradient"
            return
        self.bg_file = path
        self.lbl_bg.setText(os.path.basename(path))

    def run(self):
        lines = [x.strip() for x in self.edit.toPlainText().splitlines() if x.strip()]
        if not lines:
            QMessageBox.information(self, "فاضي", "اكتب الكلام الأول.")
            return
        s = config.load_settings()
        out_dir = s["output_dir"]
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, "script_short.mp4")
        n = 2
        while os.path.exists(out):
            out = os.path.join(out_dir, f"script_short{n}.mp4")
            n += 1
        self._out = out
        voice = self.combo_voice.currentData()
        rate = self.slider.value()
        s["rate"] = rate
        config.save_settings(s)
        self.pbar.setVisible(True)
        self.status.setVisible(True)
        self.btn_make.setEnabled(False)

        def job(prog):
            return render.render_script(
                lines, voice, rate, self.bg_kind, self.bg_file, out,
                size=int(s.get("caption_size", 96)), on_progress=prog,
            )

        self._worker = Worker(job, self)
        self._worker.progress.connect(self._on_progress)
        self._worker.done.connect(self._done)
        self._worker.failed.connect(self._failed)
        self._worker.start()

    def _on_progress(self, pct, msg):
        self.pbar.setValue(pct)
        if msg:
            self.status.setText(msg)

    def _done(self, _res):
        self.pbar.setVisible(False)
        self.status.setVisible(False)
        self.btn_make.setEnabled(True)
        self.result.show_video(self._out)
        self.win.library.add_output(self._out, "script")

    def _failed(self, msg):
        self.pbar.setVisible(False)
        self.status.setVisible(False)
        self.btn_make.setEnabled(True)
        QMessageBox.warning(self, "حصلت مشكلة", msg)


# ------------------------------------------------------------------ صفحة اللقطات
class HighlightsPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.video_path = ""
        self.cands = []
        self._worker = None
        self.outputs = []
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(22, 18, 22, 22)
        lay.setSpacing(14)
        lay.addWidget(page_header("طلّع شورتس من فيديو طويل", "بتختار فيديو طويل، والبرنامج يدوّر على أحسن اللقطات، وانت تختار اللي تعمله شورت."))

        c1, l1 = card()
        l1.addWidget(card_title("١. اختار الفيديو"))
        row = QHBoxLayout()
        b = make_button("اختار فيديو")
        b.clicked.connect(self.pick_video)
        self.lbl_video = QLabel("مفيش فيديو لسه")
        self.lbl_video.setObjectName("muted")
        self.lbl_info = QLabel("")
        self.lbl_info.setObjectName("dim")
        row.addWidget(b)
        row.addWidget(self.lbl_video, 1)
        row.addWidget(self.lbl_info)
        l1.addLayout(row)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("طول الشورت:"))
        self.combo_len = QComboBox()
        for v in (15, 20, 30, 45, 60):
            self.combo_len.addItem(f"{v} ثانية", v)
        self.combo_len.setCurrentIndex(1)
        row2.addWidget(self.combo_len)
        row2.addSpacing(10)
        row2.addWidget(QLabel("عدد اللقطات:"))
        self.spin_count = QSpinBox()
        self.spin_count.setRange(3, 5)
        self.spin_count.setValue(5)
        row2.addWidget(self.spin_count)
        row2.addSpacing(10)
        row2.addWidget(QLabel("طريقة العرض:"))
        self.combo_mode = QComboBox()
        self.combo_mode.addItem("الخلفية", "blur")
        self.combo_mode.addItem("الفيديو يملأ الشاشة", "crop")
        row2.addWidget(self.combo_mode)
        row2.addStretch(1)
        self.btn_analyze = make_button("دوّر على أحسن لقطات", primary=True)
        self.btn_analyze.clicked.connect(self.run_analyze)
        row2.addWidget(self.btn_analyze)
        l1.addLayout(row2)

        self.pbar = make_progress()
        self.pbar.setVisible(False)
        self.status = QLabel("")
        self.status.setObjectName("dim")
        self.status.setVisible(False)
        l1.addWidget(self.pbar)
        l1.addWidget(self.status)

        c2, l2 = card()
        l2.addWidget(card_title("٢. أحسن لقطات لقاها — اختار اللي يعجبك"))
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["اللقطة", "المدة", "التقييم"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setMinimumHeight(350)
        self.table.setIconSize(QSize(96, 54))
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.Fixed)
        hh.setSectionResizeMode(2, QHeaderView.Fixed)
        self.table.setColumnWidth(1, 90)
        self.table.setColumnWidth(2, 90)
        self.table.cellDoubleClicked.connect(lambda r, _c: self.preview_selected(r))
        l2.addWidget(self.table)

        row3 = QHBoxLayout()
        self.btn_preview = make_button("شوف اللقطة")
        self.btn_preview.clicked.connect(self.preview_selected)
        row3.addWidget(self.btn_preview)
        self.btn_cut = make_button("اعمل الشورتس من المختار", primary=True)
        self.btn_cut.clicked.connect(self.run_cut)
        self.btn_cut.setEnabled(False)
        self.lbl_out = QLabel("")
        self.lbl_out.setObjectName("dim")
        row3.addWidget(self.btn_cut)
        row3.addWidget(self.lbl_out, 1)
        l2.addLayout(row3)

        self.pbar2 = make_progress()
        self.pbar2.setVisible(False)
        self.status2 = QLabel("")
        self.status2.setObjectName("dim")
        self.status2.setVisible(False)
        l2.addWidget(self.pbar2)
        l2.addWidget(self.status2)
        self.btn_open_out = make_button("افتح مكان الشورتس")
        self.btn_open_out.clicked.connect(self._open_out)
        self.btn_open_out.setVisible(False)
        l2.addWidget(self.btn_open_out, 0, Qt.AlignLeft)

        lay.addWidget(c1)
        lay.addWidget(c2)
        lay.addStretch(1)
        outer.addWidget(scrollable(inner))

    def pick_video(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "اختار الفيديو", "", "فيديوهات (*.mp4 *.mov *.mkv *.avi *.webm *.m4v)"
        )
        if not path:
            return
        self._set_video(path)

    def _set_video(self, path: str):
        self.video_path = path
        info = config.probe(path)
        self.lbl_video.setText(os.path.basename(path))
        self.lbl_video.setToolTip(path)
        self.lbl_info.setText(_size_line(info))

    def run_analyze(self):
        if not self.video_path:
            return
        target = float(self.combo_len.currentData())
        count = self.spin_count.value()
        self.pbar.setVisible(True)
        self.status.setVisible(True)
        self.btn_analyze.setEnabled(False)

        def job(prog):
            return highlights.analyze(self.video_path, target=target, count=count, on_progress=prog)

        self._worker = Worker(job, self)
        self._worker.progress.connect(lambda p, m: (self.pbar.setValue(p), m and self.status.setText(m)))
        self._worker.done.connect(self._analyzed)
        self._worker.failed.connect(self._failed)
        self._worker.start()

    def _analyzed(self, cands):
        self.pbar.setVisible(False)
        self.status.setVisible(False)
        self.btn_analyze.setEnabled(True)
        self.cands = cands or []
        self.table.setRowCount(len(self.cands))
        for i, c in enumerate(self.cands):
            it = QTableWidgetItem(
                f"من {config.human_dur(c['start'])} لـ {config.human_dur(c['end'])}"
            )
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked)
            if c.get("thumb") and os.path.exists(c["thumb"]):
                it.setIcon(QIcon(QPixmap(c["thumb"])))
            self.table.setItem(i, 0, it)
            d = QTableWidgetItem(config.human_dur(c["end"] - c["start"]))
            d.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            d.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(i, 1, d)
            sc = QTableWidgetItem(f"{c.get('rank_score', c['score'] * 100):.0f}%")
            sc.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            sc.setTextAlignment(Qt.AlignCenter)
            sc.setToolTip(
                f"حركة {c.get('motion', 0):.2f} · صوت {c.get('energy', 0):.2f} · ثابت {c.get('static', 0) * 100:.0f}%"
            )
            self.table.setItem(i, 2, sc)
            self.table.setRowHeight(i, 60)
        self.btn_cut.setEnabled(bool(self.cands))
        self.lbl_out.setText(f"{len(self.cands)} لقطة — شيل علامة أي واحدة مش عايزها")

    def preview_selected(self, row=None):
        r = row
        if r is None:
            rows = {i.row() for i in self.table.selectedIndexes()}
            r = sorted(rows)[0] if rows else self.table.currentRow()
        if r is None or r < 0 or r >= len(self.cands):
            return
        p = self.cands[r].get("preview") or ""
        if p and os.path.exists(p):
            open_path(p)

    def _checked(self):
        out = []
        for r in range(self.table.rowCount()):
            it = self.table.item(r, 0)
            if it and it.checkState() == Qt.Checked and r < len(self.cands):
                out.append(self.cands[r])
        return out

    def run_cut(self):
        picked = self._checked()
        if not picked:
            return
        mode = self.combo_mode.currentData()
        s = config.load_settings()
        out_dir = s["output_dir"]
        os.makedirs(out_dir, exist_ok=True)
        base = os.path.splitext(os.path.basename(self.video_path))[0]
        self.outputs = []
        self.pbar2.setVisible(True)
        self.status2.setVisible(True)
        self.btn_cut.setEnabled(False)

        def job(prog):
            outs = []
            for i, c in enumerate(picked):
                name = f"{base}_short{i + 1}.mp4"
                path = os.path.join(out_dir, name)
                prog(int(100 * i / len(picked)), f"بيعمل اللقطة {i + 1} من {len(picked)}…")
                render.cut_clip(self.video_path, c["start"], c["end"], path, mode=mode)
                outs.append(path)
            return outs

        self._worker = Worker(job, self)
        self._worker.progress.connect(lambda p, m: (self.pbar2.setValue(p), m and self.status2.setText(m)))
        self._worker.done.connect(self._cut_done)
        self._worker.failed.connect(self._failed)
        self._worker.start()

    def _cut_done(self, outs):
        self.pbar2.setVisible(False)
        self.status2.setVisible(False)
        self.btn_cut.setEnabled(True)
        self.outputs = outs
        self.lbl_out.setText(f"خلصت {len(outs)} شورت")
        self.btn_open_out.setVisible(True)

    def _open_out(self):
        if self.outputs:
            open_folder(self.outputs[0])

    def _failed(self, msg):
        for bar, lbl in ((self.pbar, self.status), (self.pbar2, self.status2)):
            bar.setVisible(False)
            lbl.setVisible(False)
        self.btn_analyze.setEnabled(True)
        self.btn_cut.setEnabled(True)
        QMessageBox.warning(self, "حصلت مشكلة", msg)


# ------------------------------------------------------------------ الإعدادات
class SettingsPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self._worker = None
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(22, 18, 22, 22)
        lay.setSpacing(14)
        lay.addWidget(page_header("الإعدادات", "مكان ملف تفريغ الكلام، ومكان الشورتس اللي بتطلع، وتجربة الصوت."))

        c1, l1 = card()
        l1.addWidget(card_title("ملف تفريغ الكلام"))
        row = QHBoxLayout()
        self.lbl_dir = QLabel("")
        self.lbl_dir.setObjectName("muted")
        self.lbl_dir.setWordWrap(True)
        b = make_button("غيّر الفولدر")
        b.clicked.connect(self.change_dir)
        row.addWidget(self.lbl_dir, 1)
        row.addWidget(b)
        l1.addLayout(row)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("الملف:"))
        self.combo_model = QComboBox()
        for key, info in asr.MODELS.items():
            self.combo_model.addItem(info["label"], key)
        self.combo_model.currentIndexChanged.connect(self._save_model_key)
        row2.addWidget(self.combo_model)
        self.pill = QLabel("")
        self.pill.setObjectName("pillwarn")
        row2.addWidget(self.pill)
        self.btn_dl = make_button("نزّل ملف تفريغ الكلام")
        self.btn_dl.clicked.connect(self.download)
        row2.addWidget(self.btn_dl)
        self.btn_del = make_button("امسح الملف")
        self.btn_del.clicked.connect(self.delete_model)
        row2.addWidget(self.btn_del)
        row2.addStretch(1)
        l1.addLayout(row2)
        hint = QLabel(
            "سماع الفيديو وكتابة الكلام بيشتغل على جهازك من غير نت. التنزيل مرة واحدة بس."
        )
        hint.setObjectName("dim")
        hint.setWordWrap(True)
        l1.addWidget(hint)
        self.pbar = make_progress()
        self.pbar.setVisible(False)
        l1.addWidget(self.pbar)

        c2, l2 = card()
        l2.addWidget(card_title("مكان الشورتس اللي بتعملها"))
        row3 = QHBoxLayout()
        self.lbl_out = QLabel("")
        self.lbl_out.setObjectName("muted")
        self.lbl_out.setWordWrap(True)
        b2 = make_button("غيّر الفولدر")
        b2.clicked.connect(self.change_out)
        row3.addWidget(self.lbl_out, 1)
        row3.addWidget(b2)
        l2.addLayout(row3)

        c3, l3 = card()
        l3.addWidget(card_title("جرّب الصوت"))
        row4 = QHBoxLayout()
        self.edit_test = QLineEdit("أهلاً بيك في نبض شورتس، جرّب الصوت هنا.")
        self.combo_voice = QComboBox()
        for key, (_v, label) in tts.VOICES.items():
            self.combo_voice.addItem(label, key)
        b3 = make_button("اسمع الصوت")
        b3.clicked.connect(self.test_voice)
        row4.addWidget(self.edit_test, 1)
        row4.addWidget(self.combo_voice)
        row4.addWidget(b3)
        l3.addLayout(row4)
        self.lbl_voice = QLabel("الصوت محتاج إنترنت.")
        self.lbl_voice.setObjectName("dim")
        l3.addWidget(self.lbl_voice)

        c4, l4 = card()
        l4.addWidget(card_title("عن البرنامج"))
        self.lbl_about = QLabel("")
        self.lbl_about.setObjectName("dim")
        self.lbl_about.setWordWrap(True)
        l4.addWidget(self.lbl_about)

        lay.addWidget(c1)
        lay.addWidget(c2)
        lay.addWidget(c3)
        lay.addWidget(c4)
        lay.addStretch(1)
        outer.addWidget(scrollable(inner))

    def refresh(self):
        s = config.load_settings()
        self.lbl_dir.setText(s["model_dir"])
        self.lbl_out.setText(s["output_dir"])
        idx = self.combo_model.findData(s.get("model_key", "egyptian"))
        self.combo_model.setCurrentIndex(idx if idx >= 0 else 0)
        ok = asr.ready(s["model_dir"], s["model_key"])
        self.pill.setText("جاهز" if ok else "مش موجود")
        self.pill.setObjectName("pillok" if ok else "pillwarn")
        self.pill.style().unpolish(self.pill)
        self.pill.style().polish(self.pill)
        self.btn_dl.setVisible(not ok)
        self.btn_del.setVisible(ok)
        self.lbl_about.setText(
            f"{config.APP_NAME} {config.APP_VERSION} — بيعمل شورتس عمودية جاهزة من فيديو عندك أو من كلام بتكتبه.\n"
            "الصوت بيحتاج إنترنت. باقي الشغل بيتم على جهازك."
        )

    def _save_model_key(self):
        s = config.load_settings()
        s["model_key"] = self.combo_model.currentData()
        config.save_settings(s)
        self.refresh()
        self.win.caption_page.refresh_model_state()

    def change_dir(self):
        s = config.load_settings()
        d = QFileDialog.getExistingDirectory(self, "اختار فولدر ملف تفريغ الكلام", s["model_dir"])
        if d:
            s["model_dir"] = d
            config.save_settings(s)
            self.refresh()
            self.win.caption_page.refresh_model_state()

    def change_out(self):
        s = config.load_settings()
        d = QFileDialog.getExistingDirectory(self, "اختار فولدر الفيديوهات", s["output_dir"])
        if d:
            s["output_dir"] = d
            config.save_settings(s)
            self.refresh()

    def download(self):
        s = config.load_settings()
        key = self.combo_model.currentData()
        self.pbar.setVisible(True)
        self.btn_dl.setEnabled(False)

        def job(prog):
            asr.ensure_all(s["model_dir"], key, on_progress=prog)
            return True

        self._worker = Worker(job, self)
        self._worker.progress.connect(lambda p, m: self.pbar.setValue(p))
        self._worker.done.connect(self._dl_done)
        self._worker.failed.connect(self._dl_failed)
        self._worker.start()

    def _dl_done(self, _):
        self.pbar.setVisible(False)
        self.btn_dl.setEnabled(True)
        self.refresh()
        self.win.caption_page.refresh_model_state()

    def _dl_failed(self, msg):
        self.pbar.setVisible(False)
        self.btn_dl.setEnabled(True)
        QMessageBox.warning(self, "حصلت مشكلة", msg)

    def delete_model(self):
        s = config.load_settings()
        key = self.combo_model.currentData()
        path = asr.model_path(s["model_dir"], key)
        try:
            if os.path.exists(path):
                os.remove(path)
        except OSError as exc:
            QMessageBox.warning(self, "مش قادر", str(exc))
        self.refresh()
        self.win.caption_page.refresh_model_state()

    def test_voice(self):
        text = self.edit_test.text().strip()
        if not text:
            return
        voice = self.combo_voice.currentData()
        self.lbl_voice.setText("بيجهّز…")
        out = os.path.join(tempfile.gettempdir(), "nabd_voice_test.mp3")

        def job(prog):
            tts.synth_lines([text], voice, 0, tempfile.gettempdir(), None)
            src = os.path.join(tempfile.gettempdir(), "line000.mp3")
            if os.path.exists(src):
                os.replace(src, out)
            return out

        self._worker = Worker(job, self)
        self._worker.done.connect(self._voice_done)
        self._worker.failed.connect(lambda m: self.lbl_voice.setText(m))
        self._worker.start()

    def _voice_done(self, path):
        self.lbl_voice.setText("جاهز — بيتشغّل دلوقتي.")
        open_path(path)



# ------------------------------------------------------------------ مكتبتي
class LibraryPage(QWidget):
    """كل فيديو اتضاف بيتحفظ هنا بتفريغه، وكل شورت اتعمل بيتسجل."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self._rows = []
        self._outs = []
        self._last_row = None
        self._last_out = None
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(22, 18, 22, 22)
        lay.setSpacing(14)
        lay.addWidget(page_header("مكتبتي", "كل فيديو ضفته محفوظ هنا مع الكلام اللي اتكتب منه — وكل شورت عملته تلاقيه من غير ما تدوّر في الفولدرات."))

        c1, l1 = card()
        top = QHBoxLayout()
        top.addWidget(card_title("فيديوهاتي"))
        top.addStretch(1)
        self.lbl_count = QLabel("")
        self.lbl_count.setObjectName("dim")
        top.addWidget(self.lbl_count)
        l1.addLayout(top)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["الاسم", "الحالة", "المدة", "الكلام اللي اتكتب"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setMinimumHeight(220)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for i, w in ((1, 150), (2, 90), (3, 110)):
            hh.setSectionResizeMode(i, QHeaderView.Fixed)
            self.table.setColumnWidth(i, w)
        self.table.cellDoubleClicked.connect(lambda r, _c: self.open_selected(r))
        self.table.cellClicked.connect(lambda r, _c: setattr(self, "_last_row", r))
        l1.addWidget(self.table)

        row = QHBoxLayout()
        b_open = make_button("افتح الفيديو", primary=True)
        b_open.clicked.connect(self.open_selected)
        b_del = make_button("امسح من المكتبة")
        b_del.clicked.connect(self.delete_selected)
        b_dir = make_button("افتح مكان الملف")
        b_dir.clicked.connect(self.open_folder_selected)
        row.addWidget(b_open)
        row.addWidget(b_del)
        row.addWidget(b_dir)
        row.addStretch(1)
        l1.addLayout(row)
        hint = QLabel("المسح من المكتبة بيشيل الفيديو من القايمة بس — الملف نفسه على الجهاز مش بيتمسح.")
        hint.setObjectName("dim")
        hint.setWordWrap(True)
        l1.addWidget(hint)

        c2, l2 = card()
        l2.addWidget(card_title("الشورتس اللي عملتها"))
        self.out_table = QTableWidget(0, 3)
        self.out_table.setHorizontalHeaderLabels(["الاسم", "النوع", "التاريخ"])
        self.out_table.verticalHeader().setVisible(False)
        self.out_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.out_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.out_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.out_table.setMinimumHeight(170)
        oh = self.out_table.horizontalHeader()
        oh.setSectionResizeMode(0, QHeaderView.Stretch)
        oh.setSectionResizeMode(1, QHeaderView.Fixed)
        oh.setSectionResizeMode(2, QHeaderView.Fixed)
        self.out_table.setColumnWidth(1, 130)
        self.out_table.setColumnWidth(2, 150)
        self.out_table.cellDoubleClicked.connect(lambda r, _c: self.play_output(r))
        self.out_table.cellClicked.connect(lambda r, _c: setattr(self, "_last_out", r))
        l2.addWidget(self.out_table)

        row2 = QHBoxLayout()
        b_play = make_button("شغّل الشورت", primary=True)
        b_play.clicked.connect(self.play_output)
        b_ofolder = make_button("افتح مكان الملف")
        b_ofolder.clicked.connect(self.output_folder)
        b_odel = make_button("امسح من القائمة")
        b_odel.clicked.connect(self.delete_output)
        row2.addWidget(b_play)
        row2.addWidget(b_ofolder)
        row2.addWidget(b_odel)
        row2.addStretch(1)
        l2.addLayout(row2)

        lay.addWidget(c1)
        lay.addWidget(c2)
        lay.addStretch(1)
        outer.addWidget(scrollable(inner))

    # ------------------------------------------------------------ عرض
    def refresh(self):
        import datetime

        lib = self.win.library
        projects = lib.projects()
        self._rows = projects
        self.table.setRowCount(len(projects))
        for i, p in enumerate(projects):
            path = p.get("path", "")
            exists = lib.exists(path)
            segs = p.get("segments") or []
            name = QTableWidgetItem(p.get("name") or os.path.basename(path) or "فيديو")
            name.setToolTip(path)
            self.table.setItem(i, 0, name)

            if not exists:
                status = QTableWidgetItem("الملف مش موجود")
                status.setForeground(QColor(config.C_ACCENT_2))
            elif segs:
                status = QTableWidgetItem("جاهز")
                status.setForeground(QColor(config.C_OK))
            else:
                status = QTableWidgetItem("مستني الكلام")
                status.setForeground(QColor(config.C_MUTED))
            status.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(i, 1, status)

            dur = QTableWidgetItem(config.human_dur(p.get("duration") or 0))
            dur.setTextAlignment(Qt.AlignCenter)
            dur.setForeground(QColor(config.C_MUTED))
            self.table.setItem(i, 2, dur)

            seg_item = QTableWidgetItem(f"{len(segs)} لقطة" if segs else "—")
            seg_item.setTextAlignment(Qt.AlignCenter)
            seg_item.setForeground(QColor(config.C_MUTED))
            self.table.setItem(i, 3, seg_item)
            self.table.setRowHeight(i, 38)

        missing = sum(1 for p in projects if not lib.exists(p.get("path", "")))
        txt = f"{len(projects)} فيديو" if projects else "لسه مفيش فيديوهات — ضيف واحد من «اكتب الكلام اللي في الفيديو»"
        if missing:
            txt += f" • {missing} ملف مش موجود"
        self.lbl_count.setText(txt)

        outs = lib.outputs()
        self._outs = outs
        self.out_table.setRowCount(len(outs))
        kinds = {"caption": "كلام من فيديو", "script": "فيديو من كلام", "clip": "لقطة من فيديو"}
        for i, o in enumerate(outs):
            n = QTableWidgetItem(o.get("name") or os.path.basename(o.get("path", "")))
            n.setToolTip(o.get("path", ""))
            if not lib.exists(o.get("path", "")):
                n.setForeground(QColor(config.C_ACCENT_2))
                n.setToolTip(o.get("path", "") + " — الملف مش موجود")
            self.out_table.setItem(i, 0, n)
            k = QTableWidgetItem(kinds.get(o.get("kind", ""), "شورت"))
            k.setTextAlignment(Qt.AlignCenter)
            k.setForeground(QColor(config.C_MUTED))
            self.out_table.setItem(i, 1, k)
            when = datetime.datetime.fromtimestamp(o.get("at", 0)).strftime("%Y-%m-%d %H:%M")
            d = QTableWidgetItem(when)
            d.setTextAlignment(Qt.AlignCenter)
            d.setForeground(QColor(config.C_MUTED))
            self.out_table.setItem(i, 2, d)
            self.out_table.setRowHeight(i, 34)

    # ------------------------------------------------------------ أفعال
    def _selected_project(self, row=None):
        r = row
        if r is None:
            rows = {i.row() for i in self.table.selectedIndexes()}
            if rows:
                r = sorted(rows)[0]
        if r is None:
            r = getattr(self, "_last_row", None)
        if r is None and self.table.currentRow() >= 0:
            r = self.table.currentRow()
        if r is not None and 0 <= r < len(self._rows):
            return self._rows[r]
        return None

    def open_selected(self, row=None):
        p = self._selected_project(row)
        if not p:
            QMessageBox.information(self, "اختار فيديو", "اختار فيديو من القايمة الأول.")
            return
        lib = self.win.library
        path = p.get("path", "")
        if not lib.exists(path):
            ans = QMessageBox.question(
                self,
                "الملف مش موجود",
                "الملف مش في مكانه:\n" + path + "\n\nتحب تحدده من مكانه الجديد؟ (الكلام اللي اتكتب هيفضل زي ما هو)",
                QMessageBox.Yes | QMessageBox.No,
            )
            if ans != QMessageBox.Yes:
                return
            new_path, _ = QFileDialog.getOpenFileName(
                self, "اختار نفس الفيديو", "", "فيديوهات (*.mp4 *.mov *.mkv *.avi *.webm *.m4v)"
            )
            if not new_path:
                return
            p = lib.relink(p["id"], new_path, config.probe(new_path)) or p
        self.win.caption_page.load_project(p)
        self.win.go(1)

    def delete_selected(self):
        p = self._selected_project()
        if not p:
            return
        ans = QMessageBox.question(
            self,
            "امسح من المكتبة",
            "تشيل «" + str(p.get("name", "")) + "» من المكتبة؟\nالملف نفسه مش هيتمسح من الجهاز، والكلام اللي اتكتب هيتشال من القايمة.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if ans == QMessageBox.Yes:
            self.win.library.remove_project(p["id"])
            self.refresh()

    def open_folder_selected(self):
        p = self._selected_project()
        if p:
            open_folder(p.get("path", ""))

    def _selected_output(self, row=None):
        r = row
        if r is None:
            rows = {i.row() for i in self.out_table.selectedIndexes()}
            if rows:
                r = sorted(rows)[0]
        if r is None:
            r = getattr(self, "_last_out", None)
        if r is None and self.out_table.currentRow() >= 0:
            r = self.out_table.currentRow()
        if r is not None and 0 <= r < len(self._outs):
            return self._outs[r]
        return None

    def play_output(self, row=None):
        o = self._selected_output(row)
        if not o:
            return
        if not self.win.library.exists(o.get("path", "")):
            QMessageBox.information(self, "الملف مش موجود", "الملف ده اتمسح أو اتنقل من مكانه.")
            return
        open_path(o["path"])

    def output_folder(self):
        o = self._selected_output()
        if o:
            open_folder(o.get("path", ""))

    def delete_output(self):
        o = self._selected_output()
        if not o:
            return
        self.win.library.remove_output(o["id"])
        self.refresh()


# ------------------------------------------------------------------ النافذة
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{config.APP_NAME} {config.APP_VERSION}")
        self.setMinimumSize(1080, 700)
        self.resize(1280, 830)
        self.setStyleSheet(QSS)

        root = QWidget()
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        # السايدبار (يمين في RTL)
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(228)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 18, 14, 16)
        sl.setSpacing(8)

        brand = QHBoxLayout()
        logo = QLabel("ن")
        logo.setFixedSize(38, 38)
        logo.setAlignment(Qt.AlignCenter)
        logo.setStyleSheet(
            f"background: {config.C_ACCENT}; color: #05231F; border-radius: 12px;"
            "font-size: 20px; font-weight: 800;"
        )
        bl = QVBoxLayout()
        bl.setSpacing(0)
        t = QLabel(config.APP_NAME)
        t.setObjectName("brand")
        v = QLabel(f"الإصدار {config.APP_VERSION}")
        v.setObjectName("dim")
        bl.addWidget(t)
        bl.addWidget(v)
        brand.addWidget(logo)
        brand.addLayout(bl)
        brand.addStretch(1)
        sl.addLayout(brand)
        sl.addSpacing(14)

        self.nav_buttons = []
        self.library = Library()
        self.stack = QStackedWidget()
        self.library_page = LibraryPage(self)
        self.caption_page = CaptionPage(self)
        self.script_page = ScriptPage(self)
        self.highlights_page = HighlightsPage(self)
        self.settings_page = SettingsPage(self)
        for page in (self.library_page, self.caption_page, self.script_page, self.highlights_page, self.settings_page):
            self.stack.addWidget(page)

        for i, (text, kind) in enumerate(
            [("مكتبتي", "library"), ("اكتب كلام الفيديو", "caption"), ("فيديو من كلامك", "script"), ("شورتس من فيديو طويل", "clips"), ("الإعدادات", "gear")]
        ):
            b = NavButton(text, kind)
            b.clicked.connect(lambda _=False, idx=i: self.go(idx))
            sl.addWidget(b)
            self.nav_buttons.append(b)

        sl.addStretch(1)
        note = QLabel("الصوت محتاج نت.\nالباقي كله بيتم على جهازك.")
        note.setObjectName("dim")
        note.setWordWrap(True)
        sl.addWidget(note)

        h.addWidget(side)
        h.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.go(0)
        self.caption_page.refresh_model_state()
        self.settings_page.refresh()

    def go(self, index: int):
        self.stack.setCurrentIndex(index)
        for i, b in enumerate(self.nav_buttons):
            b.setChecked(i == index)
        if index == 0:
            self.library_page.refresh()
        if index == 1:
            self.caption_page.refresh_model_state()
        if index == 4:
            self.settings_page.refresh()
