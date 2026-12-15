import os

from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFileDialog, QFrame,
)

from utils import load_cover, std_icon
from PySide6.QtWidgets import QStyle


class CoverButton(QPushButton):
    """Кликабельная область обложки (открывает выбор файла)."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(120, 120)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName("TonalButton")
        self.setAccessibleName("Обложка трека — выбрать изображение")
        self.setToolTip("Выбрать изображение обложки")

    def set_cover(self, path):
        if path and os.path.exists(path):
            pm = load_cover(path, 120, 16)
        else:
            pm = load_cover(None, 120, 16)
        self.setIconSize(QSize(120, 120))
        self.setIcon(std_icon_from_pixmap(pm))


def std_icon_from_pixmap(pm):
    from PySide6.QtGui import QIcon
    return QIcon(pm)


class TrackDialog(QDialog):
    def __init__(self, parent=None, title="", artist="", cover_path=None, mode="add"):
        super().__init__(parent)
        self.setWindowTitle("Добавить трек" if mode == "add" else "Изменить трек")
        self.setMinimumWidth(420)
        self._cover_path = cover_path
        self._remove_cover = False

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        # Обложка (клик — выбрать файл)
        cover_row = QHBoxLayout()
        cover_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_btn = CoverButton()
        self.cover_btn.set_cover(cover_path)
        self.cover_btn.clicked.connect(self.pick_cover)
        cover_row.addWidget(self.cover_btn)
        root.addLayout(cover_row)

        hint = QLabel("Нажмите на обложку, чтобы выбрать изображение")
        hint.setObjectName("SecondaryLabel")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(hint)

        # Поля
        root.addWidget(self._field_label("Название"))
        self.title_edit = QLineEdit(title)
        self.title_edit.setPlaceholderText("Название трека")
        self.title_edit.setAccessibleName("Название трека")
        root.addWidget(self.title_edit)

        root.addWidget(self._field_label("Автор (необязательно)"))
        self.artist_edit = QLineEdit(artist)
        self.artist_edit.setPlaceholderText("Исполнитель")
        self.artist_edit.setAccessibleName("Автор (необязательно)")
        root.addWidget(self.artist_edit)

        # Кнопки
        btns = QHBoxLayout()
        btns.setSpacing(12)
        cancel = QPushButton("Отмена")
        cancel.setObjectName("TonalButton")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("Сохранить")
        ok.setObjectName("PrimaryButton")
        ok.clicked.connect(self._try_accept)
        btns.addWidget(cancel, 1)
        btns.addWidget(ok, 1)
        root.addLayout(btns)

        self._ok_btn = ok
        self.title_edit.returnPressed.connect(self._try_accept)
        self.artist_edit.returnPressed.connect(self._try_accept)
        self._validate()

    def _field_label(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("SecondaryLabel")
        return lbl

    def pick_cover(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выбрать обложку", "",
            "Изображения (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if path:
            self._cover_path = path
            self._remove_cover = False
            self.cover_btn.set_cover(path)

    def _validate(self):
        self._ok_btn.setEnabled(bool(self.title_edit.text().strip()))

    def _try_accept(self):
        if not self.title_edit.text().strip():
            self.title_edit.setFocus()
            return
        self.accept()

    def values(self):
        return {
            "title": self.title_edit.text().strip(),
            "artist": self.artist_edit.text().strip(),
            "cover": self._cover_path,
            "remove_cover": self._remove_cover,
        }
