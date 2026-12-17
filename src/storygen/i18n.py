"""Small persisted UI-language helper for the Textual interface."""

from __future__ import annotations

from typing import Final

from storygen.storage.app_state.io import read_app_state, write_app_state

SUPPORTED_LANGUAGES: Final[dict[str, str]] = {"en": "English", "ja": "日本語"}
DEFAULT_LANGUAGE: Final[str] = "en"

_TRANSLATIONS: Final[dict[str, dict[str, str]]] = {
    "ja": {
        "Resume Last": "前回の続き",
        "New Story": "新しい物語",
        "Quick Start": "クイックスタート",
        "Existing Stories": "保存した物語",
        "Characters": "キャラクター",
        "Settings": "設定",
        "Quit": "終了",
        "Resume Last Story": "前回の物語を再開",
        "No previous story to resume.": "再開できる物語がありません。",
        "Last story was deleted.": "前回の物語は削除されています。",
        "Last story no longer exists.": "前回の物語は見つかりません。",
        "No presets available": "利用できるプリセットがありません。",
    }
}


def get_language() -> str:
    """Return the saved UI language, falling back safely to English."""
    value = read_app_state().get("ui_language", DEFAULT_LANGUAGE)
    return value if isinstance(value, str) and value in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE


def set_language(language: str) -> None:
    """Persist a supported UI language without disturbing other app settings."""
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported UI language: {language}")
    state = read_app_state()
    state["ui_language"] = language
    write_app_state(state)


def tr(message: str) -> str:
    """Translate a UI string into the currently selected language."""
    return _TRANSLATIONS.get(get_language(), {}).get(message, message)
