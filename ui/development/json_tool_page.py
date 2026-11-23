import json
from typing import Any, Dict

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QSplitter,
    QFrame,
    QLabel,
    QPushButton,
    QComboBox,
    QPlainTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QMenu,
    QApplication,
    QHeaderView
)


def copy_to_clipboard(content):
    QApplication.clipboard().setText(content)


class DownArrowLabel(QLabel):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedSize(24, 28)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(QColor("#64748b"))
        pen.setWidthF(1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

        painter.setPen(pen)

        center_x = self.width() / 2
        center_y = self.height() / 2

        from PySide6.QtCore import QPointF

        painter.drawPolyline([
            QPointF(center_x - 4, center_y - 1),
            QPointF(center_x, center_y + 3),
            QPointF(center_x + 4, center_y - 1)
        ])

        painter.end()


class JsonToolPage(QWidget):

    def __init__(self):
        super().__init__()

        self.indent_arrow = None
        self.json_text = None
        self.msg_label = None
        self.indent_combo = None
        self.json_tree = None

        self._tree_node_data: Dict[QTreeWidgetItem, Dict[str, Any]] = {}

        self.setAutoFillBackground(False)

        self.setStyleSheet("""
            QWidget {
                background-color: transparent;
                color: #334155;
                font-family: "Microsoft YaHei";
            }

            QFrame#card {
                background-color: white;
                border: 1px solid #e8edf3;
                border-radius: 10px;
            }

            QPushButton {
                background-color: #ffffff;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 7px 12px;
                color: #475569;
            }

            QPushButton:hover {
                background-color: #eff6ff;
                border-color: #93c5fd;
                color: #2563eb;
            }

            QComboBox {
                background-color: white;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 5px 10px;
                padding-right: 24px;
                min-width: 55px;
                min-height: 20px;
            }

            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 24px;
                border: none;
                background: transparent;
            }

            QComboBox::down-arrow {
                image: none;
                width: 0px;
                height: 0px;
            }

            QPlainTextEdit {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 5px;
                padding: 8px;
                font-family: Consolas;
                font-size: 10pt;
                color: #334155;
            }

            QTreeWidget {
                background-color: white;
                border: 1px solid #e2e8f0;
                border-radius: 5px;
                outline: none;
            }

            QTreeWidget::item {
                padding: 4px;
            }

            QTreeWidget::item:selected {
                background-color: #e8f0fe;
                color: #2563eb;
            }
        """)

        self.setup_ui()
        self.fill_sample_json(show_msg=False)

    def setup_ui(self):

        # noinspection DuplicatedCode
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(12)

        # 顶部操作区域
        toolbar = QFrame()
        toolbar.setObjectName("card")

        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(12, 10, 12, 10)
        toolbar_layout.setSpacing(7)

        indent_label = QLabel("缩进")
        indent_label.setStyleSheet("""
            background: transparent;
            color: #334155;
            border: none;
        """)
        toolbar_layout.addWidget(indent_label)

        self.indent_combo = QComboBox()
        self.indent_combo.addItems(["2", "4"])

        # 下拉箭头覆盖层
        self.indent_arrow = DownArrowLabel(self.indent_combo)
        self.indent_arrow.move(
            self.indent_combo.width() - self.indent_arrow.width(),
            (self.indent_combo.height() - self.indent_arrow.height()) // 2
        )

        self.indent_combo.resizeEvent = self.combo_resize_event

        toolbar_layout.addWidget(self.indent_combo)

        buttons = [
            ("格式化美化", self.format_json),
            ("压缩单行", self.minify_json),
            ("校验语法", self.validate_json),
            ("刷新节点树", self.sync_json_tree),
            ("全部展开", self.expand_all_json_nodes),
            ("全部折叠", self.collapse_all_json_nodes),
            ("填入示例", self.fill_sample_json),
        ]

        for text, callback in buttons:
            button = QPushButton(text)
            button.clicked.connect(callback)
            toolbar_layout.addWidget(button)

        toolbar_layout.addStretch()

        copy_button = QPushButton("复制文本")
        copy_button.clicked.connect(self.copy_json_text)
        toolbar_layout.addWidget(copy_button)

        clear_button = QPushButton("清空")
        clear_button.clicked.connect(self.clear_json_text)
        toolbar_layout.addWidget(clear_button)

        main_layout.addWidget(toolbar)

        # 编辑器和节点树
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setStyleSheet("""
            QSplitter {
                background-color: transparent;
                border: none;
            }
        """)

        # JSON 编辑区
        editor_card = QFrame()
        editor_card.setObjectName("card")

        editor_layout = QVBoxLayout(editor_card)
        editor_layout.setContentsMargins(10, 10, 10, 10)

        editor_title = QLabel("JSON 文本区")
        editor_title.setStyleSheet("""
            font-weight: bold;
            background: transparent;
            border: none;
        """)
        editor_layout.addWidget(editor_title)

        self.json_text = QPlainTextEdit()
        self.json_text.setLineWrapMode(
            QPlainTextEdit.LineWrapMode.NoWrap
        )
        editor_layout.addWidget(self.json_text)

        # 节点树区域
        tree_card = QFrame()
        tree_card.setObjectName("card")

        tree_layout = QVBoxLayout(tree_card)
        tree_layout.setContentsMargins(10, 10, 10, 10)

        tree_title = QLabel(
            '节点树 <span style="color: #10b981;">双击或右键操作节点</span>'
        )
        tree_title.setTextFormat(Qt.TextFormat.RichText)
        tree_title.setStyleSheet("""
            font-weight: bold;
            background: transparent;
            border: none;
        """)
        tree_layout.addWidget(tree_title)

        self.json_tree = QTreeWidget()
        self.json_tree.setColumnCount(2)
        self.json_tree.setHeaderLabels(["键 / 索引", "类型与值"])

        self.json_tree.setTextElideMode(
            Qt.TextElideMode.ElideNone
        )

        self.json_tree.setWordWrap(False)

        self.json_tree.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.json_tree.setHorizontalScrollMode(
            QTreeWidget.ScrollMode.ScrollPerPixel
        )

        header = self.json_tree.header()

        header.setStretchLastSection(False)
        header.setMaximumSectionSize(10000)

        header.setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.ResizeToContents
        )

        header.setSectionResizeMode(
            1,
            QHeaderView.ResizeMode.ResizeToContents
        )

        header.setResizeContentsPrecision(-1)

        self.json_tree.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )

        self.json_tree.customContextMenuRequested.connect(
            self.show_tree_menu
        )

        self.json_tree.itemDoubleClicked.connect(
            self.on_tree_double_click
        )

        tree_layout.addWidget(self.json_tree)

        splitter.addWidget(editor_card)
        splitter.addWidget(tree_card)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)

        main_layout.addWidget(splitter, 1)

        # 状态提示
        self.msg_label = QLabel(
            "提示：输入或粘贴 JSON，右侧节点树支持逐级展开和折叠。"
        )

        self.msg_label.setAutoFillBackground(False)
        self.msg_label.setStyleSheet("""
            QLabel {
                background-color: transparent;
                color: #64748b;
                padding: 3px;
                border: none;
            }
        """)

        main_layout.addWidget(self.msg_label)

    def combo_resize_event(self, event):

        QComboBox.resizeEvent(self.indent_combo, event)

        self.indent_arrow.move(
            self.indent_combo.width() - self.indent_arrow.width(),
            (self.indent_combo.height() - self.indent_arrow.height()) // 2
        )

    def get_json_indent(self):

        try:
            return int(self.indent_combo.currentText())
        except ValueError:
            return 2

    def replace_json_editor(self, content):

        self.json_text.setPlainText(content)

    def format_json(self):

        raw = self.json_text.toPlainText().strip()

        if not raw:
            self.msg_label.setText("内容为空 🔴 请输入 JSON")
            return

        try:
            parsed = json.loads(raw)

            formatted = json.dumps(
                parsed,
                indent=self.get_json_indent(),
                ensure_ascii=False
            )

            self.replace_json_editor(formatted)
            self.populate_json_tree(parsed)

            self.msg_label.setText("JSON 格式化成功")

        except json.JSONDecodeError as exc:
            self.show_json_error(exc)

    def minify_json(self):

        raw = self.json_text.toPlainText().strip()

        if not raw:
            self.msg_label.setText("内容为空 🔴 请输入 JSON")
            return

        try:
            parsed = json.loads(raw)

            minified = json.dumps(
                parsed,
                separators=(",", ":"),
                ensure_ascii=False
            )

            self.replace_json_editor(minified)
            self.populate_json_tree(parsed)

            self.msg_label.setText(
                f"压缩成功 🟢 长度 {len(minified)} 字符"
            )

        except json.JSONDecodeError as exc:
            self.show_json_error(exc)

    def validate_json(self):

        raw = self.json_text.toPlainText().strip()

        if not raw:
            self.msg_label.setText("内容为空 🔴 请输入 JSON")
            return

        try:
            parsed = json.loads(raw)

            self.populate_json_tree(parsed)

            kind = type(parsed).__name__

            self.msg_label.setText(
                f"语法合法 🟢 根类型：{kind}）"
            )

        except json.JSONDecodeError as exc:
            self.show_json_error(exc)

    def show_json_error(self, exc):

        self.msg_label.setText(
            f"JSON 格式错误 🔴 第 {exc.lineno} 行 "
            f"第 {exc.colno} 列 - {exc.msg}"
        )

    def fill_sample_json(self, show_msg=True):

        sample = {
            "tool": "NetworkInfoApp",
            "version": "1.6",
            "public": {
                "ip": "203.0.113.45",
                "isp": "Example ISP",
                "tags": ["ipv4", "active"]
            },
            "checks": [
                {
                    "host": "223.5.5.5",
                    "ping_ms": 24.0,
                    "open_ports": [53]
                },
                {
                    "host": "www.baidu.com",
                    "ping_ms": 190.5,
                    "open_ports": [80, 443]
                }
            ],
            "active": True
        }

        formatted = json.dumps(
            sample,
            indent=self.get_json_indent(),
            ensure_ascii=False
        )

        self.replace_json_editor(formatted)
        self.populate_json_tree(sample)

        if show_msg:
            self.msg_label.setText(
                "已填入示例 JSON 并生成节点树"
            )

    def clear_json_text(self):

        self.json_text.clear()
        self.json_tree.clear()
        self._tree_node_data.clear()

        self.msg_label.setText(
            "已清空 JSON 内容与节点树"
        )

    def copy_json_text(self):

        content = self.json_text.toPlainText().strip()

        if not content:
            self.msg_label.setText("当前没有可复制的 JSON 内容")
            return

        copy_to_clipboard(content)

        self.msg_label.setText(
            "已复制当前 JSON 文本到剪贴板"
        )

    def sync_json_tree(self):

        raw = self.json_text.toPlainText().strip()

        if not raw:
            self.json_tree.clear()
            self._tree_node_data.clear()

            self.msg_label.setText(
                "JSON 为空 🔴 节点树已清空"
            )
            return

        try:
            parsed = json.loads(raw)

            self.populate_json_tree(parsed)

            self.msg_label.setText(
                "已同步节点树"
            )

        except json.JSONDecodeError as exc:
            self.show_json_error(exc)

    def populate_json_tree(self, data):

        self.json_tree.clear()
        self._tree_node_data.clear()

        self.insert_json_node(
            None,
            "root",
            data,
            "root",
            is_root=True
        )

        self.adjust_tree_columns()

    def adjust_tree_columns(self):

        if self.json_tree is None:
            return

        self.json_tree.resizeColumnToContents(0)
        self.json_tree.resizeColumnToContents(1)

    def insert_json_node(
            self,
            parent,
            label,
            value,
            path,
            is_root=False
    ):

        if isinstance(value, dict):

            summary = f"对象 🟠 {len(value)} 个键"

            item = QTreeWidgetItem(
                [label, summary]
            )

            item.setForeground(1, QColor("#f59e0b"))

            if parent is None:
                self.json_tree.addTopLevelItem(item)
            else:
                parent.addChild(item)

            self._tree_node_data[item] = {
                "value": value,
                "path": path
            }

            for key, child_value in value.items():
                child_path = (
                    f"{path}.{key}"
                    if not is_root
                    else str(key)
                )

                self.insert_json_node(
                    item,
                    str(key),
                    child_value,
                    child_path
                )

        elif isinstance(value, list):

            summary = f"数组 🔵 {len(value)} 项"

            item = QTreeWidgetItem(
                [label, summary]
            )

            item.setForeground(1, QColor("#3b82f6"))

            if parent is None:
                self.json_tree.addTopLevelItem(item)
            else:
                parent.addChild(item)

            self._tree_node_data[item] = {
                "value": value,
                "path": path
            }

            for index, child_value in enumerate(value):
                child_path = (
                    f"{path}[{index}]"
                    if not is_root
                    else f"[{index}]"
                )

                self.insert_json_node(
                    item,
                    f"[{index}]",
                    child_value,
                    child_path
                )

        else:

            if isinstance(value, str):
                display_value = f'"{value}"'

            elif value is None:
                display_value = "null"

            elif isinstance(value, bool):
                display_value = (
                    "true" if value else "false"
                )

            else:
                display_value = str(value)

            item = QTreeWidgetItem(
                [label, display_value]
            )

            if parent is None:
                self.json_tree.addTopLevelItem(item)
            else:
                parent.addChild(item)

            self._tree_node_data[item] = {
                "value": value,
                "path": path
            }

        if is_root:
            item.setExpanded(True)

    def set_subtree_open(self, item, open_flag):

        item.setExpanded(open_flag)

        for index in range(item.childCount()):
            self.set_subtree_open(
                item.child(index),
                open_flag
            )

    def expand_all_json_nodes(self):

        self.json_tree.expandAll()

        self.msg_label.setText(
            "已展开所有 JSON 节点"
        )

    def collapse_all_json_nodes(self):

        self.json_tree.collapseAll()

        self.msg_label.setText(
            "已折叠所有 JSON 节点"
        )

    def show_tree_menu(self, position):

        item = self.json_tree.itemAt(position)

        if item is None:
            return

        self.json_tree.setCurrentItem(item)

        menu = QMenu(self)

        expand_action = menu.addAction(
            "展开当前节点及子节点"
        )

        collapse_action = menu.addAction(
            "折叠当前节点及子节点"
        )

        menu.addSeparator()

        copy_json_action = menu.addAction(
            "复制当前节点 JSON"
        )

        copy_path_action = menu.addAction(
            "复制节点路径"
        )

        action = menu.exec(
            self.json_tree.viewport().mapToGlobal(position)
        )

        if action == expand_action:

            self.set_subtree_open(item, True)

        elif action == collapse_action:

            self.set_subtree_open(item, False)

        elif action == copy_json_action:

            self.copy_selected_node_json()

        elif action == copy_path_action:

            self.copy_selected_node_path()

    def on_tree_double_click(self, item):

        if item.childCount() > 0:

            item.setExpanded(
                not item.isExpanded()
            )

        else:

            self.copy_selected_node_json()

    def copy_selected_node_json(self):

        item = self.json_tree.currentItem()

        if item is None:
            return

        meta = self._tree_node_data.get(item)

        if meta is None:
            return

        content = json.dumps(
            meta["value"],
            indent=self.get_json_indent(),
            ensure_ascii=False
        )

        copy_to_clipboard(content)

        self.msg_label.setText(
            f"已复制节点 [{meta['path']}] 的 JSON"
        )

    def copy_selected_node_path(self):

        item = self.json_tree.currentItem()

        if item is None:
            return

        meta = self._tree_node_data.get(item)

        if meta is None:
            return

        copy_to_clipboard(meta["path"])

        self.msg_label.setText(
            f"已复制节点路径：{meta['path']}"
        )
