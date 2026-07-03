"""
MeshBot - 系统托盘图标
"""

import sys
import winreg
from PySide6.QtWidgets import QSystemTrayIcon, QMenu, QApplication
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from PySide6.QtCore import Signal, Qt


# 注册表路径（开机自启）
_AUTOSTART_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_AUTOSTART_NAME = "MeshBot"


def _generate_default_icon() -> QIcon:
    """生成默认图标（蓝底白字 M）"""
    pixmap = QPixmap(64, 64)
    pixmap.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    # 圆角矩形背景
    painter.setBrush(QColor("#89b4fa"))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(2, 2, 60, 60, 12, 12)
    # 文字
    painter.setPen(QColor("#1e1e2e"))
    font = QFont("Segoe UI", 28, QFont.Bold)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignCenter, "M")
    painter.end()
    return QIcon(pixmap)


def get_app_icon() -> QIcon:
    """获取应用图标，优先加载 resources/icon.png，否则生成默认"""
    try:
        from pathlib import Path
        icon_path = Path(__file__).parent.parent / "resources" / "icon.png"
        if icon_path.exists():
            return QIcon(str(icon_path))
    except Exception:
        pass
    return _generate_default_icon()


def set_auto_start(enabled: bool):
    """设置/取消开机自启（Windows 注册表）"""
    if sys.platform != "win32":
        return
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, _AUTOSTART_KEY, 0,
                             winreg.KEY_SET_VALUE | winreg.KEY_READ)
        if enabled:
            exe_path = sys.executable
            script_path = sys.argv[0]
            cmd = f'"{exe_path}" "{script_path}"'
            winreg.SetValueEx(key, _AUTOSTART_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, _AUTOSTART_NAME)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
    except Exception as e:
        print(f"[Tray] 设置开机自启失败: {e}")


class TrayIcon(QSystemTrayIcon):
    """MeshBot 系统托盘图标"""

    open_main_window = Signal()
    request_mesh_connect = Signal()
    request_mesh_disconnect = Signal()
    quit_app = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setIcon(get_app_icon())
        self.setToolTip("MeshBot - 微信 Mesh 桥接")

        # 双击打开主界面
        self.activated.connect(self._on_activated)

        # 右键菜单
        menu = QMenu()

        self.action_open = menu.addAction("打开主界面")
        self.action_open.triggered.connect(self.open_main_window)

        menu.addSeparator()

        self.action_mesh_connect = menu.addAction("连接 Mesh")
        self.action_mesh_connect.triggered.connect(self.request_mesh_connect)

        self.action_mesh_disconnect = menu.addAction("断开 Mesh")
        self.action_mesh_disconnect.triggered.connect(self.request_mesh_disconnect)

        menu.addSeparator()

        self.action_quit = menu.addAction("退出")
        self.action_quit.triggered.connect(self.quit_app)

        self.setContextMenu(menu)

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.open_main_window.emit()

    def notify(self, title: str, message: str, icon=None):
        """显示系统通知气泡"""
        if icon is None:
            icon = QSystemTrayIcon.Information
        if self.supportsMessages():
            self.showMessage(title, message, icon, 3000)

    def set_mesh_connected(self):
        self.action_mesh_connect.setVisible(False)
        self.action_mesh_disconnect.setVisible(True)

    def set_mesh_disconnected(self):
        self.action_mesh_connect.setVisible(True)
        self.action_mesh_disconnect.setVisible(False)
