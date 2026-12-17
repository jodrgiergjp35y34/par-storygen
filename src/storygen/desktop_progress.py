"""Background task and progress UI primitives for the native desktop app.

Long-running AI and image-provider calls must never run on the Qt UI thread.
Tasks passed to ProgressDialog execute in a QThread and can report stages and
measurable progress. ETA is shown only when a meaningful fraction is available.
"""

from __future__ import annotations

import threading
import time
import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget,
)

ProgressCallback = Callable[[str, int | None, int | None], None]
BackgroundTask = Callable[[ProgressCallback, threading.Event], Any]


class _TaskWorker(QObject):
    progress = Signal(str, object, object)
    succeeded = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, task: BackgroundTask, cancel_event: threading.Event) -> None:
        super().__init__()
        self._task = task
        self._cancel_event = cancel_event

    @Slot()
    def run(self) -> None:
        def report(stage: str, completed: int | None = None, total: int | None = None) -> None:
            self.progress.emit(stage, completed, total)

        try:
            self.succeeded.emit(self._task(report, self._cancel_event))
        except Exception as exc:
            self.failed.emit(f"{exc}\\n\\n{traceback.format_exc()}")
        finally:
            self.finished.emit()


class ProgressDialog(QDialog):
    """Run a background task with stage, progress, elapsed time, and estimated ETA.

    The task receives report(stage, completed, total) and a cooperative
    cancellation event. ETA is hidden until a meaningful fraction is reported.
    """

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        title: str = "処理しています",
        description: str = "しばらくお待ちください。",
        allow_cancel: bool = True,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(470)
        self.setWindowFlag(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.WindowType.WindowContextHelpButtonHint, False)

        self._started_at = time.monotonic()
        self._cancel_event = threading.Event()
        self._fraction: float | None = None
        self._result: Any = None
        self._error: str | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 22)
        layout.setSpacing(13)
        self.stage_label = QLabel(description)
        self.stage_label.setWordWrap(True)
        layout.addWidget(self.stage_label)

        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(9)
        layout.addWidget(self.bar)

        info = QHBoxLayout()
        self.elapsed_label = QLabel("経過時間：0秒")
        self.eta_label = QLabel("残り時間：計算中")
        info.addWidget(self.elapsed_label)
        info.addStretch(1)
        info.addWidget(self.eta_label)
        layout.addLayout(info)

        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        layout.addWidget(self.error_label)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.cancel_button = QPushButton("キャンセル")
        self.cancel_button.setEnabled(allow_cancel)
        self.cancel_button.clicked.connect(self.request_cancel)
        buttons.addWidget(self.cancel_button)
        layout.addLayout(buttons)

        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._refresh_time)
        self._timer.start()

        self._thread = QThread(self)
        self._worker: _TaskWorker | None = None

    @property
    def result_value(self) -> Any:
        return self._result

    @property
    def error_message(self) -> str | None:
        return self._error

    def start(self, task: BackgroundTask) -> None:
        """Start the task in a worker thread before calling exec()."""
        self._worker = _TaskWorker(task, self._cancel_event)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.succeeded.connect(self._on_success)
        self._worker.failed.connect(self._on_failure)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._on_thread_finished)
        self._thread.start()

    @Slot(str, object, object)
    def _on_progress(self, stage: str, completed: object, total: object) -> None:
        self.stage_label.setText(stage)
        if isinstance(completed, (int, float)) and isinstance(total, (int, float)) and total > 0:
            self._fraction = max(0.0, min(1.0, float(completed) / float(total)))
            self.bar.setRange(0, 1000)
            self.bar.setValue(round(self._fraction * 1000))
        else:
            self._fraction = None
            self.bar.setRange(0, 0)
        self._refresh_time()

    @Slot(object)
    def _on_success(self, result: object) -> None:
        self._result = result

    @Slot(str)
    def _on_failure(self, message: str) -> None:
        self._error = message
        self.stage_label.setText("処理中にエラーが発生しました。")
        self.error_label.setText(message.splitlines()[0])
        self.error_label.show()
        self.cancel_button.setText("閉じる")
        self.cancel_button.setEnabled(True)

    @Slot()
    def _on_thread_finished(self) -> None:
        if self._error is None:
            self.accept()
        else:
            self.cancel_button.setText("閉じる")

    @Slot()
    def request_cancel(self) -> None:
        if self._thread.isRunning():
            self._cancel_event.set()
            self.cancel_button.setEnabled(False)
            self.cancel_button.setText("中断しています…")
            self.stage_label.setText("安全に中断できるタイミングを待っています。")
        else:
            self.reject()

    def _refresh_time(self) -> None:
        elapsed = max(0.0, time.monotonic() - self._started_at)
        self.elapsed_label.setText(f"経過時間：{self._format_duration(elapsed)}")
        if self._fraction is not None and self._fraction >= 0.03:
            remaining = elapsed * (1.0 - self._fraction) / self._fraction
            self.eta_label.setText(f"残り時間：約{self._format_duration(remaining)}")
        else:
            self.eta_label.setText("残り時間：計算中")

    @staticmethod
    def _format_duration(seconds: float) -> str:
        value = max(0, int(seconds))
        minutes, secs = divmod(value, 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            return f"{hours}時間{minutes}分"
        if minutes:
            return f"{minutes}分{secs}秒"
        return f"{secs}秒"

    def closeEvent(self, event: object) -> None:
        if self._thread.isRunning():
            self._cancel_event.set()
            event.ignore()  # type: ignore[attr-defined]
            return
        super().closeEvent(event)  # type: ignore[arg-type]
