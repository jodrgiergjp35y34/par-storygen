"""Native Qt story-creation page backed by the shared WizardFlow."""

from __future__ import annotations

import asyncio
from typing import cast

from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPushButton, QSpinBox, QTextEdit, QVBoxLayout, QWidget,
)

from storygen.config import load_config
from storygen.core.models import Theme, Tone
from storygen.llm import agents
from storygen.llm.provider_factory import build_text_model
from storygen.runtime.wizard_flow import WizardFlow
from storygen.runtime.adapters import build_split_provider
from storygen.storage import app_state
from storygen.desktop_progress import ProgressDialog


class DesktopWizardPage(QWidget):
    """A first native creation flow; all AI calls run in ProgressDialog workers."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.config = load_config()
        self.flow: WizardFlow | None = None
        self.theme: Theme | None = None
        self.characters = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(42, 32, 42, 32)
        layout.setSpacing(12)
        title = QLabel("新しい物語")
        title.setObjectName("heading")
        layout.addWidget(title)
        intro = QLabel("物語の条件を決め、AIに舞台と登場人物を考えてもらいます。")
        intro.setObjectName("subheading")
        layout.addWidget(intro)

        form = QFormLayout()
        self.theme_prompt = QTextEdit()
        self.theme_prompt.setPlaceholderText("舞台・時代・世界観・物語のきっかけ。空欄ならおまかせ。")
        self.theme_prompt.setFixedHeight(86)
        form.addRow("物語の設定", self.theme_prompt)

        self.tone = QComboBox()
        self.tone.addItem("まじめ", "serious")
        self.tone.addItem("コミカル", "silly")
        self.tone.addItem("ダーク", "dark")
        self.tone.addItem("幻想的", "whimsical")
        self.tone.addItem("ミステリー", "mysterious")
        self.tone.addItem("恋愛", "romantic")
        self.tone.addItem("アクション", "action")
        self.tone.addItem("意外性重視", "unexpected")
        form.addRow("雰囲気", self.tone)

        self.narration = QComboBox()
        self.narration.addItem("一人称", "first_person")
        self.narration.addItem("三人称", "third_person")
        self.narration.addItem("第四の壁", "fourth_wall")
        form.addRow("語り方", self.narration)

        self.art_style = QLineEdit(app_state.DEFAULT_ART_STYLE)
        form.addRow("画風", self.art_style)

        self.length = QSpinBox()
        self.length.setRange(app_state.MIN_TARGET_MAJOR_BEATS, app_state.MAX_TARGET_MAJOR_BEATS)
        self.length.setValue(app_state.DEFAULT_TARGET_MAJOR_BEATS)
        form.addRow("物語の長さ（主要場面数）", self.length)

        self.pacing = QComboBox()
        self.pacing.addItem("ゆっくり", "slow")
        self.pacing.addItem("標準", "moderate")
        self.pacing.addItem("速い", "fast")
        form.addRow("進行速度", self.pacing)

        self.reader = QComboBox()
        for label, value in [
            ("5歳以下", "ages_0_5"), ("6〜10歳", "ages_6_10"),
            ("11〜15歳", "ages_11_15"), ("15歳以上", "ages_15_plus"),
        ]:
            self.reader.addItem(label, value)
        form.addRow("読者層", self.reader)
        layout.addLayout(form)

        self.theme_preview = QLabel("まだテーマは生成されていません。")
        self.theme_preview.setWordWrap(True)
        self.theme_preview.setObjectName("muted")
        layout.addWidget(self.theme_preview)

        self.character_prompt = QTextEdit()
        self.character_prompt.setPlaceholderText("登場人物への希望（任意）")
        self.character_prompt.setFixedHeight(64)
        layout.addWidget(QLabel("登場人物への希望"))
        layout.addWidget(self.character_prompt)

        actions = QHBoxLayout()
        self.theme_button = QPushButton("テーマを生成")
        self.theme_button.setObjectName("primary")
        self.theme_button.clicked.connect(self.generate_theme)
        self.cast_button = QPushButton("登場人物を生成")
        self.cast_button.setObjectName("secondary")
        self.cast_button.setEnabled(False)
        self.cast_button.clicked.connect(self.generate_cast)
        actions.addWidget(self.theme_button)
        actions.addWidget(self.cast_button)
        layout.addLayout(actions)

        self.cast_select = QComboBox()
        self.cast_select.setEnabled(False)
        layout.addWidget(QLabel("あなたが操作する主人公"))
        layout.addWidget(self.cast_select)

        self.begin_button = QPushButton("物語を作成して保存")
        self.begin_button.setObjectName("primary")
        self.begin_button.setEnabled(False)
        self.begin_button.clicked.connect(self.create_story)
        layout.addWidget(self.begin_button)
        layout.addStretch(1)

    def _ensure_flow(self) -> WizardFlow:
        """Build providers on first use so a missing API key cannot crash app startup."""
        if self.flow is None:
            self.text_model = build_text_model(self.config.text_config)
            self.image_provider = build_split_provider(
                art_config=self.config.image_config,
                character_config=self.config.character_image_config,
            )
            native = self.config.text_config.provider == "ollama"
            self.flow = WizardFlow(
                text_config=self.config.text_config,
                image_config=self.config.image_config,
                character_image_config=self.config.character_image_config,
                theme_agent=agents.build_theme_agent(self.text_model, native_output=native),
                character_agent_factory=lambda theme: agents.build_character_agent(
                    self.text_model, theme=theme, native_output=native
                ),
                blurb_agent_factory=lambda theme, chars, style: agents.build_blurb_agent(
                    self.text_model, theme=theme, characters=chars, narration_style=style
                ),
                outline_agent_factory=lambda theme, chars, tone, target: agents.build_story_outline_agent(
                    self.text_model, native_output=native
                ),
                adapt_agent_factory=lambda theme: agents.build_adapt_backstory_agent(
                    self.text_model, theme=theme, native_output=native
                ),
                image_provider=self.image_provider,
            )
        return self.flow

    def _run_task(self, title: str, description: str, task):
        dialog = ProgressDialog(
            self, title=title, description=description, allow_cancel=False
        )
        dialog.start(task)
        dialog.exec()
        if dialog.error_message:
            QMessageBox.critical(self, "処理エラー", dialog.error_message)
            return None
        return dialog.result_value

    def generate_theme(self) -> None:
        prompt = self.theme_prompt.toPlainText()
        self.theme_button.setEnabled(False)
        try:
            theme = self._run_task(
                "テーマを考えています",
                "AIが物語の舞台と導入を考えています。",
                lambda report, cancel: self._theme_task(prompt, report),
            )
        finally:
            self.theme_button.setEnabled(True)
        if theme is None:
            return
        self.theme = cast(Theme, theme)
        self.theme_preview.setText(
            f"【{self.theme.title}】\n{self.theme.setting}\n\n{self.theme.premise}"
        )
        self.cast_button.setEnabled(True)
        self.begin_button.setEnabled(False)

    def _theme_task(self, prompt: str, report):
        report("物語のテーマを生成中…", None, None)
        return asyncio.run(self._ensure_flow().propose_theme(prompt))

    def generate_cast(self) -> None:
        if self.theme is None:
            return
        prompt = self.character_prompt.toPlainText()
        self.cast_button.setEnabled(False)
        try:
            result = self._run_task(
                "登場人物を準備しています",
                "AIが登場人物を考えています。",
                lambda report, cancel: self._cast_task(prompt, report),
            )
        finally:
            self.cast_button.setEnabled(True)
        if result is None:
            return
        self.characters = result
        self.cast_select.clear()
        for character in self.characters:
            self.cast_select.addItem(character.name, character.id)
        self.cast_select.setEnabled(bool(self.characters))
        self.begin_button.setEnabled(bool(self.characters))

    def _cast_task(self, prompt: str, report):
        report("登場人物を生成中…", None, None)
        return asyncio.run(self._ensure_flow().generate_characters(
            cast(Theme, self.theme), user_prompt=prompt
        ))

    def create_story(self) -> None:
        if self.theme is None or not self.characters or self.cast_select.currentIndex() < 0:
            return
        self.begin_button.setEnabled(False)
        tone = Tone(preset=self.tone.currentData())
        options = {
            "theme": self.theme,
            "tone": tone,
            "narration_style": self.narration.currentData(),
            "characters": self.characters,
            "player_character_id": self.cast_select.currentData(),
            "art_style": self.art_style.text().strip() or app_state.DEFAULT_ART_STYLE,
            "target_major_beats": self.length.value(),
            "reader_level": self.reader.currentData(),
            "pacing": self.pacing.currentData(),
            "theme_prompt": self.theme_prompt.toPlainText(),
            "character_prompt": self.character_prompt.toPlainText(),
        }
        try:
            save = self._run_task(
                "物語の世界を構築しています",
                "立ち絵・物語の構成・紹介文・表紙画像を準備します。",
                lambda report, cancel: self._save_task(options, report),
            )
        finally:
            self.begin_button.setEnabled(True)
        if save is not None:
            QMessageBox.information(
                self, "物語を保存しました",
                f"「{save.theme.title}」を作成し、セーブデータに保存しました。\n"
                "ゲームプレイ画面とライブラリ表示は、次の統合作業で接続します。",
            )

    def _save_task(self, options: dict, report):
        def on_progress(stage: str) -> None:
            report(stage, None, None)
        return asyncio.run(self._ensure_flow().build_initial_save(
            **options, on_progress=on_progress
        ))
