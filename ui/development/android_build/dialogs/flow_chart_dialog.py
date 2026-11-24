from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QDialog, QTextBrowser,
)


class AndroidBuildFlowDialog(QDialog):
    """Android 构建页面业务流程图"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Android 构建页面 - 流程图")
        self.resize(1000, 760)
        self.setMinimumSize(800, 600)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        title = QLabel("Android 构建页面业务流程")
        title.setStyleSheet("""
            QLabel {
                color: #1e293b;
                font-size: 17px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)
        layout.addWidget(title)

        description = QLabel(
            "页面初始化、配置文件管理、命令执行及日志状态处理"
        )
        description.setStyleSheet("""
            QLabel {
                color: #64748b;
                font-size: 11px;
                background: transparent;
                border: none;
            }
        """)
        layout.addWidget(description)

        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(False)
        self.browser.setStyleSheet("""
            QTextBrowser {
                background-color: #f8fafc;
                border: 1px solid #e2e8f0;
                border-radius: 7px;
                padding: 10px;
                color: #334155;
                font-family: "Microsoft YaHei";
                font-size: 12px;
            }
        """)
        self.browser.setHtml(self.build_html())
        layout.addWidget(self.browser, 1)

        button_layout = QHBoxLayout()
        button_layout.addStretch()

        close_button = QPushButton("关闭")
        close_button.setFixedSize(90, 34)
        close_button.setStyleSheet("""
            QPushButton {
                text-align: center;
                padding: 0px;
            }
        """)
        close_button.clicked.connect(self.accept)
        button_layout.addWidget(close_button)

        layout.addLayout(button_layout)

        self.setStyleSheet("""
            QDialog {
                background-color: #ffffff;
                font-family: "Microsoft YaHei";
            }

            QPushButton {
                background-color: #ffffff;
                border: 1px solid #dce3ec;
                border-radius: 5px;
                padding: 6px 12px;
                color: #475569;
            }

            QPushButton:hover {
                background-color: #eff6ff;
                border-color: #93c5fd;
                color: #2563eb;
            }
        """)

    @staticmethod
    def node(text, color="#eff6ff", border="#93c5fd"):
        return f"""
        <table width="100%" cellspacing="0" cellpadding="0">
            <tr>
                <td align="center" bgcolor="{color}"
                    style="
                        border: 1px solid {border};
                        border-radius: 6px;
                        padding: 10px 14px;
                        color: #334155;
                        font-size: 12px;
                    ">
                    {text}
                </td>
            </tr>
        </table>
        """

    @staticmethod
    def arrow(text=""):
        label = (
            f'<div style="color:#64748b;font-size:11px;">{text}</div>'
            if text else ""
        )
        return f"""
        <div align="center"
             style="color:#94a3b8;font-size:19px;">↓</div>
        {label}
        """

    @staticmethod
    def section_title(number, title):
        return f"""
        <table width="100%" cellspacing="0" cellpadding="0">
            <tr>
                <td bgcolor="#eaf2ff"
                    style="
                        padding:10px;
                        border-radius:5px;
                        color:#1d4ed8;
                        font-size:14px;
                        font-weight:bold;
                    ">
                    {number}. {title}
                </td>
            </tr>
        </table>
        """

    @staticmethod
    def branch(left_title, left_content, right_title, right_content):
        return f"""
        <table width="100%" cellspacing="10" cellpadding="8">
            <tr>
                <td width="50%" bgcolor="#f0fdf4"
                    style="
                        border:1px solid #bbf7d0;
                        border-radius:6px;
                    ">
                    <div align="center"
                         style="color:#15803d;font-weight:bold;">
                        {left_title}
                    </div>
                    <div align="center" style="color:#334155;">
                        {left_content}
                    </div>
                </td>
                <td width="50%" bgcolor="#fff7ed"
                    style="
                        border:1px solid #fed7aa;
                        border-radius:6px;
                    ">
                    <div align="center"
                         style="color:#c2410c;font-weight:bold;">
                        {right_title}
                    </div>
                    <div align="center" style="color:#334155;">
                        {right_content}
                    </div>
                </td>
            </tr>
        </table>
        """

    def build_html(self):
        html = """
        <html>
        <body style="
            font-family:'Microsoft YaHei';
            color:#334155;
            background-color:#f8fafc;
        ">
        """

        html += self.section_title("一", "打开页面时，会发生什么？")
        html += self.node("打开 Android 构建页面")
        html += self.arrow()
        html += self.node("程序自动查找配置文件")
        html += self.arrow()
        html += self.node("有没有已经保存的配置文件？", "#fefce8", "#fde68a")
        html += self.branch(
            "找到了",
            "直接读取这份配置<br/>页面显示已有的构建选项",
            "没有找到",
            "使用软件自带的默认配置<br/>并在电脑上保存一份"
        )
        html += self.arrow()
        html += self.node(
            "页面准备完成，可以选择构建任务或快捷指令",
            "#dcfce7", "#86efac"
        )
        html += """
        <div style="color:#64748b;font-size:11px;padding:8px;">
            简单来说：第一次打开时使用软件自带的配置；以后打开时，优先使用电脑上保存的配置。
        </div>
        <br/>
        """

        html += self.section_title("二", "配置文件怎么管理？")
        html += self.branch(
            "重新加载",
            "重新读取电脑上正在使用的外部配置文件<br/>让页面重新显示这份文件里的内容",
            "导入配置",
            "选择一份 JSON 文件<br/>用它替换电脑上正在使用的外部配置文件<br/>导入前会自动备份原文件"
        )
        html += self.branch(
            "导出默认配置",
            "把软件自带的初始配置复制出来<br/>保存到你指定的位置<br/>不会替换正在使用的配置",
            "添加、修改或删除选项",
            "直接调整当前页面里的构建任务或快捷指令<br/>修改结果会保存到电脑上的外部配置文件"
        )
        html += self.arrow("导入配置，或添加、修改、删除选项后")
        html += self.node(
            "实际使用的外部配置文件会更新：config/tasks.json",
            "#dcfce7", "#86efac"
        )
        html += """
        <div style="color:#64748b;font-size:11px;padding:8px;background:#f1f5f9;border-radius:5px;">
            <b>这里要区分两份配置：</b><br/>
            ① 软件自带的默认配置：相当于初始模板，供首次使用或导出时使用，不会被页面上的编辑操作修改。<br/>
            ② 电脑上的外部配置：软件平时真正读取和使用的配置。重新加载读取它；导入会替换它；添加、修改、删除也都会保存到它。<br/>
            ③ 导入前会先备份原来的外部配置，避免误操作后无法找回。
        </div>
        <br/>
        """

        html += self.section_title("三", "点击构建或快捷指令后，会发生什么？")
        html += self.node("选择一个构建任务、快捷指令，或输入自己的命令")
        html += self.arrow()
        html += self.node("软件先检查：是否有其他任务正在运行？项目文件夹是否正常？",
                          "#fefce8", "#fde68a")
        html += self.arrow()
        html += self.node("检查通过后，软件开始执行命令")
        html += self.arrow()
        html += self.node(
            "执行过程中，命令产生的信息会不断显示在下方日志区域",
            "#eaf2ff", "#93c5fd"
        )
        html += self.arrow()
        html += self.node("命令执行结束，软件查看执行结果", "#fefce8", "#fde68a")
        html += self.branch(
            "执行成功",
            "显示成功提示<br/>构建任务成功时，尝试打开 APK 输出目录",
            "执行失败",
            "显示失败信息<br/>可以根据日志检查原因"
        )
        html += self.arrow()
        html += self.node("任务结束，页面恢复，可以继续执行其他任务",
                          "#dcfce7", "#86efac")
        html += """
        <div style="color:#64748b;font-size:11px;padding:8px;">
            如果命令无法启动，软件也会显示相应的错误信息。
        </div>
        <br/>
        """

        html += self.section_title("四", "运行日志和清空日志")
        html += self.branch(
            "运行过程中",
            "软件自动显示命令输出<br/>也会记录成功或失败提示",
            "点击“清空日志”",
            "如果任务还在运行，会保留现有日志<br/>任务结束后可以再清空"
        )
        html += self.arrow()
        html += self.node("没有任务运行时，点击清空日志即可清除显示内容")
        html += "<br/>"

        html += self.section_title("五", "配置文件保存在哪里？")
        html += self.node(
            "软件自带的默认配置<br/>相当于一份初始模板",
            "#f1f5f9", "#cbd5e1"
        )
        html += self.arrow("第一次打开且电脑上还没有配置文件时")
        html += self.node(
            "电脑上的 config/tasks.json<br/>软件平时实际读取和修改的配置",
            "#dcfce7", "#86efac"
        )
        html += """
        <div style="
            color:#64748b;
            font-size:11px;
            padding:8px;
            background:#f1f5f9;
            border-radius:5px;
        ">
            如果已经打包成 EXE，配置文件会保存在 EXE 所在文件夹下的 config 目录中。
            修改配置时，修改的是这份外部文件，不是把内容写进 EXE。
        </div>
        </body>
        </html>
        """
        return html
