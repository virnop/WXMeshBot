"""
MeshBot - 微信 Mesh 桥接桌面应用
主入口文件
"""

import sys
import os

# 确保项目根目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer

from app.config import ConfigManager
from app.mesh_service import MeshService
from app.wechat_service import WeChatService
from app.router import MessageRouter
from app.tray import TrayIcon
from ui.main_window import MainWindow
from ui.styles import DARK_THEME


class MeshBotApp:
    """MeshBot 应用程序控制器"""

    def __init__(self):
        self.cfg = ConfigManager().load()

        # Qt 应用
        self.qt_app = QApplication(sys.argv)
        self.qt_app.setApplicationName("MeshBot")
        self.qt_app.setQuitOnLastWindowClosed(False)  # 关闭窗口不退出
        self.qt_app.setStyleSheet(DARK_THEME)

        # 服务
        self.mesh_service = MeshService()
        self.wechat_service = WeChatService()

        # 路由器
        self.router = MessageRouter(self.wechat_service, self.mesh_service)

        # 主窗口
        self.window = MainWindow()

        # 托盘
        self.tray = TrayIcon()

        # 连接信号
        self._connect_signals()

    def _connect_signals(self):
        """连接所有信号"""

        # --- 主窗口 -> 服务 ---
        self.window.request_wechat_bind.connect(self._on_wechat_bind)
        self.window.request_wechat_unbind.connect(self._on_wechat_unbind)
        self.window.request_mesh_connect.connect(self._on_mesh_connect)
        self.window.request_mesh_disconnect.connect(self._on_mesh_disconnect)

        # --- WeChat 服务 -> 主窗口 ---
        self.wechat_service.qr_ready.connect(self.window.set_wechat_qr_ready)
        self.wechat_service.bound.connect(self._on_wechat_bound)
        self.wechat_service.expired.connect(self._on_wechat_expired)
        self.wechat_service.error.connect(
            lambda msg: (self.window.append_log(f"[WeChat Error] {msg}"),
                         self.window.set_wechat_bound(None) if "登录失败" in msg else None)
        )

        # --- Mesh 服务 -> 主窗口 ---
        self.mesh_service.connected.connect(self._on_mesh_connected)
        self.mesh_service.disconnected.connect(self._on_mesh_disconnected)
        self.mesh_service.nodes_updated.connect(self.window.update_nodes_table)
        self.mesh_service.error.connect(
            lambda msg: self.window.append_log(f"[Mesh Error] {msg}")
        )

        # --- 路由器 -> 主窗口 ---
        self.router.log.connect(self.window.append_log)

        # --- 托盘 ---
        self.tray.open_main_window.connect(self.window.show_and_raise)
        self.tray.request_mesh_connect.connect(self._tray_mesh_connect)
        self.tray.request_mesh_disconnect.connect(self._on_mesh_disconnect)
        self.tray.quit_app.connect(self._on_quit)

    # ─────────────────────────────────────────────
    #  WeChat 操作
    # ─────────────────────────────────────────────

    def _on_wechat_bind(self):
        """用户点击绑定微信"""
        self.window.set_wechat_connecting()
        self.window.append_log("[WeChat] 正在获取二维码...")
        self.wechat_service.start_login()

    def _on_wechat_bound(self, session: dict):
        """绑定成功"""
        self.cfg.set("wechat", value=session)
        self.window.set_wechat_bound(session)
        self.window.append_log("[WeChat] 绑定成功！")
        self.tray.notify("MeshBot", "微信绑定成功")
        # 启动消息轮询
        self.wechat_service.start_polling(session)
        self.window.append_log("[WeChat] 消息监听已启动")

    def _on_wechat_expired(self):
        """会话过期"""
        self.cfg.delete("wechat")
        self.window.set_wechat_expired()
        self.tray.notify("MeshBot", "微信会话已过期，请重新绑定")

    def _on_wechat_unbind(self):
        """用户点击解绑"""
        self.wechat_service.unbind()
        self.cfg.delete("wechat")
        self.window.set_wechat_bound(None)
        self.window.append_log("[WeChat] 已解绑")

    # ─────────────────────────────────────────────
    #  Mesh 操作
    # ─────────────────────────────────────────────

    def _on_mesh_connect(self, host: str, port: int):
        """用户点击连接 Mesh"""
        self.window.set_mesh_connecting()
        self.window.append_log(f"[Mesh] 正在连接 {host}:{port}...")
        self.mesh_service.connect(host, port)

    def _on_mesh_connected(self, node_info: dict):
        """Mesh 连接成功"""
        self.window.set_mesh_connected(node_info)
        self.tray.set_mesh_connected()
        self.tray.notify("MeshBot", "Mesh 连接成功")
        user = node_info.get("user", {})
        self.window.append_log(
            f"[Mesh] 连接成功！节点: {user.get('longName', '?')} ({user.get('id', '?')})"
        )

    def _on_mesh_disconnected(self):
        """Mesh 断开"""
        self.window.set_mesh_disconnected()
        self.tray.set_mesh_disconnected()
        self.window.append_log("[Mesh] 已断开连接")

    def _on_mesh_disconnect(self):
        """用户点击断开 Mesh"""
        self.mesh_service.disconnect()

    def _tray_mesh_connect(self):
        """从托盘菜单触发连接（使用保存的配置）"""
        host = self.cfg.get("mesh", "host") or "meshtastic.local"
        port = self.cfg.get("mesh", "port") or 4403
        self._on_mesh_connect(host, port)

    # ─────────────────────────────────────────────
    #  应用生命周期
    # ─────────────────────────────────────────────

    def _on_quit(self):
        """退出应用"""
        self.wechat_service.stop_polling()
        self.mesh_service.disconnect()
        self.tray.hide()
        self.qt_app.quit()

    def run(self):
        """启动应用"""
        # 显示托盘
        self.tray.show()

        # 根据配置决定是否显示主窗口
        start_minimized = self.cfg.get("app", "start_minimized") or False
        if not start_minimized:
            self.window.show()

        # 自动恢复绑定和连接
        wechat_session = self.cfg.get("wechat")
        if wechat_session and isinstance(wechat_session, dict):
            if all(wechat_session.get(k) for k in ("token", "account_id", "base_url")):
                self.window.set_wechat_bound(wechat_session)
                self.wechat_service.start_polling(wechat_session)
                self.window.append_log("[WeChat] 已恢复绑定，消息监听已启动")

        mesh_host = self.cfg.get("mesh", "host")
        mesh_port = self.cfg.get("mesh", "port")
        if mesh_host and mesh_port:
            # 延迟 1 秒连接，等 UI 就绪
            QTimer.singleShot(1000, lambda: self._on_mesh_connect(str(mesh_host), int(mesh_port)))

        return self.qt_app.exec()


def main():
    app = MeshBotApp()
    sys.exit(app.run())


if __name__ == "__main__":
    main()
