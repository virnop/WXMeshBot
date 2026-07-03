"""
MeshBot - 暗色主题 QSS 样式
"""

DARK_THEME = """
/* 全局 */
QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
}

QMainWindow {
    background-color: #1e1e2e;
}

/* 卡片容器 */
QFrame[class="card"] {
    background-color: #313244;
    border-radius: 12px;
    padding: 16px;
    border: 1px solid #45475a;
}

/* 输入框 */
QLineEdit {
    background-color: #45475a;
    border: 1px solid #585b70;
    border-radius: 8px;
    padding: 8px 12px;
    color: #cdd6f4;
    selection-background-color: #89b4fa;
}

QLineEdit:focus {
    border: 1px solid #89b4fa;
}

QLineEdit:disabled {
    background-color: #313244;
    color: #6c7086;
}

/* 按钮 */
QPushButton {
    background-color: #89b4fa;
    color: #1e1e2e;
    border: none;
    border-radius: 8px;
    padding: 8px 20px;
    font-weight: bold;
    min-height: 20px;
}

QPushButton:hover {
    background-color: #74c7ec;
}

QPushButton:pressed {
    background-color: #89dceb;
}

QPushButton:disabled {
    background-color: #45475a;
    color: #6c7086;
}

QPushButton[class="danger"] {
    background-color: #f38ba8;
}

QPushButton[class="danger"]:hover {
    background-color: #eba0ac;
}

QPushButton[class="success"] {
    background-color: #a6e3a1;
}

QPushButton[class="success"]:hover {
    background-color: #94e2d5;
}

/* 标签 */
QLabel {
    color: #cdd6f4;
    background: transparent;
}

QLabel[class="title"] {
    font-size: 18px;
    font-weight: bold;
    color: #cdd6f4;
}

QLabel[class="subtitle"] {
    font-size: 12px;
    color: #a6adc8;
}

QLabel[class="status"] {
    font-size: 12px;
    padding: 4px 8px;
    border-radius: 4px;
}

/* 日志区域 */
QTextEdit {
    background-color: #181825;
    border: 1px solid #313244;
    border-radius: 8px;
    padding: 8px;
    color: #a6adc8;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 12px;
}

/* 表格 */
QTableWidget {
    background-color: #181825;
    border: 1px solid #313244;
    border-radius: 8px;
    gridline-color: #313244;
    color: #cdd6f4;
}

QTableWidget::item {
    padding: 6px;
}

QTableWidget::item:selected {
    background-color: #45475a;
}

QHeaderView::section {
    background-color: #313244;
    color: #cdd6f4;
    padding: 8px;
    border: none;
    font-weight: bold;
}

/* 滚动条 */
QScrollBar:vertical {
    background: #181825;
    width: 8px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background: #45475a;
    border-radius: 4px;
    min-height: 20px;
}

QScrollBar::handle:vertical:hover {
    background: #585b70;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

/* 分组框 */
QGroupBox {
    border: 1px solid #45475a;
    border-radius: 8px;
    margin-top: 8px;
    padding-top: 16px;
    font-weight: bold;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 4px;
    color: #89b4fa;
}

/* 复选框 */
QCheckBox {
    spacing: 8px;
    background: transparent;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 2px solid #585b70;
    background-color: #45475a;
}

QCheckBox::indicator:checked {
    background-color: #89b4fa;
    border-color: #89b4fa;
}

/* 工具提示 */
QToolTip {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 4px;
    padding: 4px 8px;
}

/* 分割线 */
QFrame[class="separator"] {
    background-color: #45475a;
    max-height: 1px;
}
"""

# 状态指示灯颜色
STATUS_COLORS = {
    "connected": "#a6e3a1",    # 绿色
    "disconnected": "#f38ba8", # 红色
    "connecting": "#f9e2af",   # 黄色
    "unknown": "#6c7086",      # 灰色
}
