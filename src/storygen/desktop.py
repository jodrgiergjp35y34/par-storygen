"""Native desktop shell for par-storygen.

The desktop UI is intentionally a separate presentation layer. It does not
replace or import the Textual application, and it leaves the existing story
engine, providers, and save format untouched.
"""

from __future__ import annotations

import sys
from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from storygen.desktop_wizard import DesktopWizardPage
from storygen.desktop_audio import UiSounds

from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


STYLE = """
QMainWindow, QWidget#root { background: #17142b; color: #fff4d6; }
QWidget { color: #fff4d6; font-family: 'Yu Gothic UI', 'Meiryo', sans-serif; font-size: 13px; }
QFrame#sidebar { background: #211b3d; border-right: 3px solid #51427b; }
QLabel#brand { color: #ffe27a; font-size: 21px; font-weight: 900; letter-spacing: 2px; }
QLabel#eyebrow { color: #7ce7dc; font-size: 10px; font-weight: 900; letter-spacing: 2px; }
QLabel#heading { color: #fff0a8; font-size: 30px; font-weight: 900; }
QLabel#subheading { color: #c5bce8; font-size: 13px; }
QLabel#muted { color: #b7add6; font-size: 12px; }
QLabel#panelTitle { font-size: 16px; font-weight: 900; color: #fff0a8; }
QPushButton#nav { text-align: left; padding: 12px 13px; border: 2px solid transparent; border-radius: 5px; color: #d5c9f2; background: transparent; font-weight: 700; }
QPushButton#nav:hover { background: #39305e; color: #fff; border-color: #7563b0; }
QPushButton#nav:checked { background: #51427b; color: #ffe27a; border: 2px solid #ffe27a; }
QFrame#panel { background: #292347; border: 3px solid #66558f; border-radius: 8px; }
QPushButton#primary { background: #ffca5c; color: #38234e; border: 0; border-bottom: 4px solid #c77a45; border-radius: 6px; padding: 12px 18px; font-weight: 900; }
QPushButton#primary:hover { background: #ffe18b; }
QPushButton#primary:pressed { background: #e99d49; border-bottom-width: 1px; padding-top: 15px; }
QPushButton#secondary { background: #36bfb5; color: #152e48; border: 0; border-bottom: 4px solid #197f88; border-radius: 6px; padding: 11px 16px; font-weight: 900; }
QPushButton#secondary:hover { background: #72e5d5; }
QPushButton#secondary:pressed { background: #269d9b; border-bottom-width: 1px; padding-top: 14px; }
QLineEdit, QTextEdit, QComboBox, QSpinBox { background: #282442; color: #fff4d6; border: 2px solid #62558b; border-radius: 5px; padding: 7px; selection-background-color: #e78bba; }
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus { border-color: #7ce7dc; }
QComboBox QAbstractItemView { background: #292347; color: #fff4d6; selection-background-color: #66558f; }
QScrollBar:vertical { background: #211b3d; width: 12px; }
QScrollBar::handle:vertical { background: #7563b0; min-height: 24px; border-radius: 4px; }
QLabel#status { color: #9cf0a8; font-size: 11px; }
"""


