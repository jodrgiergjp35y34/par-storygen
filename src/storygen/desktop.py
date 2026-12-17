"""Native desktop shell for par-storygen.

The desktop UI is intentionally a separate presentation layer. It does not
replace or import the Textual application, and it leaves the existing story
engine, providers, and save format untouched.
"""

from __future__ import annotations

import sys
from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor, QPainter
from storygen.desktop_wizard import DesktopWizardPage
from storygen.desktop_audio import UiSounds

from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QMainWindow,
    QFrame,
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


class PixelWorldBanner(QWidget):
    """A hand-drawn pixel-art landscape, rendered natively at runtime."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(245)
        self.setMaximumHeight(310)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        w, h = self.width(), self.height()

        def rect(x: float, y: float, rw: float, rh: float, color: str) -> None:
            painter.fillRect(int(x), int(y), int(rw), int(rh), QColor(color))

        painter.fillRect(self.rect(), QColor("#25204a"))
        # Twilight sky and blocky stars.
        rect(0, 0, w, h * .68, "#30285d")
        for x, y, size in [(0.08,.18,4),(.18,.34,3),(.31,.13,4),(.47,.27,3),
                           (.62,.12,4),(.78,.3,3),(.9,.16,4),(.7,.48,3)]:
            rect(w*x, h*y, size, size, "#ffe58a")
        # Pixel clouds.
        for x, y in [(0.13,.28),(.72,.22)]:
            rect(w*x, h*y, 48, 10, "#7771a9")
            rect(w*x+12, h*y-8, 28, 10, "#7771a9")
            rect(w*x+7, h*y+10, 40, 5, "#7771a9")
        # Distant mountains.
        for x, y, width in [(0.02,.5,.26),(.27,.43,.3),(.57,.5,.25),(.8,.45,.24)]:
            rect(w*x, h*y, w*width, h*.32, "#4b568c")
            rect(w*(x+.05), h*(y-.08), w*(width-.1), h*.1, "#4b568c")
            rect(w*(x+.1), h*(y-.15), w*(width-.2), h*.08, "#4b568c")
        # Castle silhouette on the ridge.
        cx, cy = w*.68, h*.37
        rect(cx, cy+25, 112, 82, "#292447")
        rect(cx+15, cy+7, 25, 100, "#292447")
        rect(cx+72, cy+1, 25, 106, "#292447")
        rect(cx+21, cy, 13, 10, "#ffca5c")
        rect(cx+78, cy-6, 13, 10, "#ffca5c")
        rect(cx+48, cy+48, 18, 59, "#e78bba")
        rect(cx+53, cy+57, 8, 13, "#ffe58a")
        # Foreground hills and path.
        rect(0, h*.72, w, h*.28, "#286c69")
        rect(0, h*.79, w*.38, h*.21, "#32877a")
        rect(w*.56, h*.77, w*.44, h*.23, "#235c62")
        rect(w*.38, h*.84, w*.22, h*.16, "#d39a58")
        rect(w*.44, h*.8, w*.13, h*.08, "#d39a58")
        # Tiny trees.
        for x, y in [(0.08,.68),(.23,.72),(.87,.69),(.94,.76)]:
            rect(w*x+5, h*y+15, 6, 20, "#513d50")
            rect(w*x, h*y+7, 16, 16, "#173f52")
            rect(w*x+3, h*y, 10, 13, "#1e665d")
        painter.end()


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
        layout.setContentsMargins(34, 28, 34, 28)
        layout.setSpacing(18)

        top = QHBoxLayout()
        top.addWidget(self.eyebrow("PAR STORYGEN  /  YOUR NEXT ADVENTURE"))
        top.addStretch(1)
        status = QLabel("●  オフラインでも物語を準備")
        status.setObjectName("status")
        top.addWidget(status)
        layout.addLayout(top)

        title = self.heading("物語の世界へ、出発。")
        layout.addWidget(title)
        subtitle = QLabel("世界をつくり、仲間と出会い、選択で運命を変えていこう。")
        subtitle.setObjectName("subheading")
        layout.addWidget(subtitle)

        hero = QFrame()
        hero.setObjectName("panel")
        hero_box = QHBoxLayout(hero)
        hero_box.setContentsMargins(12, 12, 12, 12)
        hero_box.setSpacing(18)
        scene = PixelWorldBanner()
        hero_box.addWidget(scene, 3)
        info = QVBoxLayout()
        info.setContentsMargins(8, 12, 12, 12)
        info.addWidget(self.eyebrow("NEW GAME"))
        hero_title = QLabel("次の冒険を
はじめよう")
        hero_title.setObjectName("heading")
        hero_title.setStyleSheet("font-size: 27px;")
        info.addWidget(hero_title)
        desc = QLabel("舞台も登場人物も自由自在。\nAIと一緒に、まだない物語をつくろう。")
        desc.setObjectName("subheading")
        desc.setWordWrap(True)
        info.addWidget(desc)
        info.addStretch(1)
        start = QPushButton("冒険をつくる  ▶")
        start.setObjectName("primary")
        start.setMinimumHeight(48)
        start.clicked.connect(lambda: self.select_page(1))
        info.addWidget(start)
        hero_box.addLayout(info, 2)
        layout.addWidget(hero, 1)

        section_row = QHBoxLayout()
        section = QLabel("ADVENTURE HUB")
        section.setObjectName("panelTitle")
        section_row.addWidget(section)
        section_row.addStretch(1)
        hint = QLabel("旅の準備をしよう")
        hint.setObjectName("muted")
        section_row.addWidget(hint)
        layout.addLayout(section_row)

        cards = QHBoxLayout()
        cards.setSpacing(14)
        cards.addWidget(self.quick_card("📖  冒険の記録", "セーブした物語を開く", lambda: self.select_page(2)))
        cards.addWidget(self.quick_card("🎨  世界の設定", "AI・画面・サウンドを調整", lambda: self.select_page(3)))
        layout.addLayout(cards)
        footer = QLabel("あなたの選択が、この世界の物語になる。")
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
