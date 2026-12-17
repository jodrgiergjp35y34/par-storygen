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
        "Language": "表示言語",
        "English": "英語",
        "Japanese": "日本語",
        "Language saved. Restart the app to apply it everywhere.": "表示言語を保存しました。アプリを再起動すると全画面に反映されます。",
        "Text provider": "文章生成AI",
        "Provider": "プロバイダー",
        "Model": "モデル",
        "Base URL (blank = use provider default)": "接続先URL（空欄なら既定値）",
        "API key (blank = use provider env var)": "APIキー（空欄なら環境変数を使用）",
        "Leave blank to use env var": "空欄なら環境変数を使用",
        "Art generation provider (scenes + covers)": "画像生成AI（場面・表紙）",
        "Open Style Gallery": "画風ギャラリーを開く",
        "Fallback provider (optional)": "予備プロバイダー（任意）",
        "Fallback model": "予備モデル",
        "Character portrait provider": "キャラクター立ち絵の生成AI",
        "Wizard defaults": "物語作成の初期設定",
        "Default theme": "物語の初期テーマ",
        "Default tone": "雰囲気",
        "Default narration style": "語り方",
        "Default art style": "画風",
        "Default story length (major beats)": "物語の長さ（主要場面数）",
        "Default reader level": "対象年齢",
        "Default pacing": "物語のテンポ",
        "Default character requirements": "キャラクターの初期設定",
        "Image generation": "画像生成",
        "Enable image generation (portraits + scenes)": "画像生成を有効にする（立ち絵・場面）",
        "Stream partial scene previews (OpenAI only — adds ~5% cost)": "場面画像を生成途中から表示（OpenAIのみ・費用約5%増）",
        "Auto-open full-res images in system viewer when generated": "生成した画像をシステムの画像ビューアーで自動表示",
        "Graphics protocol": "画像表示方式",
        "Branch prefetch": "分岐の先行生成",
        "Enable branch prefetch (generates next beats while you read — extra LLM cost)": "分岐を先行生成する（読書中に次の場面を生成・追加費用あり）",
        "Prefetch scene images too (extra image cost)": "場面画像も先行生成する（追加費用あり）",
        "Developer": "開発者向け",
        "Cache raw LLM exchanges for debugging (no gameplay effect)": "AIとの通信内容を記録する（デバッグ用・ゲーム進行には影響なし）",
        "Auto-select choices (random, waits for image + TTS)": "選択肢を自動選択する（画像・音声の準備を待機）",
        "Narrative Recap": "物語の振り返り",
        "Auto-show recap every N major beats": "主要場面N回ごとに振り返りを自動表示",
        "Show recap when resuming a story": "物語の再開時に振り返りを表示",
        "Interval (major beats):": "間隔（主要場面数）：",
        "Text-to-speech": "音声読み上げ",
        "Voice": "音声",
        "Preview": "試聴",
        "Refresh": "更新",
        "Auto-read story beats aloud when generated": "場面が生成されたら自動で読み上げる",
        "Generate/play audio for recaps when shown": "振り返り表示時に音声を生成・再生する",
        "Pregenerate audio during branch prefetch (uses current voice; spends provider credits)": "分岐の先行生成中に音声も生成する（現在の音声を使用・利用料が発生）",
        "Save": "保存",
        "Reset to defaults": "初期設定に戻す",
        "Settings saved.": "設定を保存しました。",
        "Reset to defaults — press Save to persist.": "初期設定に戻しました。保存するには「保存」を押してください。",
        "Exit Settings without saving changes?": "変更を保存せずに設定を終了しますか？",
        "Exit": "終了",
        "Stay": "戻る",
        "Slow": "ゆっくり",
        "Moderate": "標準",
        "Fast": "速い",
        "Next": "次へ",
        "Generate Characters": "キャラクターを生成",
        "Begin Story": "物語を始める",
        "Import from Library": "ライブラリから追加",
        "Load Preset": "プリセットを読み込む",
        "Save as Preset": "プリセットとして保存",
        "Save generated characters to catalog": "生成したキャラクターをカタログに保存",
        "Choose the player-controlled protagonist": "操作する主人公を選択",
        "Custom tone descriptor (e.g. melancholy comedy)": "独自の雰囲気（例：哀愁のあるコメディ）",
        "e.g. children's story book, watercolor, noir comic": "例：児童文学風、水彩画、ノワール漫画",
        "First Person": "一人称",
        "Third Person": "三人称",
        "Fourth Wall (characters can address player)": "第四の壁を越える（登場人物がプレイヤーに話しかける）",
        "Silly": "ばかばかしい",
        "Serious": "シリアス",
        "Dark": "ダーク",
        "Whimsical": "幻想的",
        "Mysterious": "ミステリアス",
        "Romantic": "ロマンチック",
        "Action": "アクション",
        "Unexpected": "意外性重視",
        "Custom (use descriptor below)": "カスタム（下欄に入力）",
        "Describe your story setting, or leave blank for a surprise.": "物語の舞台や設定を入力してください。空欄ならおまかせで生成します。",
        "Pick a tone preset. Choose Custom to enter your own descriptor.": "物語の雰囲気を選んでください。「カスタム」なら独自に指定できます。",
        "Choose narration style.": "語り方を選んでください。",
        "Describe the visual style for illustrations (applied to portraits and scene images).": "イラストの画風を指定してください（立ち絵と場面画像に適用されます）。",
        "Select the target reader age range. This adjusts vocabulary, sentence complexity, and thematic depth.": "対象とする読者の年齢層を選んでください。語彙・文章の複雑さ・テーマの深さが調整されます。",
        "Describe characters you want (names, traits, count, etc.) or leave blank to let the LLM invent them.\\nPress [b]Ctrl+L[/] to import from your character library or [b]Ctrl+I[/] to import a reference image.": "登場させたいキャラクター（名前、特徴、人数など）を入力してください。空欄ならAIが考えます。\\n[b]Ctrl+L[/]でキャラクターライブラリから、[b]Ctrl+I[/]で参考画像から追加できます。",
        "Choose which character you control. The AI will not decide this character's unchosen actions, dialogue, or private thoughts.": "あなたが操作するキャラクターを選んでください。AIが、選択していない行動・発言・内心を勝手に決めることはありません。",
        "Step:": "手順：",
        "The End": "物語の終わり",
        "Back": "戻る",
        "Back 1 node": "1場面戻る",
        "Regen": "再生成",
        "Info": "情報",
        "Previously on...": "これまでのあらすじ",
        "Auto play": "自動進行",
        "Read aloud": "読み上げ",
        "Restart TTS": "読み上げ再開",
        "Stop TTS": "読み上げ停止",
        "Main menu": "メインメニュー",
        "Pick 1": "選択肢1",
        "Pick 2": "選択肢2",
        "Pick 3": "選択肢3",
        "Pick 4": "選択肢4",
        "Pick 5": "選択肢5",
        "Pick 6": "選択肢6",
        "Pick 7": "選択肢7",
        "Pick 8": "選択肢8",
        "Pick 9": "選択肢9",
        "▼ Choice": "▼ 選択肢",
        "▲ Choice": "▲ 選択肢",
        "Pick ▸": "決定 ▸",
        "Export book": "本として書き出す",
        "You chose:": "選択：",
        "Generating next beat…": "次の場面を生成中…",
        "New character(s) joined:": "新しいキャラクターが登場しました：",
        "Regenerating scene image…": "場面画像を再生成中…",
        "Generating edited image…": "編集した画像を生成中…",
        "Edit regen failed.": "画像の編集・再生成に失敗しました。",
        "Generating recap…": "あらすじを生成中…",
        "Recap failed:": "あらすじの生成に失敗しました：",
        "Cannot regenerate — this beat already has descendant nodes.": "再生成できません。この場面から先の物語がすでに存在します。",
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