class DesktopWindow(QMainWindow):
    """Main window and navigation shell for the native desktop experience."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("par-storygen")
        self.resize(1280, 800)
        self.setMinimumSize(960, 640)
        self.setStyleSheet(STYLE)
        self.sounds = UiSounds()

        root = QWidget()
        root.setObjectName("root")
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(root)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(224)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 28, 18, 20)
        side.setSpacing(8)

        brand = QLabel("PAR STORYGEN")
        brand.setObjectName("brand")
        side.addWidget(brand)
        tagline = QLabel("物語を、遊ぼう。")
        tagline.setObjectName("muted")
        side.addWidget(tagline)
        side.addSpacing(34)

        self.pages = QStackedWidget()
        self.nav_buttons: list[QPushButton] = []
        self.add_nav(side, "⌂　ホーム", 0)
        self.add_nav(side, "✧　新しい物語", 1)
        self.add_nav(side, "▤　物語ライブラリ", 2)
        self.add_nav(side, "⚙　設定", 3)
        side.addStretch(1)

        version = QLabel("DESKTOP PREVIEW  ·  0.1")
        version.setObjectName("muted")
        side.addWidget(version)

        layout.addWidget(sidebar)
        layout.addWidget(self.pages, 1)

        self.pages.addWidget(self.home_page())
        self.pages.addWidget(DesktopWizardPage())
        self.pages.addWidget(self.info_page(
            "物語ライブラリ", "これまでの冒険を、ここから再開できます。",
            "既存のセーブデータを読み込む画面は、次の統合作業で接続します。セーブデータは変更しません。",
        ))
        self.pages.addWidget(self.info_page(
            "設定", "アプリの表示やサウンド、AI接続を管理します。",
            "この画面は現在デザイン基盤です。音量調整・Ollama・ComfyUIの設定は順次接続します。",
        ))
        self.select_page(0)
        # One shared sound layer covers navigation, wizard actions and cards.
        for control in self.findChildren(QPushButton):
            sound = "navigate" if control.objectName() == "nav" else (
                "confirm" if control.objectName() == "primary" else "click"
            )
            control.clicked.connect(
                lambda _checked=False, effect=sound: self.sounds.play(effect)
            )

    def add_nav(self, layout: QVBoxLayout, label: str, index: int) -> None:
        button = QPushButton(label)
        button.setObjectName("nav")
        button.setCheckable(True)
        button.clicked.connect(lambda _checked=False, i=index: self.select_page(i))
        layout.addWidget(button)
        self.nav_buttons.append(button)

    def select_page(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for i, button in enumerate(self.nav_buttons):
            button.setChecked(i == index)

    @staticmethod
    def eyebrow(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("eyebrow")
        return label

    @staticmethod
    def heading(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("heading")
        return label

    def home_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(48, 42, 48, 42)
        layout.setSpacing(18)

        layout.addWidget(self.eyebrow("YOUR STORIES BEGIN HERE"))
        layout.addWidget(self.heading("まだ見ぬ物語へ。"))
        intro = QLabel("世界を選び、人物と出会い、あなた自身の選択で物語を紡ぐ。")
        intro.setObjectName("subheading")
        layout.addWidget(intro)
        layout.addSpacing(16)

        hero = QFrame()
        hero.setObjectName("panel")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(30, 28, 30, 28)
        hero_layout.setSpacing(14)
        hero_layout.addWidget(self.pixel_banner())
        hero_layout.addWidget(self.eyebrow("A NEW ADVENTURE AWAITS"))
        hero_title = QLabel("物語を始めよう")
        hero_title.setObjectName("heading")
        hero_title.setStyleSheet("font-size: 25px;")
        hero_layout.addWidget(hero_title)
        description = QLabel(
            "舞台も、出会う人々も、物語の長さも自由に。\n"
            "AIが世界を描き、あなたの選択がその先を決めます。"
        )
        description.setObjectName("subheading")
        description.setWordWrap(True)
        hero_layout.addWidget(description)
        start = QPushButton("新しい物語を準備する　›")
        start.setObjectName("primary")
        start.setFixedWidth(230)
        start.clicked.connect(lambda: self.select_page(1))
        hero_layout.addWidget(start, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(hero)

        section = QLabel("クイックアクセス")
        section.setObjectName("panelTitle")
        layout.addWidget(section)
        row = QHBoxLayout()
        row.setSpacing(14)
        row.addWidget(self.quick_card("物語ライブラリ", "保存した物語と冒険の記録", lambda: self.select_page(2)))
        row.addWidget(self.quick_card("環境設定", "AI接続・表示・サウンド", lambda: self.select_page(3)))
        layout.addLayout(row)
        layout.addStretch(1)

        footer = QLabel("デスクトップ版の基盤を構築中です。既存の物語データはそのまま保持されます。")
        footer.setObjectName("muted")
        layout.addWidget(footer)
        return page

    def pixel_banner(self) -> QWidget:
        """A small hand-authored pixel motif used as a game-like header accent."""
        pattern = [
            "....XX......",
            "...XXXX.....",
            "..XXXXXX....",
            ".XXXXXXXX...",
            "XXXXXXXXXX..",
            "..XX..XX....",
        ]
        palette = {"X": "#ffca5c", ".": "transparent"}
        widget = QWidget()
        grid = QGridLayout(widget)
        grid.setContentsMargins(0, 4, 0, 4)
        grid.setSpacing(2)
        for row, line in enumerate(pattern):
            for column, cell in enumerate(line):
                if cell == ".":
                    continue
                pixel = QFrame()
                pixel.setFixedSize(7, 7)
                pixel.setStyleSheet(
                    f"background: {palette[cell]}; border: 1px solid #ffe18b;"
                )
                grid.addWidget(pixel, row, column)
        widget.setFixedHeight(54)
        return widget

    def quick_card(self, title: str, detail: str, action: Callable[[], None]) -> QFrame:
        card = QFrame()
        card.setObjectName("panel")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        box = QVBoxLayout(card)
        box.setContentsMargins(20, 18, 20, 18)
        title_label = QLabel(title)
        title_label.setObjectName("panelTitle")
        detail_label = QLabel(detail)
        detail_label.setObjectName("muted")
        button = QPushButton("開く　›")
        button.setObjectName("secondary")
        button.clicked.connect(action)
        box.addWidget(title_label)
        box.addWidget(detail_label)
        box.addSpacing(6)
        box.addWidget(button, alignment=Qt.AlignmentFlag.AlignLeft)
        return card

    def info_page(self, title: str, subtitle: str, detail: str) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(48, 42, 48, 42)
        layout.setSpacing(16)
        layout.addWidget(self.eyebrow("PAR STORYGEN  /  DESKTOP"))
        layout.addWidget(self.heading(title))
        sub = QLabel(subtitle)
        sub.setObjectName("subheading")
        layout.addWidget(sub)
        panel = QFrame()
        panel.setObjectName("panel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(24, 24, 24, 24)
        message = QLabel(detail)
        message.setObjectName("muted")
        message.setWordWrap(True)
        panel_layout.addWidget(message)
        layout.addWidget(panel)
        layout.addStretch(1)
        return page


def main() -> int:
    """Launch the native desktop shell."""
    app = QApplication(sys.argv)
    app.setApplicationName("par-storygen")
    app.setOrganizationName("par-storygen")
    app.setFont(QFont("Yu Gothic UI", 10))
    window = DesktopWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
