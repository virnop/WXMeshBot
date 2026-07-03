"""
MeshBot - 自定义控件
"""

from PySide6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QFrame,
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPainter, QColor, QPixmap, QImage
import qrcode
from PIL import Image as PILImage

from ui.styles import STATUS_COLORS


class StatusIndicator(QLabel):
    """状态指示灯控件"""

    def __init__(self, text="", status="unknown", parent=None):
        super().__init__(parent)
        self._status = status
        self._text = text
        self._update_display()

    def set_status(self, status: str, text: str = None):
        self._status = status
        if text is not None:
            self._text = text
        self._update_display()

    def _update_display(self):
        color = STATUS_COLORS.get(self._status, STATUS_COLORS["unknown"])
        self.setText(f'<span style="color:{color}; font-size:16px;">●</span> {self._text}')
        self.setTextFormat(Qt.RichText)


class CardWidget(QFrame):
    """卡片容器控件"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("class", "card")
        self.setFrameShape(QFrame.StyledPanel)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        self._layout = layout

    def card_layout(self) -> QVBoxLayout:
        return self._layout


class QRCodeWidget(QWidget):
    """二维码显示控件"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setAlignment(Qt.AlignCenter)
        self._label = QLabel("等待二维码...")
        self._label.setAlignment(Qt.AlignCenter)
        self._label.setMinimumSize(200, 200)
        self._layout.addWidget(self._label)
        self._url_label = QLabel("")
        self._url_label.setAlignment(Qt.AlignCenter)
        self._url_label.setWordWrap(True)
        self._url_label.setStyleSheet("color: #89b4fa; font-size: 11px;")
        self._url_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._layout.addWidget(self._url_label)

    def set_qr_url(self, url: str):
        """生成并显示二维码"""
        try:
            qr = qrcode.QRCode(version=1, error_correction=qrcode.ERROR_CORRECT_L,
                               box_size=8, border=2)
            qr.add_data(url)
            qr.make(fit=True)
            pil_img = qr.make_image(fill_color="black", back_color="white")
            pil_img = pil_img.convert("RGB")
            pil_img = pil_img.resize((200, 200), PILImage.LANCZOS)

            # PIL -> QImage -> QPixmap
            data = pil_img.tobytes("raw", "RGB")
            qimg = QImage(data, 200, 200, 200 * 3, QImage.Format_RGB888)
            pixmap = QPixmap.fromImage(qimg)
            self._label.setPixmap(pixmap)
            self._url_label.setText(url)
        except Exception as e:
            self._label.setText(f"二维码生成失败:\n{e}")

    def clear(self):
        self._label.setText("等待二维码...")
        self._label.setPixmap(QPixmap())
        self._url_label.setText("")

    def set_text(self, text: str):
        self._label.setText(text)
        self._label.setPixmap(QPixmap())
        self._url_label.setText("")


class Separator(QFrame):
    """水平分割线"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("class", "separator")
        self.setFrameShape(QFrame.HLine)
        self.setFixedHeight(1)
