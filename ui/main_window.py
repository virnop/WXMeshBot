"""
MeshBot - 主窗口
"""

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QLineEdit, QCheckBox, QTextEdit, QTableWidget,
    QTableWidgetItem, QHeaderView, QSplitter, QGroupBox,
    QSpinBox, QMessageBox, QScrollArea, QSizePolicy,
)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QCloseEvent

from ui.widgets import StatusIndicator, CardWidget, QRCodeWidget, Separator
from app.config import ConfigManager


class MainWindow(QMainWindow):
    """MeshBot 主窗口"""

    # 信号（由外部服务连接）
    request_wechat_bind = Signal()
    request_wechat_unbind = Signal()
    request_mesh_connect = Signal(str, int)
    request_mesh_disconnect = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("MeshBot - 微信 Mesh 桥接")
        self.setMinimumSize(900, 650)
        self.resize(1000, 700)
        self.cfg = ConfigManager()
        self._build_ui()
        self._load_settings()

    # ─────────────────────────────────────────────
    #  UI 构建
    # ─────────────────────────────────────────────

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(16, 12, 16, 12)
        root_layout.setSpacing(12)

        # -- 顶部标题 --
        header = QHBoxLayout()
        title = QLabel("MeshBot")
        title.setProperty("class", "title")
        header.addWidget(title)
        header.addStretch()

        self.wechat_status = StatusIndicator("WeChat: 未绑定", "unknown")
        self.mesh_status = StatusIndicator("Mesh: 未连接", "unknown")
        header.addWidget(self.wechat_status)
        header.addWidget(QLabel("  "))
        header.addWidget(self.mesh_status)
        root_layout.addLayout(header)

        # -- 中部: 分割器 --
        splitter = QSplitter(Qt.Horizontal)
        root_layout.addWidget(splitter, stretch=1)

        # 左面板 (WeChat)
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QScrollArea.NoFrame)
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 8, 0)
        left_layout.setSpacing(12)
        self._build_wechat_panel(left_layout)
        left_layout.addStretch()
        left_scroll.setWidget(left_widget)
        splitter.addWidget(left_scroll)

        # 右面板 (Mesh)
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QScrollArea.NoFrame)
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.setSpacing(12)
        self._build_mesh_panel(right_layout)
        right_layout.addStretch()
        right_scroll.setWidget(right_widget)
        splitter.addWidget(right_scroll)

        splitter.setSizes([420, 520])

        # -- 底部: 消息日志 --
        log_label = QLabel("消息日志")
        log_label.setProperty("class", "subtitle")
        root_layout.addWidget(log_label)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMinimumHeight(120)
        root_layout.addWidget(self.log_text, stretch=1)

        # -- 底部设置栏 --
        bottom = QHBoxLayout()
        self.cb_start_minimized = QCheckBox("启动时最小化到托盘")
        self.cb_start_minimized.toggled.connect(self._on_setting_changed)
        bottom.addWidget(self.cb_start_minimized)

        self.cb_auto_start = QCheckBox("开机自启动")
        self.cb_auto_start.toggled.connect(self._on_setting_changed)
        bottom.addWidget(self.cb_auto_start)

        bottom.addStretch()

        self.btn_clear_log = QPushButton("清空日志")
        self.btn_clear_log.clicked.connect(self.log_text.clear)
        bottom.addWidget(self.btn_clear_log)
        root_layout.addLayout(bottom)

    def _build_wechat_panel(self, parent_layout):
        """构建 WeChat 绑定面板"""
        card = CardWidget()
        layout = card.card_layout()

        title = QLabel("WeChat ClawBot")
        title.setProperty("class", "title")
        layout.addWidget(title)

        # 绑定信息
        self.wechat_info_label = QLabel("未绑定")
        self.wechat_info_label.setWordWrap(True)
        self.wechat_info_label.setStyleSheet("color: #a6adc8;")
        layout.addWidget(self.wechat_info_label)

        # 二维码区域
        self.qr_widget = QRCodeWidget()
        self.qr_widget.setVisible(False)
        layout.addWidget(self.qr_widget)

        # 按钮
        btn_row = QHBoxLayout()
        self.btn_wechat_bind = QPushButton("绑定微信")
        self.btn_wechat_bind.clicked.connect(self.request_wechat_bind)
        btn_row.addWidget(self.btn_wechat_bind)

        self.btn_wechat_unbind = QPushButton("解绑")
        self.btn_wechat_unbind.setProperty("class", "danger")
        self.btn_wechat_unbind.clicked.connect(self.request_wechat_unbind)
        self.btn_wechat_unbind.setVisible(False)
        btn_row.addWidget(self.btn_wechat_unbind)
        layout.addLayout(btn_row)

        parent_layout.addWidget(card)

    def _build_mesh_panel(self, parent_layout):
        """构建 Meshtastic 连接面板"""
        card = CardWidget()
        layout = card.card_layout()

        title = QLabel("Meshtastic 节点")
        title.setProperty("class", "title")
        layout.addWidget(title)

        # 连接配置
        conn_row = QHBoxLayout()
        conn_row.addWidget(QLabel("地址:"))
        self.mesh_host_input = QLineEdit()
        self.mesh_host_input.setPlaceholderText("meshtastic.local")
        conn_row.addWidget(self.mesh_host_input, stretch=1)
        conn_row.addWidget(QLabel("端口:"))
        self.mesh_port_input = QSpinBox()
        self.mesh_port_input.setRange(1, 65535)
        self.mesh_port_input.setValue(4403)
        conn_row.addWidget(self.mesh_port_input)
        layout.addLayout(conn_row)

        # 连接按钮
        btn_row = QHBoxLayout()
        self.btn_mesh_connect = QPushButton("连接")
        self.btn_mesh_connect.clicked.connect(self._on_mesh_connect_clicked)
        btn_row.addWidget(self.btn_mesh_connect)

        self.btn_mesh_disconnect = QPushButton("断开")
        self.btn_mesh_disconnect.setProperty("class", "danger")
        self.btn_mesh_disconnect.clicked.connect(self.request_mesh_disconnect)
        self.btn_mesh_disconnect.setVisible(False)
        btn_row.addWidget(self.btn_mesh_disconnect)
        layout.addLayout(btn_row)

        # 节点信息
        self.mesh_info_label = QLabel("未连接")
        self.mesh_info_label.setWordWrap(True)
        self.mesh_info_label.setStyleSheet("color: #a6adc8;")
        layout.addWidget(self.mesh_info_label)

        # 节点表格
        self.nodes_table = QTableWidget()
        self.nodes_table.setColumnCount(5)
        self.nodes_table.setHorizontalHeaderLabels(["名称", "ID", "硬件", "SNR", "最后在线"])
        self.nodes_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.nodes_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.nodes_table.setAlternatingRowColors(True)
        self.nodes_table.setMaximumHeight(200)
        self.nodes_table.setVisible(False)
        layout.addWidget(self.nodes_table)

        parent_layout.addWidget(card)

    # ─────────────────────────────────────────────
    #  设置加载/保存
    # ─────────────────────────────────────────────

    def _load_settings(self):
        self.mesh_host_input.setText(self.cfg.get("mesh", "host") or "meshtastic.local")
        self.mesh_port_input.setValue(self.cfg.get("mesh", "port") or 4403)
        self.cb_start_minimized.blockSignals(True)
        self.cb_start_minimized.setChecked(self.cfg.get("app", "start_minimized") or False)
        self.cb_start_minimized.blockSignals(False)
        self.cb_auto_start.blockSignals(True)
        self.cb_auto_start.setChecked(self.cfg.get("app", "auto_start") or False)
        self.cb_auto_start.blockSignals(False)

    def _on_setting_changed(self):
        self.cfg.set("app", "start_minimized", self.cb_start_minimized.isChecked())
        self.cfg.set("app", "auto_start", self.cb_auto_start.isChecked())
        # 处理开机自启注册表
        from app.tray import set_auto_start
        set_auto_start(self.cb_auto_start.isChecked())

    def _on_mesh_connect_clicked(self):
        host = self.mesh_host_input.text().strip()
        port = self.mesh_port_input.value()
        if not host:
            return
        self.cfg.set("mesh", "host", host)
        self.cfg.set("mesh", "port", port)
        self.request_mesh_connect.emit(host, port)

    # ─────────────────────────────────────────────
    #  状态更新（由外部服务调用）
    # ─────────────────────────────────────────────

    def set_wechat_bound(self, session: dict | None):
        """更新 WeChat 绑定状态"""
        if session:
            self.wechat_status.set_status("connected", "WeChat: 已绑定")
            self.wechat_info_label.setText(
                f"Account: {session.get('account_id', '?')}\n"
                f"User ID: {session.get('user_id', '?')}\n"
                f"Base URL: {session.get('base_url', '?')}"
            )
            self.btn_wechat_bind.setVisible(False)
            self.btn_wechat_unbind.setVisible(True)
            self.qr_widget.setVisible(False)
        else:
            self.wechat_status.set_status("disconnected", "WeChat: 未绑定")
            self.wechat_info_label.setText("未绑定")
            self.btn_wechat_bind.setVisible(True)
            self.btn_wechat_unbind.setVisible(False)

    def set_wechat_connecting(self):
        self.wechat_status.set_status("connecting", "WeChat: 等待扫码...")
        self.btn_wechat_bind.setEnabled(False)

    def set_wechat_qr_ready(self, url: str):
        self.qr_widget.set_qr_url(url)
        self.qr_widget.setVisible(True)

    def set_wechat_expired(self):
        self.set_wechat_bound(None)
        self.qr_widget.setVisible(False)
        self.btn_wechat_bind.setEnabled(True)
        self.append_log("[WeChat] 会话已过期，请重新绑定")

    def set_mesh_connected(self, node_info: dict):
        """更新 Mesh 连接状态"""
        self.mesh_status.set_status("connected", "Mesh: 已连接")
        user = node_info.get("user", {})
        pos = node_info.get("position", {})
        metrics = node_info.get("deviceMetrics", {})
        self.mesh_info_label.setText(
            f"名称: {user.get('longName', '?')} ({user.get('shortName', '?')})\n"
            f"ID: {user.get('id', '?')}  硬件: {user.get('hwModel', '?')}\n"
            f"位置: {pos.get('latitude', '?')}°N, {pos.get('longitude', '?')}°E\n"
            f"电量: {metrics.get('batteryLevel', '?')}  "
            f"信道利用率: {metrics.get('channelUtilization', '?')}%"
        )
        self.btn_mesh_connect.setVisible(False)
        self.btn_mesh_disconnect.setVisible(True)
        self.mesh_host_input.setEnabled(False)
        self.mesh_port_input.setEnabled(False)

    def set_mesh_disconnected(self):
        self.mesh_status.set_status("disconnected", "Mesh: 未连接")
        self.mesh_info_label.setText("未连接")
        self.btn_mesh_connect.setVisible(True)
        self.btn_mesh_disconnect.setVisible(False)
        self.mesh_host_input.setEnabled(True)
        self.mesh_port_input.setEnabled(True)
        self.nodes_table.setVisible(False)

    def set_mesh_connecting(self):
        self.mesh_status.set_status("connecting", "Mesh: 连接中...")

    def update_nodes_table(self, nodes: dict):
        """更新节点列表表格"""
        if not nodes:
            self.nodes_table.setVisible(False)
            return
        self.nodes_table.setVisible(True)
        self.nodes_table.setRowCount(len(nodes))
        from datetime import datetime
        for row, (num, node) in enumerate(nodes.items()):
            user = node.get("user", {})
            self.nodes_table.setItem(row, 0, QTableWidgetItem(user.get("longName", "?")))
            self.nodes_table.setItem(row, 1, QTableWidgetItem(user.get("id", f"!{num:08x}")))
            self.nodes_table.setItem(row, 2, QTableWidgetItem(str(user.get("hwModel", "?"))))
            snr = node.get("snr")
            self.nodes_table.setItem(row, 3, QTableWidgetItem(f"{snr} dB" if snr is not None else "-"))
            lh = node.get("lastHeard")
            ts_str = datetime.fromtimestamp(lh).strftime("%H:%M:%S") if lh else "-"
            self.nodes_table.setItem(row, 4, QTableWidgetItem(ts_str))

    # ─────────────────────────────────────────────
    #  日志
    # ─────────────────────────────────────────────

    def append_log(self, text: str):
        """追加日志文本"""
        from datetime import datetime
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_text.append(f"[{ts}] {text}")
        # 滚动到底部
        sb = self.log_text.verticalScrollBar()
        sb.setValue(sb.maximum())

    # ─────────────────────────────────────────────
    #  窗口事件
    # ─────────────────────────────────────────────

    def closeEvent(self, event: QCloseEvent):
        """关闭窗口时最小化到托盘"""
        event.ignore()
        self.hide()

    def show_and_raise(self):
        """显示并置顶窗口"""
        self.show()
        self.setWindowState(self.windowState() & ~Qt.WindowMinimized | Qt.WindowActive)
        self.raise_()
        self.activateWindow()
