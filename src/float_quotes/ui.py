from dataclasses import dataclass
from datetime import datetime
import math
from typing import Any

from PySide6.QtCore import QObject, QPoint, QRunnable, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QColor, QMouseEvent
from PySide6.QtWidgets import (
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from float_quotes.config import AppConfig, save_config
from float_quotes.data import QuoteService
from float_quotes.models import QuoteBatch, QuoteItem
from float_quotes.startup import is_autostart_enabled, set_autostart


@dataclass(slots=True)
class Palette:
    background = "rgba(12, 15, 20, 230)"
    shell_border = "rgba(255, 255, 255, 34)"
    card_bg = "rgba(255, 255, 255, 18)"
    card_border = "rgba(255, 255, 255, 32)"
    text_primary = "#F3F7FF"
    text_muted = "#9EA8B8"
    up = "#34C759"
    down = "#FF3B30"
    flat = "#8E8E93"


class FetchSignals(QObject):
    success = Signal(object)
    fail = Signal(str)


class FetchRunnable(QRunnable):
    def __init__(self, service: QuoteService, symbols: list[Any]) -> None:
        super().__init__()
        self._service = service
        self._symbols = symbols
        self.signals = FetchSignals()

    def run(self) -> None:
        try:
            payload = self._service.fetch(self._symbols)
            self.signals.success.emit(payload)
        except Exception as exc:
            self.signals.fail.emit(str(exc))


class QuoteRow(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("QuoteRow")
        self._name = QLabel("—")
        self._symbol = QLabel("--")
        self._price = QLabel("—")
        self._pct = QLabel("--")

        self._name.setStyleSheet(
            f"color: {Palette.text_primary}; font-size: 17px; font-weight: 700;"
        )
        self._symbol.setStyleSheet(f"color: {Palette.text_muted}; font-size: 12px;")
        self._price.setStyleSheet(
            f"color: {Palette.text_primary}; font-size: 24px; font-weight: 650;"
        )
        self._pct.setStyleSheet(
            f"color: {Palette.flat}; font-size: 13px; font-weight: 700;"
        )
        self._pct.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(2)
        left.addWidget(self._name)
        left.addWidget(self._symbol)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(2)
        right.addWidget(self._price)
        right.addWidget(self._pct)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(0)

        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.addLayout(left, 1)
        content.addLayout(right, 1)
        root.addLayout(content)

        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(106)
        self._apply_card_style("flat")

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(0, 0, 0, 70))
        self.setGraphicsEffect(shadow)

    def _apply_card_style(self, trend: str) -> None:
        border_color = Palette.card_border
        if trend == "up":
            border_color = "rgba(52, 199, 89, 68)"
        elif trend == "down":
            border_color = "rgba(255, 59, 48, 66)"

        self.setStyleSheet(
            "QWidget#QuoteRow { "
            "border-radius: 24px; "
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:1, "
            "stop:0 rgba(255, 255, 255, 26), stop:1 rgba(255, 255, 255, 10)); "
            f"border: 1px solid {border_color}; "
            "}"
        )

    def update_item(self, item: QuoteItem) -> None:
        self._name.setText(item.name)
        self._symbol.setText(item.symbol)
        self._price.setText(_format_price(item.price, item.currency))

        sign = "+" if item.change_percent > 0 else ""
        self._pct.setText(f"{sign}{item.change_percent:.2f}%")
        if item.trend == "up":
            tone = Palette.up
        elif item.trend == "down":
            tone = Palette.down
        else:
            tone = Palette.flat

        self._pct.setStyleSheet(
            f"color: {tone}; font-size: 13px; font-weight: 700;"
            "letter-spacing: 0.2px;"
        )
        self._apply_card_style(item.trend)


def _format_price(price: float, currency: str) -> str:
    prefix = "$"
    if currency == "CNY":
        prefix = "¥"
    if price >= 1000:
        return f"{prefix}{price:,.2f}"
    if price >= 1:
        return f"{prefix}{price:.2f}"
    return f"{prefix}{price:.4f}"


class FloatQuotesWidget(QWidget):
    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self._config = config
        self._service = QuoteService()
        self._pool = QThreadPool.globalInstance()
        self._is_fetching = False
        self._drag_start: QPoint | None = None
        self._rows: dict[str, QuoteRow] = {}
        self._last_error: str | None = None
        self._last_updated_at = "--:--:--"
        self._refresh_healthy = True
        self._pulse_phase = 0.0

        self._setup_window()
        self._build_ui()
        self._apply_autostart_status()
        self._start_timer()
        self._start_clock_timer()
        self._start_status_light_timer()

        self.move(config.pos_x, config.pos_y)
        self.refresh()

    def _setup_window(self) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self._config.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowOpacity(self._config.opacity)
        self.resize(self._config.width, 690)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(0)

        self._shell = QWidget(self)
        self._shell.setObjectName("Shell")
        root.addWidget(self._shell)

        self.setStyleSheet(
            f"""
            QWidget#Shell {{
              background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 rgba(20, 24, 31, 230), stop:1 rgba(10, 13, 18, 226));
              border: 1px solid {Palette.shell_border};
              border-radius: 30px;
            }}
            QLabel {{
              color: {Palette.text_primary};
            }}
            """
        )
        shell_shadow = QGraphicsDropShadowEffect(self._shell)
        shell_shadow.setBlurRadius(44)
        shell_shadow.setOffset(0, 10)
        shell_shadow.setColor(QColor(0, 0, 0, 100))
        self._shell.setGraphicsEffect(shell_shadow)

        body = QVBoxLayout(self._shell)
        body.setContentsMargins(16, 14, 16, 16)
        body.setSpacing(10)

        self._status_light = QLabel()
        self._status_light.setFixedSize(12, 12)
        self._status_light.setToolTip("数据刷新状态")
        self._clock = QLabel("--:--:--")
        self._clock.setStyleSheet(
            f"color: {Palette.text_primary}; font-size: 12px; font-weight: 650;"
        )
        self._clock.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        head = QHBoxLayout()
        head.setContentsMargins(2, 0, 2, 0)
        head.addWidget(self._status_light)
        head.addStretch()
        head.addWidget(self._clock)
        body.addLayout(head)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        for index, target in enumerate(self._config.targets):
            row = QuoteRow()
            self._rows[target.symbol] = row
            grid.addWidget(row, index // 2, index % 2)

        body.addLayout(grid)
        self._update_clock_text()

    def _start_timer(self) -> None:
        self._timer = QTimer(self)
        self._timer.setInterval(self._config.update_interval_sec * 1000)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    def _start_clock_timer(self) -> None:
        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._update_clock_text)
        self._clock_timer.start()

    def _start_status_light_timer(self) -> None:
        self._status_light_timer = QTimer(self)
        self._status_light_timer.setInterval(120)
        self._status_light_timer.timeout.connect(self._update_status_light)
        self._status_light_timer.start()
        self._update_status_light()

    def _update_clock_text(self) -> None:
        now_text = datetime.now().strftime("%H:%M:%S")
        self._clock.setText(now_text)

    def _update_status_light(self) -> None:
        if self._refresh_healthy:
            self._pulse_phase += 0.4
            pulse = (math.sin(self._pulse_phase) + 1) / 2
            alpha = int(110 + pulse * 135)
            glow = int(6 + pulse * 10)
            color = f"rgba(52, 199, 89, {alpha})"
            border = "rgba(167, 255, 194, 220)"
        else:
            color = "rgba(255, 59, 48, 255)"
            glow = 18
            border = "rgba(255, 180, 175, 255)"
        self._status_light.setStyleSheet(
            "QLabel {"
            f"background-color: {color};"
            "border-radius: 6px;"
            f"border: 1px solid {border};"
            f"box-shadow: 0 0 {glow}px {color};"
            "}"
        )

    def _apply_autostart_status(self) -> None:
        os_status = is_autostart_enabled()
        if os_status != self._config.autostart:
            self._config.autostart = os_status
            save_config(self._config)

    def contextMenuEvent(self, event: Any) -> None:  # noqa: N802
        menu = QMenu(self)
        menu.setStyleSheet(
            """
            QMenu {
              background-color: rgba(22, 25, 31, 242);
              color: #E9EEF5;
              border: 1px solid rgba(255,255,255,36);
              border-radius: 12px;
              padding: 6px;
            }
            QMenu::item {
              padding: 7px 18px;
              border-radius: 8px;
            }
            QMenu::item:selected {
              background: rgba(255,255,255,20);
            }
            """
        )
        refresh_action = menu.addAction("立即刷新")
        lock_action = menu.addAction("锁定位置")
        lock_action.setCheckable(True)
        lock_action.setChecked(self._config.locked)
        top_action = menu.addAction("始终置顶")
        top_action.setCheckable(True)
        top_action.setChecked(self._config.always_on_top)
        autostart_action = menu.addAction("开机自启")
        autostart_action.setCheckable(True)
        autostart_action.setChecked(self._config.autostart)
        menu.addSeparator()
        exit_action = menu.addAction("退出")

        action = menu.exec(event.globalPos())
        if action is refresh_action:
            self.refresh()
        elif action is lock_action:
            self._config.locked = lock_action.isChecked()
            save_config(self._config)
        elif action is top_action:
            self._toggle_topmost(top_action.isChecked())
        elif action is autostart_action:
            self._toggle_autostart(autostart_action.isChecked())
        elif action is exit_action:
            save_config(self._config)
            self.close()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and not self._config.locked:
            self._drag_start = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_start is not None and not self._config.locked:
            self.move(event.globalPosition().toPoint() - self._drag_start)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = None
            self._config.pos_x = self.x()
            self._config.pos_y = self.y()
            save_config(self._config)
        super().mouseReleaseEvent(event)

    def refresh(self) -> None:
        if self._is_fetching:
            return
        self._is_fetching = True

        job = FetchRunnable(self._service, list(self._config.targets))
        job.signals.success.connect(self._on_fetch_success)
        job.signals.fail.connect(self._on_fetch_failed)
        self._pool.start(job)

    def _on_fetch_success(self, payload: object) -> None:
        self._is_fetching = False
        batch = QuoteBatch.model_validate(payload)
        for item in batch.items:
            row = self._rows.get(item.symbol)
            if row is not None:
                row.update_item(item)
        self._last_error = None
        self._last_updated_at = batch.updated_at_text
        expected_symbols = {target.symbol for target in self._config.targets}
        fetched_symbols = {item.symbol for item in batch.items}
        self._refresh_healthy = expected_symbols == fetched_symbols

    def _on_fetch_failed(self, message: str) -> None:
        self._is_fetching = False
        self._last_error = message
        self._refresh_healthy = False

    def _toggle_topmost(self, enabled: bool) -> None:
        self._config.always_on_top = enabled
        save_config(self._config)
        self.hide()
        self._setup_window()
        self.show()

    def _toggle_autostart(self, enabled: bool) -> None:
        try:
            set_autostart(enabled)
            self._config.autostart = enabled
            save_config(self._config)
        except Exception:
            self._config.autostart = False
            save_config(self._config)
