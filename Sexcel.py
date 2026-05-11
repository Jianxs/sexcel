# 导入必要的系统模块
import sys
import os
import traceback
import json
import re
import warnings
import subprocess
import logging
import shutil
from datetime import datetime
from collections import OrderedDict

# 导入第三方库
import pandas as pd
import duckdb
import sqlparse
import matplotlib
matplotlib.use('QtAgg')
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavigationToolbar
import numpy as np

# 导入PyQt6模块
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QPushButton, QLabel, QLineEdit, QTextEdit, QTreeWidget, QTreeWidgetItem,
    QFileDialog, QMessageBox, QDialog, QInputDialog,
    QProgressDialog, QSplitter, QTabWidget, QTableView, QToolBar, QStatusBar,
    QComboBox, QCheckBox, QMenu, QTableWidget, QTableWidgetItem,
    QRadioButton, QGroupBox, QFormLayout, QDialogButtonBox
)
from PyQt6.QtGui import QFont, QAction, QSyntaxHighlighter, QTextCharFormat, QIcon, QTextCursor, QStandardItemModel, QStandardItem, QColor, QKeySequence, QShortcut
from PyQt6.QtCore import Qt, QSize, QRegularExpression, QAbstractTableModel


# 配置日志
logger = logging.getLogger('sexcel')
logger.setLevel(logging.DEBUG)

# 文件日志
log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs')
os.makedirs(log_dir, exist_ok=True)
log_file = os.path.join(log_dir, f'sexcel_{datetime.now().strftime("%Y%m%d")}.log')
file_handler = logging.FileHandler(log_file, encoding='utf-8')
file_handler.setLevel(logging.DEBUG)
file_formatter = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
)
file_handler.setFormatter(file_formatter)

# 控制台日志
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)
console_formatter = logging.Formatter('%(levelname)s: %(message)s')
console_handler.setFormatter(console_formatter)

logger.addHandler(file_handler)
logger.addHandler(console_handler)


# PandasModel 类（之前缺失）
class PandasModel(QAbstractTableModel):
    """Pandas DataFrame 表格模型"""
    
    def __init__(self, data, parent=None):
        super().__init__(parent)
        self._data = data
    
    def rowCount(self, parent=None):
        return len(self._data)
    
    def columnCount(self, parent=None):
        return len(self._data.columns)
    
    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        
        if role == Qt.ItemDataRole.DisplayRole:
            value = self._data.iloc[index.row(), index.column()]
            if pd.isna(value):
                return ""
            return str(value)
        
        elif role == Qt.ItemDataRole.TextAlignmentRole:
            return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        
        return None
    
    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole:
            if orientation == Qt.Orientation.Horizontal:
                return str(self._data.columns[section])
            elif orientation == Qt.Orientation.Vertical:
                return str(section + 1)
        return None


# 可拖放的树形视图类
class DraggableTreeWidget(QTreeWidget):
    """可拖放的树形视图，支持方案和分组的拖放重排序"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragEnabled(True)  # 允许拖动
        self.setAcceptDrops(True)  # 允许接收拖放
        self.setDragDropMode(QTreeWidget.DragDropMode.InternalMove)  # 仅允许内部移动
        self.setDropIndicatorShown(True)  # 显示拖放指示器
        self.parent_window = parent
    
    def dropEvent(self, event):
        """重写拖放事件处理，保存拖放后的顺序"""
        # 调用父类方法处理拖放
        super().dropEvent(event)
        
        # 保存新的顺序
        if self.parent_window:
            self.parent_window.save_solutions_order()


# SQL语法高亮器
class SQLHighlighter(QSyntaxHighlighter):
    """SQL语法高亮器"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.highlighting_rules = []

        # SQL关键词高亮格式
        keyword_format = QTextCharFormat()
        keyword_format.setForeground(QColor(0, 0, 255))  # 蓝色
        keyword_format.setFontWeight(QFont.Weight.Bold)
        
        # SQL函数高亮格式
        function_format = QTextCharFormat()
        function_format.setForeground(QColor(170, 0, 170))  # 紫色
        
        # 字符串高亮格式
        string_format = QTextCharFormat()
        string_format.setForeground(QColor(170, 85, 0))  # 棕色
        
        # 数字高亮格式
        number_format = QTextCharFormat()
        number_format.setForeground(QColor(0, 170, 0))  # 绿色
        
        # 注释高亮格式
        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor(128, 128, 128))  # 灰色
        comment_format.setFontItalic(True)
        
        # SQL关键词列表
        keywords = [
            "SELECT", "FROM", "WHERE", "GROUP BY", "ORDER BY", "HAVING",
            "JOIN", "LEFT JOIN", "RIGHT JOIN", "INNER JOIN", "OUTER JOIN",
            "ON", "AND", "OR", "NOT", "IN", "BETWEEN", "LIKE", "IS", "NULL",
            "AS", "UNION", "ALL", "CASE", "WHEN", "THEN", "ELSE", "END",
            "INSERT", "INTO", "VALUES", "UPDATE", "SET", "DELETE", "CREATE",
            "TABLE", "DROP", "ALTER", "ADD", "COLUMN", "DISTINCT", "TOP",
            "LIMIT", "OFFSET", "WITH"
        ]
        
        # SQL函数列表
        functions = [
            "COUNT", "SUM", "AVG", "MIN", "MAX", "COALESCE", "IFNULL",
            "CAST", "CONVERT", "SUBSTRING", "CONCAT", "TRIM", "UPPER", "LOWER",
            "DATEPART", "YEAR", "MONTH", "DAY", "GETDATE", "NOW", "ROUND",
            "EXTRACT", "DATE_TRUNC", "TO_CHAR", "TO_DATE", "STRFTIME",
            "ROW_NUMBER", "RANK", "DENSE_RANK", "NTILE", "LAG", "LEAD",
            "FIRST_VALUE", "LAST_VALUE", "NTH_VALUE", "OVER", "PARTITION BY"
        ]
        
        # 添加关键词规则
        for word in keywords:
            pattern = QRegularExpression("\\b" + word + "\\b", QRegularExpression.PatternOption.CaseInsensitiveOption)
            self.highlighting_rules.append((pattern, keyword_format))
        
        # 添加函数规则
        for func in functions:
            pattern = QRegularExpression("\\b" + func + "\\s*\\(", QRegularExpression.PatternOption.CaseInsensitiveOption)
            self.highlighting_rules.append((pattern, function_format))
        
        # 添加字符串规则 (单引号和双引号)
        self.highlighting_rules.append((QRegularExpression("'[^']*'"), string_format))
        self.highlighting_rules.append((QRegularExpression('"[^"]*"'), string_format))
        
        # 添加数字规则
        self.highlighting_rules.append((QRegularExpression("\\b\\d+\\b"), number_format))
        
        # 添加注释规则 (单行注释 --)
        self.highlighting_rules.append((QRegularExpression("--[^\n]*"), comment_format))
    
    def highlightBlock(self, text):
        """实现高亮逻辑"""
        for pattern, format in self.highlighting_rules:
            match_iterator = pattern.globalMatch(text)
            while match_iterator.hasNext():
                match = match_iterator.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), format)


# 现代化配色主题类
class ModernColorTheme:
    """统一的现代化配色方案"""
    
    # 主色调 - 基于GitHub和现代设计系统
    PRIMARY = "#0969da"          # 主蓝色
    PRIMARY_HOVER = "#0860ca"    # 主蓝色悬停
    PRIMARY_ACTIVE = "#0757ba"   # 主蓝色激活
    PRIMARY_LIGHT = "#e7f3ff"    # 主蓝色浅色
    
    # 中性色调
    BACKGROUND = "#ffffff"       # 主背景
    SURFACE = "#f6f8fa"         # 表面背景
    SURFACE_HOVER = "#f3f4f6"    # 表面悬停
    SURFACE_ACTIVE = "#e9ecef"   # 表面激活
    
    # 边框颜色
    BORDER = "#d0d7de"          # 主边框
    BORDER_LIGHT = "#d1d9e0"     # 浅边框
    BORDER_MUTED = "rgba(27, 31, 36, 0.15)"  # 柔和边框
    
    # 文本颜色
    TEXT_PRIMARY = "#24292f"     # 主文本
    TEXT_SECONDARY = "#656d76"   # 次要文本
    TEXT_MUTED = "#8c959f"       # 柔和文本
    TEXT_PLACEHOLDER = "#a8b3c1" # 占位符文本
    
    # 状态颜色
    SUCCESS = "#1a7f37"         # 成功绿色
    SUCCESS_LIGHT = "#dcffe4"    # 成功浅绿
    WARNING = "#bf8700"         # 警告橙色
    WARNING_LIGHT = "#fff8c5"    # 警告浅橙
    ERROR = "#cf222e"           # 错误红色
    ERROR_LIGHT = "#ffebe9"      # 错误浅红
    INFO = "#0969da"            # 信息蓝色
    INFO_LIGHT = "#ddf4ff"       # 信息浅蓝
    
    # 渐变色
    GRADIENT_BUTTON = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #f6f8fa, stop:1 #eaeef2)"
    GRADIENT_BUTTON_HOVER = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #f3f4f6, stop:1 #e1e7ea)"
    GRADIENT_BUTTON_ACTIVE = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #e9ecef, stop:1 #d5dae0)"
    GRADIENT_PRIMARY = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0969da, stop:1 #0860ca)"
    GRADIENT_PRIMARY_HOVER = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0860ca, stop:1 #0757ba)"
    
    @classmethod
    def get_status_color(cls, status_type):
        """根据状态类型获取对应颜色"""
        colors = {
            'success': cls.SUCCESS,
            'error': cls.ERROR,
            'warning': cls.WARNING,
            'info': cls.INFO,
            'normal': cls.TEXT_SECONDARY
        }
        return colors.get(status_type, cls.TEXT_SECONDARY)


# 主窗口类
class Sexcel(QMainWindow):
    """主窗口类"""
    
    def __init__(self):
        """初始化主窗口和所有UI组件"""
         
        # 设置环境变量禁用IMK相关警告(主要针对macOS)
        os.environ['DISABLE_IMK'] = '1'
         
        # 调用父类初始化方法
        super().__init__()
        
        # 设置应用程序字体 - 使用现代美观的字体
        self.setup_fonts()
         
        # 设置窗口标题和最小尺寸
        self.setWindowTitle("Sexcel - 梦想放飞自我")
        self.setMinimumSize(1000, 700)  # 增加默认窗口大小
         
        # 初始化成员变量
        self.tables = {}  # 存储表格信息的字典
        self.table_count = 0  # 已加载的表格数量
        self.conn = duckdb.connect()  # 创建DuckDB连接
        self.current_solution = None  # 当前加载的方案
        self.result_data = None  # 存储最近一次查询结果
        # 新增：数据文件缓存机制，避免重复读取大文件
        self._df_cache = {}  # file_path -> {'mtime': float, 'df': DataFrame}
        # 新增：结果显示最大行数配置
        self.max_display_rows = 10000
        
        # 设置solutions.json的保存路径
        try:
            # 首选:获取当前脚本所在目录
            self.solutions_dir = os.path.dirname(os.path.abspath(__file__))
        except:
            try:
                # 备选1:获取当前工作目录
                self.solutions_dir = os.getcwd()
            except:
                # 备选2:使用用户主目录
                self.solutions_dir = os.path.expanduser('~')
         
        # 构建完整的方案文件路径
        self.solutions_file = os.path.join(self.solutions_dir, "solutions.json")
        print(f"方案文件将保存到: {self.solutions_file}")  # 输出调试信息

        # 创建增强版多区域状态栏
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)
        
        # 创建状态栏左侧区域（主要消息区）
        self.status_left_widget = QWidget()
        self.status_left_layout = QHBoxLayout(self.status_left_widget)
        self.status_left_layout.setContentsMargins(0, 0, 0, 0)
        self.status_left_layout.setSpacing(5)
        
        # 创建状态栏中间区域（进度和操作区）
        self.status_middle_widget = QWidget()
        self.status_middle_layout = QHBoxLayout(self.status_middle_widget)
        self.status_middle_layout.setContentsMargins(0, 0, 0, 0)
        self.status_middle_layout.setSpacing(5)
        
        # 创建状态栏右侧区域（信息和指标区）
        self.status_right_widget = QWidget()
        self.status_right_layout = QHBoxLayout(self.status_right_widget)
        self.status_right_layout.setContentsMargins(0, 0, 0, 0)
        self.status_right_layout.setSpacing(5)
        
        # 创建状态栏永久组件
        self.status_icon_label = QLabel()
        self.status_icon_label.setFixedWidth(24)
        self.status_message_label = QLabel("就绪")
        self.status_message_label.setMinimumWidth(200)
        
        # 创建进度条组件
        from PyQt6.QtWidgets import QProgressBar
        from PyQt6.QtCore import QTimer, QPropertyAnimation, QEasingCurve
        self.status_progress_bar = QProgressBar()
        self.status_progress_bar.setFixedWidth(180)  # 增加宽度
        self.status_progress_bar.setFixedHeight(18)  # 增加高度
        self.status_progress_bar.setTextVisible(True)
        self.status_progress_bar.setFormat("%p%")
        self.status_progress_bar.setVisible(False)  # 默认隐藏
        self.status_progress_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #d0d0d0;
                border-radius: 5px;
                background-color: #f8f8f8;
                text-align: center;
                font-size: 9pt;
                font-weight: bold;
                color: #333333;
            }
            QProgressBar::chunk {
                background-color: #4CAF50;
                border-radius: 4px;
                margin: 0.5px;
                background-image: linear-gradient(to bottom, #4CAF50, #3d9c40);
            }
        """)
        
        # 创建定时器用于自动清除状态消息
        self.status_timer = QTimer()
        
        # 创建右侧信息显示
        self.status_info_label = QLabel()
        self.status_info_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.status_info_label.setStyleSheet("color: #007bff; font-size: 9pt;")
        
        # 创建状态栏时间标签
        self.status_time_label = QLabel()
        self.status_time_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.status_time_label.setStyleSheet("color: #007bff; font-size: 9pt;")
        
        # 创建状态栏指标标签
        self.status_metrics_label = QLabel()
        self.status_metrics_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.status_metrics_label.setStyleSheet("color: #007bff; font-size: 9pt; font-weight: bold;")
        
        # 添加组件到左侧区域
        self.status_left_layout.addWidget(self.status_icon_label)
        self.status_left_layout.addWidget(self.status_message_label)
        
        # 添加组件到中间区域
        self.status_middle_layout.addWidget(self.status_progress_bar)
        
        # 添加组件到右侧区域
        self.status_right_layout.addWidget(self.status_metrics_label)
        self.status_right_layout.addWidget(self.status_time_label)
        self.status_right_layout.addWidget(self.status_info_label)
        
        # 添加区域到状态栏
        self.statusBar.addWidget(self.status_left_widget)
        self.statusBar.addWidget(self.status_middle_widget)
        self.statusBar.addPermanentWidget(self.status_right_widget, 1)  # 1表示拉伸因子
        
        # 初始化状态
        self.update_status("就绪", "normal")
        
        # 创建工具栏
        self.toolbar = QToolBar("主工具栏")
        self.toolbar.setIconSize(QSize(24, 24))
        self.addToolBar(self.toolbar)
        
        # 添加工具栏按钮
        self.action_add_file = QAction("添加文件", self)
        self.action_add_file.setStatusTip("添加CSV或Excel文件作为数据源")
        self.toolbar.addAction(self.action_add_file)
        
        self.action_execute = QAction("执行查询", self)
        self.action_execute.setStatusTip("执行当前SQL查询")
        self.toolbar.addAction(self.action_execute)
        
        self.action_format = QAction("格式化SQL", self)
        self.action_format.setStatusTip("格式化SQL语句")
        self.toolbar.addAction(self.action_format)
        
        self.action_save = QAction("保存方案", self)
        self.action_save.setStatusTip("保存当前查询方案")
        self.toolbar.addAction(self.action_save)
        
        self.action_visualize = QAction("可视化数据", self)
        self.action_visualize.setStatusTip("可视化查询结果")
        self.toolbar.addAction(self.action_visualize)
        
        # 主题切换动作
        
        # 创建主窗口部件和布局
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        
        # 创建水平分割器
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # 创建左侧方案列表区域
        solutions_section = QWidget()
        solutions_layout = QVBoxLayout(solutions_section)
        solutions_layout.setContentsMargins(5, 5, 5, 5)  # 设置边距
        solutions_layout.setSpacing(5)  # 设置组件间距
        
        # 创建方案树形视图
        self.solutions_tree = DraggableTreeWidget(self)
        self.solutions_tree.setHeaderLabels(["查询方案"])
        self.solutions_tree.setMinimumWidth(180)  # 调整最小宽度
        self.solutions_tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)  # 启用自定义右键菜单
        self.solutions_tree.customContextMenuRequested.connect(self.show_solutions_context_menu)  # 连接右键菜单信号
        self.solutions_tree.setIndentation(10)  # 设置缩进为10像素
        
        # 启用拖放功能
        self.solutions_tree.setDragEnabled(True)  # 允许拖动
        self.solutions_tree.setAcceptDrops(True)  # 允许接收拖放
        self.solutions_tree.setDragDropMode(QTreeWidget.DragDropMode.InternalMove)  # 仅允许内部移动
        self.solutions_tree.setDropIndicatorShown(True)  # 显示拖放指示器
        self.solutions_tree.itemChanged.connect(self.on_item_changed)  # 连接项目变更信号
        
        # 设置树形视图样式
        self.solutions_tree.setStyleSheet("""
            QTreeWidget {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 6px;
                padding: 8px;
            }
            QTreeWidget::item {
                height: 32px;
                padding: 4px 8px;
                border-radius: 4px;
                margin: 2px 0;
                color: #333333;
            }
            QTreeWidget::item:hover {
                background-color: #f5f5f5;
                border: 1px solid #e0e0e0;
            }
            QTreeWidget::item:selected {
                background-color: #e3f2fd;
                color: #1976d2;
                border: 1px solid #90caf9;
                font-weight: bold;
            }
            QTreeWidget::branch {
                background: transparent;
                padding-left: 5px;
            }
            QTreeWidget::branch:has-children:!has-siblings:closed,
            QTreeWidget::branch:closed:has-children:has-siblings {
                image: url(none.png);
                padding-top: 2px;
            }
            QTreeWidget::branch:open:has-children:!has-siblings,
            QTreeWidget::branch:open:has-children:has-siblings {
                image: url(none.png);
                padding-top: 2px;
            }
        """)

        
        solutions_layout.addWidget(self.solutions_tree)
        
        # 创建右侧主要内容区域
        content_section = QWidget()
        content_layout = QVBoxLayout(content_section)
        content_layout.setContentsMargins(5, 5, 5, 5)  # 设置边距
        content_layout.setSpacing(10)  # 设置组件间距
        
        # 创建垂直分割器，用于分隔上部数据源区域和下部查询区域
        content_splitter = QSplitter(Qt.Orientation.Vertical)
        
        # 创建上部数据源区域
        upper_section = QWidget()
        upper_layout = QVBoxLayout(upper_section)
        upper_layout.setContentsMargins(0, 0, 0, 0)  # 减少边距
        
        # 创建文件选择区域
        file_section = QWidget()
        file_layout = QVBoxLayout(file_section)
        file_layout.setContentsMargins(10, 10, 10, 10)  # 增加内边距
        file_section.setStyleSheet("QWidget { background-color: #f8f9fa; border: 1px solid #dee2e6; border-radius: 4px; }")
         
        # 创建顶部按钮区域
        button_layout = QHBoxLayout()
        self.label1 = QLabel("数据源")
        self.label1.setFont(QFont(QApplication.font().family(), 11, QFont.Weight.Bold))
        self.label1.setStyleSheet("QLabel { color: #2c3e50; padding: 5px; border-bottom: 2px solid #e74c3c; }")
         
        self.btn_add = QPushButton("添加")
        self.btn_delete = QPushButton("删除")
        self.btn_search = QPushButton("搜索")
         
        # 将按钮添加到布局中
        button_layout.addWidget(self.label1)
        button_layout.addStretch()  # 添加弹性空间
        button_layout.addWidget(self.btn_add)
        button_layout.addWidget(self.btn_delete)
        button_layout.addWidget(self.btn_search)
        
        # 过滤输入框
        filter_row = QHBoxLayout()
        self.table_filter_input = QLineEdit()
        self.table_filter_input.setPlaceholderText("过滤数据源（支持别名/文件名/路径）…")
        self.table_filter_input.setClearButtonEnabled(True)
        filter_row.addWidget(QLabel("过滤:"))
        filter_row.addWidget(self.table_filter_input)
        
        # 创建文件列表树形视图
        self.table_tree = QTreeWidget()
        self.table_tree.setHeaderLabels(["别名", "文件名", "文件路径", "表结构（双击查看详情）"])  # 设置列表头
        # 设置各列的宽度
        self.table_tree.setColumnWidth(0, 80)   # 别名列
        self.table_tree.setColumnWidth(1, 150)  # 文件名列
        self.table_tree.setColumnWidth(2, 300)  # 文件路径列
        self.table_tree.setColumnWidth(3, 250)  # 表结构列
        
        # 设置列对齐方式为居中
        for i in range(4):
            self.table_tree.headerItem().setTextAlignment(i, Qt.AlignmentFlag.AlignCenter)
        
        # 为树形视图添加双击事件处理
        self.table_tree.itemDoubleClicked.connect(self.show_structure_detail)
         
        # 将按钮区域和树形视图添加到文件选择区域的布局中
        file_layout.addLayout(button_layout)
        file_layout.addLayout(filter_row)
        file_layout.addWidget(self.table_tree)
        
        # 将文件选择区域添加到上部区域
        upper_layout.addWidget(file_section)
        
        # 创建下部查询和结果区域
        lower_section = QWidget()
        lower_layout = QVBoxLayout(lower_section)
        lower_layout.setContentsMargins(0, 0, 0, 0)  # 减少边距
        
        # 创建标签页控件，用于切换SQL编辑和结果查看
        self.tab_widget = QTabWidget()
        
        # 创建SQL查询标签页
        query_tab = QWidget()
        query_layout = QVBoxLayout(query_tab)
        query_layout.setContentsMargins(10, 10, 10, 10)  # 增加内边距
        query_tab.setStyleSheet("QWidget { background-color: #f8f9fa; border: 1px solid #dee2e6; border-radius: 4px; }")
         
        # 创建SQL查询区域的顶部布局
        query_header = QHBoxLayout()
        self.label3 = QLabel("编写SQL")
        self.label3.setFont(QFont(QApplication.font().family(), 11, QFont.Weight.Bold))
        self.label3.setStyleSheet("QLabel { color: #2c3e50; padding: 5px; border-bottom: 2px solid #2ecc71; }")
        self.btn_sqlparse = QPushButton("格式化")
        query_header.addWidget(self.label3)
        query_header.addStretch()  # 添加弹性空间
        query_header.addWidget(self.btn_sqlparse)
         
        # 创建SQL编辑框
        self.txt_query = QTextEdit()
        self.txt_query.setFont(self.code_font)
        self.txt_query.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)  # 禁用自动换行
        self.txt_query.setStyleSheet("QTextEdit { background-color: #ffffff; border: 1px solid #ced4da; border-radius: 4px; padding: 8px; }")
        
        # 创建SQL语法高亮器
        self.sql_highlighter = SQLHighlighter(self.txt_query.document())
         
        # 将各个部件添加到SQL查询区域的布局中
        query_layout.addLayout(query_header)
        query_layout.addWidget(self.txt_query)
        
        # 创建结果标签页
        result_tab = QWidget()
        result_layout = QVBoxLayout(result_tab)
        result_layout.setContentsMargins(5, 5, 5, 5)  # 设置边距
        
        # 创建结果表格视图
        self.result_view = QTableView()
        result_layout.addWidget(self.result_view)
        
        # 创建结果操作按钮区域
        result_buttons = QHBoxLayout()
        self.btn_export = QPushButton("导出到Excel")
        self.btn_export.setEnabled(False)  # 初始禁用
        self.btn_visualize = QPushButton("可视化数据")
        self.btn_visualize.setEnabled(False)  # 初始禁用
        result_buttons.addStretch()
        result_buttons.addWidget(self.btn_export)
        result_buttons.addWidget(self.btn_visualize)
        result_layout.addLayout(result_buttons)
        
        # 添加标签页
        self.tab_widget.addTab(query_tab, "SQL查询")
        self.tab_widget.addTab(result_tab, "查询结果")
        
        # 将标签页添加到下部区域
        lower_layout.addWidget(self.tab_widget)
        
        # 创建底部按钮区域
        bottom_layout = QHBoxLayout()
        self.btn_execute = QPushButton("执行查询")
        self.btn_save_solution = QPushButton("保存方案")
         
        # 将按钮添加到底部布局中
        bottom_layout.addWidget(self.btn_execute)
        bottom_layout.addWidget(self.btn_save_solution)
        
        # 将底部按钮区域添加到下部区域
        lower_layout.addLayout(bottom_layout)
        
        # 将上部和下部区域添加到垂直分割器
        content_splitter.addWidget(upper_section)
        content_splitter.addWidget(lower_section)
        content_splitter.setStretchFactor(0, 1)  # 上部区域拉伸因子
        content_splitter.setStretchFactor(1, 2)  # 下部区域拉伸因子
        
        # 将垂直分割器添加到右侧内容布局
        content_layout.addWidget(content_splitter)
        
        # 将左侧方案列表和右侧内容区域添加到主分割器
        self.main_splitter.addWidget(solutions_section)
        self.main_splitter.addWidget(content_section)
        self.main_splitter.setStretchFactor(0, 1)  # 左侧区域拉伸因子
        self.main_splitter.setStretchFactor(1, 4)  # 右侧区域拉伸因子
        
        # 将主分割器添加到主布局
        main_layout.addWidget(self.main_splitter)
        
        # 初始化表结构对话框属性
        self.structure_dialog = None
         
        # 连接所有信号和槽
        self.connectSignals()
        
        # 设置按钮样式
        self.setup_button_styles()

        # 应用现代化样式（全局控件、分割器、工具栏、树/表格细节）
        self.apply_modern_styles()
        
        # 加载方案列表
        self.load_solution_list()
        
    
    def connectSignals(self):
        """连接所有信号和槽"""
        # 连接按钮点击事件
        self.btn_add.clicked.connect(self.add_file)
        self.btn_delete.clicked.connect(self.delete_file)

        self.btn_sqlparse.clicked.connect(self.format_sql)
        self.btn_execute.clicked.connect(self.execute_query)
        self.btn_save_solution.clicked.connect(self.save_solution)
        self.btn_export.clicked.connect(self.export_results)  # 新增导出按钮事件
        self.btn_search.clicked.connect(self.search_file)
        self.btn_visualize.clicked.connect(self.visualize_data)
        
        # 连接过滤输入框
        self.table_filter_input.textChanged.connect(self.filter_table_tree)
        
        # 连接工具栏动作
        self.action_add_file.triggered.connect(self.add_file)
        self.action_execute.triggered.connect(self.execute_query)
        self.action_format.triggered.connect(self.format_sql)
        self.action_save.triggered.connect(self.save_solution)
        self.action_visualize.triggered.connect(self.visualize_data)
        
        # 连接树形视图双击事件
        self.solutions_tree.itemDoubleClicked.connect(self.on_solution_double_clicked)
            
    def execute_query(self):
        """执行SQL查询"""
        try:
            # 获取SQL查询语句
            sql_query = self.txt_query.toPlainText().strip()
            if not sql_query:
                QMessageBox.warning(None, "⚠️ 输入提示", "请先输入要执行的SQL查询语句。\n\n点击确定后可以在查询编辑框中输入SQL语句。")
                return
            
            # 检查是否有表格
            if not self.tables:
                QMessageBox.warning(None, "⚠️ 数据源缺失", "请先添加数据源（Excel或CSV文件）。\n\n您可以点击工具栏的'添加文件'按钮来导入数据文件。")
                return
            
            # 更新状态栏 - 显示忙碌状态
            start_time = datetime.now()
            self.update_status("正在执行查询，请稍候...", "busy", "准备执行...")
            
            # 使用持久DuckDB连接
            conn = self.conn
            
            # 注册所有表格（使用缓存避免重复读取）
            for alias, file_path in self.tables.items():
                # 检查文件是否存在
                if not os.path.exists(file_path):
                    QMessageBox.warning(
                        None,
                        "⚠️ 文件缺失",
                        f"无法找到数据文件：{file_path}\n\n该表格将被跳过，请检查文件是否存在或已被移动。"
                    )
                    continue
                
                try:
                    mtime = os.path.getmtime(file_path)
                    cached = self._df_cache.get(file_path)
                    if cached and cached.get("mtime") == mtime:
                        df = cached["df"]
                    else:
                        df = self.read_data_file(file_path)
                        self._df_cache[file_path] = {"mtime": mtime, "df": df}
                    # 注册表格（同名将覆盖）
                    conn.register(alias, df)
                except Exception as e:
                    QMessageBox.warning(
                        None,
                        "警告",
                        f"读取文件 {file_path} 失败:\n{str(e)}\n该表格将被跳过。"
                    )
                    continue
            
            # 执行查询
            try:
                result_df = conn.execute(sql_query).fetchdf()
                
                # 计算查询执行时间
                end_time = datetime.now()
                execution_time = (end_time - start_time).total_seconds()
                
                # 保存完整结果到类变量（用于导出/可视化）
                self.result_df = result_df
                
                # 结果显示：对表格视图进行行数截断，避免UI卡顿
                total_rows = len(result_df)
                shown_rows = min(total_rows, self.max_display_rows)
                model_df = result_df.head(self.max_display_rows) if total_rows > self.max_display_rows else result_df
                self.display_results(model_df)
                
                # 构造状态信息
                if total_rows > self.max_display_rows:
                    info_text = f"已截断显示至 {self.max_display_rows} 行"
                else:
                    info_text = "全部显示"
                
                # 更新状态栏 - 显示成功状态与耗时（使用 execution_time 参数渲染时间标签）
                self.update_status(
                    f"查询成功完成！共返回 {total_rows} 行数据",
                    "success",
                    info_text,
                    auto_clear=True,
                    clear_after=5000,
                    execution_time=execution_time
                )
                
                # 同步状态栏指标（显示/总行、列数）
                try:
                    self.status_metrics_label.setText(f"行: {shown_rows}/{total_rows} 列: {model_df.shape[1]}")
                    self.status_metrics_label.setVisible(True)
                except Exception:
                    pass
                
                # 启用导出和可视化按钮
                self.btn_export.setEnabled(True)
                self.btn_visualize.setEnabled(True)
                
            except Exception as e:
                QMessageBox.critical(
                    None,
                    "❌ 查询错误",
                    f"执行SQL查询时出错：\n\n{str(e)}\n\n请检查SQL语法是否正确。"
                )
                # 更新状态栏 - 显示错误状态，添加自动消失
                self.update_status("查询执行失败，请修正错误后重试", "error", "SQL语法错误", auto_clear=True, clear_after=8000)
            
        except Exception as e:
            QMessageBox.critical(None, "❌ 系统错误", f"执行查询时发生系统错误：\n\n{str(e)}\n\n请检查系统环境或联系技术支持。")
            # 更新状态栏 - 显示错误状态，添加自动消失
            self.update_status("发生系统错误，请检查日志获取详细信息", "error", "系统异常", auto_clear=True, clear_after=8000)

    def visualize_data(self):
        """可视化查询结果"""
        try:
            # 检查是否有查询结果
            if not hasattr(self, 'result_df') or self.result_df is None or len(self.result_df) == 0:
                QMessageBox.warning(None, "警告", "没有可视化的数据，请先执行查询。")
                return
            
            # 配置matplotlib中文字体支持
            plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
            plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题
            
            # 创建可视化对话框
            dialog = QDialog(self)
            dialog.setWindowTitle("数据可视化")
            dialog.setMinimumSize(800, 600)
            
            # 创建布局
            layout = QVBoxLayout(dialog)
            
            # 创建选项区域
            options_group = QGroupBox("图表选项")
            options_layout = QFormLayout(options_group)
            
            # 图表类型选择
            chart_type_combo = QComboBox()
            chart_type_combo.addItems(["柱状图", "折线图", "饼图", "散点图", "箱线图"])
            options_layout.addRow("图表类型:", chart_type_combo)
            
            # X轴选择
            x_axis_combo = QComboBox()
            x_axis_combo.addItems(self.result_df.columns.tolist())
            options_layout.addRow("X轴 (类别):", x_axis_combo)
            
            # Y轴选择
            y_axis_combo = QComboBox()
            y_axis_combo.addItems(self.result_df.columns.tolist())
            if len(self.result_df.columns) > 1:
                y_axis_combo.setCurrentIndex(1)  # 默认选择第二列
            options_layout.addRow("Y轴 (数值):", y_axis_combo)
            
            # 标题输入
            title_input = QLineEdit("查询结果可视化")
            options_layout.addRow("图表标题:", title_input)
            
            # 添加选项区域到主布局
            layout.addWidget(options_group)
            
            # 创建图表区域
            chart_widget = QWidget()
            chart_layout = QVBoxLayout(chart_widget)
            
            # 创建matplotlib图形
            figure = Figure(figsize=(8, 6), dpi=100)
            canvas = FigureCanvas(figure)
            chart_layout.addWidget(canvas)
            
            # 添加图表区域到主布局
            layout.addWidget(chart_widget)
            
            # 创建按钮区域
            button_layout = QHBoxLayout()
            generate_btn = QPushButton("生成图表")
            save_btn = QPushButton("保存图表")
            close_btn = QPushButton("关闭")
            
            button_layout.addWidget(generate_btn)
            button_layout.addWidget(save_btn)
            button_layout.addWidget(close_btn)
            
            layout.addLayout(button_layout)
            
            # 禁用保存按钮，直到生成图表
            save_btn.setEnabled(False)
            
            # 定义生成图表的函数
            def generate_chart():
                try:
                    # 清除之前的图表
                    figure.clear()
                    
                    # 获取用户选择
                    chart_type = chart_type_combo.currentText()
                    x_column = x_axis_combo.currentText()
                    y_column = y_axis_combo.currentText()
                    title = title_input.text()
                    
                    # 获取数据
                    df = self.result_df
                    
                    # 创建子图
                    ax = figure.add_subplot(111)
                    
                    # 根据图表类型绘制
                    if chart_type == "柱状图":
                        df.plot(kind='bar', x=x_column, y=y_column, ax=ax, legend=True)
                    elif chart_type == "折线图":
                        df.plot(kind='line', x=x_column, y=y_column, ax=ax, legend=True)
                    elif chart_type == "饼图":
                        # 饼图只需要一列数据
                        if len(df) > 10:  # 如果数据太多，只取前10个
                            pie_data = df.head(10)
                            title += " (仅显示前10项)"
                        else:
                            pie_data = df
                        pie_data.plot(kind='pie', y=y_column, labels=pie_data[x_column], ax=ax, autopct='%1.1f%%')
                    elif chart_type == "散点图":
                        df.plot(kind='scatter', x=x_column, y=y_column, ax=ax)
                    elif chart_type == "箱线图":
                        df.boxplot(column=[y_column], by=x_column, ax=ax)
                    
                    # 设置标题和标签
                    ax.set_title(title, fontsize=12, pad=10)
                    if chart_type != "饼图":
                        ax.set_xlabel(x_column, fontsize=10)
                        ax.set_ylabel(y_column, fontsize=10)
                    
                    # 设置刻度标签字体大小
                    ax.tick_params(axis='both', labelsize=9)
                    
                    # 如果是柱状图或折线图，旋转x轴标签以防止重叠
                    if chart_type in ["柱状图", "折线图"]:
                        plt.xticks(rotation=45, ha='right')
                    
                    # 自动调整布局
                    figure.tight_layout()
                    
                    # 刷新画布
                    canvas.draw()
                    
                    # 启用保存按钮
                    save_btn.setEnabled(True)
                    
                except Exception as e:
                    QMessageBox.critical(None, "错误", f"生成图表时发生错误:\n{str(e)}")
            
            # 定义保存图表的函数
            def save_chart():
                try:
                    # 获取保存路径
                    file_path, _ = QFileDialog.getSaveFileName(
                        dialog,
                        "保存图表",
                        "",
                        "PNG图片 (*.png);;JPEG图片 (*.jpg);;PDF文档 (*.pdf);;SVG图片 (*.svg)"
                    )
                    
                    if file_path:
                        # 保存图表
                        figure.savefig(file_path, dpi=300, bbox_inches='tight')
                        QMessageBox.information(dialog, "成功", f"图表已保存到: {file_path}")
                
                except Exception as e:
                    QMessageBox.critical(None, "错误", f"保存图表时发生错误:\n{str(e)}")
            
            # 连接按钮信号
            generate_btn.clicked.connect(generate_chart)
            save_btn.clicked.connect(save_chart)
            close_btn.clicked.connect(dialog.reject)
            
            # 显示对话框
            dialog.exec()
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"可视化数据时发生错误:\n{str(e)}")
    
    def display_results(self, df):
        """在表格视图中显示查询结果"""
        try:
            # 创建并设置模型
            model = PandasModel(df)
            self.result_view.setModel(model)
            
            # 调整列宽以适应内容
            self.result_view.resizeColumnsToContents()
            
            # 设置交替行颜色
            self.result_view.setAlternatingRowColors(True)
            
            # 设置选择模式为整行选择
            self.result_view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"显示结果时发生错误:\n{str(e)}")
    
    def export_results(self):
        """导出查询结果到Excel文件"""
        try:
            if self.result_df is None or len(self.result_df) == 0:
                QMessageBox.warning(None, "警告", "没有可导出的查询结果。")
                return
            
            # 获取保存文件名
            file_path, _ = QFileDialog.getSaveFileName(
                None,
                "导出查询结果",
                os.path.join(os.path.expanduser('~/Documents'), f"导出结果_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"),
                "Excel文件 (*.xlsx);;CSV文件 (*.csv)"
            )
            
            if not file_path:  # 如果用户取消，返回空列表
                return
            
            # 根据文件扩展名选择导出格式
            file_ext = os.path.splitext(file_path)[1].lower()
            if file_ext == '.xlsx':
                self.result_df.to_excel(file_path, index=False)
            elif file_ext == '.csv':
                self.result_df.to_csv(file_path, index=False, encoding='utf-8-sig')  # 使用带BOM的UTF-8编码，以支持Excel打开
            else:
                # 如果没有扩展名，默认添加.xlsx
                if not file_ext:
                    file_path += '.xlsx'
                    self.result_df.to_excel(file_path, index=False)
            
            # 显示成功消息
            QMessageBox.information(None, "导出成功", f"查询结果已成功导出到:\n{file_path}")
            
            # 询问是否打开文件
            reply = QMessageBox.question(
                None,
                "打开文件",
                "是否打开导出的文件?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                # 使用系统默认程序打开文件
                if sys.platform == 'win32':
                    os.startfile(file_path)
                elif sys.platform == 'darwin':  # macOS
                    subprocess.call(['open', file_path])
                else:  # Linux
                    subprocess.call(['xdg-open', file_path])
                
        except Exception as e:
            QMessageBox.critical(None, "错误", f"导出结果时发生错误:\n{str(e)}")

    def read_data_file(self, file_path, nrows=None):
        """读取数据文件并返回DataFrame
        
        增强特性:
        - 支持多种编码自动检测
        - 详细的错误信息报告
        - 文件存在性预检查
        """
        # 文件存在性检查
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"数据文件不存在: {file_path}")
            
        if not os.path.isfile(file_path):
            raise ValueError(f"路径不是有效的文件: {file_path}")
            
        try:
            file_ext = os.path.splitext(file_path)[1].lower()
            file_size = os.path.getsize(file_path)
            
            if file_ext == '.csv':
                # CSV文件处理：尝试多种编码并提供详细错误信息
                encoding_attempts = ['utf-8', 'gbk', 'gb2312', 'gb18030', 'latin-1']
                last_error = None
                
                for encoding in encoding_attempts:
                    try:
                        df = pd.read_csv(file_path, encoding=encoding, nrows=nrows)
                        # 成功读取后验证数据基本完整性
                        if df.empty:
                            raise ValueError(f"CSV文件为空或无有效数据: {file_path}")
                        return df
                    except (UnicodeDecodeError, UnicodeError) as e:
                        last_error = f"编码 {encoding} 失败: {str(e)}"
                        continue
                    except Exception as e:
                        last_error = f"使用编码 {encoding} 读取失败: {str(e)}"
                        continue
                
                # 所有编码尝试都失败
                raise Exception(f"无法使用任何编码读取CSV文件 {file_path}。\n"
                               f"文件大小: {file_size} 字节\n"
                               f"尝试的编码: {', '.join(encoding_attempts)}\n"
                               f"最后错误: {last_error}")
                               
            elif file_ext in ['.xlsx', '.xls', '.xlsm']:
                # Excel文件处理：尝试不同引擎
                engines = ['openpyxl'] if file_ext in ['.xlsx', '.xlsm'] else ['xlrd', 'openpyxl']
                last_error = None
                
                for engine in engines:
                    try:
                        df = pd.read_excel(file_path, engine=engine, nrows=nrows)
                        if df.empty:
                            raise ValueError(f"Excel文件为空或无有效数据: {file_path}")
                        return df
                    except Exception as e:
                        last_error = f"引擎 {engine} 失败: {str(e)}"
                        continue
                
                # 所有引擎尝试都失败
                raise Exception(f"无法使用任何引擎读取Excel文件 {file_path}。\n"
                               f"文件大小: {file_size} 字节\n"
                               f"尝试的引擎: {', '.join(engines)}\n"
                               f"最后错误: {last_error}")
            else:
                raise ValueError(f"不支持的文件格式: {file_ext}。支持的格式: .csv, .xlsx, .xls, .xlsm")
                
        except Exception as e:
            # 重新抛出带有上下文信息的异常
            if isinstance(e, (FileNotFoundError, ValueError)):
                raise e
            else:
                raise Exception(f"读取数据文件时发生未预期错误: {file_path}\n"
                               f"错误详情: {str(e)}\n"
                               f"请检查文件格式是否正确，以及是否有足够的系统权限访问该文件。")

    def format_sql(self):
        """格式化SQL查询语句"""
        try:
            # 获取当前SQL查询
            sql_query = self.txt_query.toPlainText().strip()
            if not sql_query:
                QMessageBox.warning(None, "警告", "请先输入SQL查询语句。")
                self.update_status("没有SQL语句可格式化", "warning")
                return
            
            # 更新状态栏 - 显示忙碌状态
            self.update_status("正在格式化SQL...", "busy")
            
            # 使用sqlparse格式化SQL
            formatted_sql = sqlparse.format(
                sql_query,
                reindent=True,
                keyword_case='upper',
                identifier_case='lower',
                indent_width=4
            )
            
            # 更新文本框
            self.txt_query.setPlainText(formatted_sql)
            
            # 更新状态栏 - 显示成功状态
            self.update_status("SQL格式化完成", "success", "语法结构已优化")
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"格式化SQL时发生错误:\n{str(e)}")
            self.update_status("格式化SQL失败", "error", str(e))

    def setup_button_styles(self):
        # 设置按钮统一样式
        button_style = """
            QPushButton {
                background-color: #f8f9fa;
                border: 1px solid #ced4da;
                border-radius: 4px;
                padding: 6px 12px;
                color: #495057;
            }
            QPushButton:hover {
                background-color: #e9ecef;
                border-color: #adb5bd;
            }
            QPushButton:pressed {
                background-color: #dee2e6;
            }
        """
        
        # 设置状态栏样式 - 更现代化的外观
        status_bar_style = """
            QStatusBar {
                background-color: #f8f9fa;
                border-top: 1px solid #dee2e6;
                padding: 8px 15px;
                font-size: 9.5pt;
                min-height: 32px;
                border-bottom-left-radius: 4px;
                border-bottom-right-radius: 4px;
            }
            QStatusBar::item {
                border: none;
                padding: 4px;
                margin: 0 3px;
                spacing: 6px;
            }
            QLabel#status_icon_label {
                padding: 3px;
                margin-right: 8px;
                font-size: 16px;
            }
            QLabel#status_message_label {
                padding: 3px;
                font-weight: bold;
                margin-right: 12px;
                letter-spacing: 0.3px;
            }
            QLabel#status_info_label {
                padding: 3px;
                color: #6c757d;
                font-style: italic;
                margin-right: 5px;
                letter-spacing: 0.2px;
            }
        """
        self.statusBar.setStyleSheet(status_bar_style)
        
        # 设置状态栏组件的对象名称，用于CSS样式选择器
        self.status_icon_label.setObjectName("status_icon_label")
        self.status_message_label.setObjectName("status_message_label")
        self.status_info_label.setObjectName("status_info_label")
        
        # 设置树形视图的缩进
        self.table_tree.setIndentation(10)  # 减小缩进值
        
        # 设置树形视图统一样式
        tree_style = """
            QTreeWidget {
                background-color: #ffffff;
                border: 1px solid #dee2e6;
                border-radius: 4px;
            }
            QTreeWidget::item {
                padding: 2px;
                margin: 1px;
            }
            QTreeWidget::item:selected {
                background-color: #e3f2fd;
                color: #1976d2;
            }
        """
        
        # 应用按钮样式
        for button in self.findChildren(QPushButton):
            button.setStyleSheet(button_style)
        
        # 应用树形视图样式
        self.solutions_tree.setStyleSheet(tree_style)
        self.table_tree.setStyleSheet(tree_style)
    
    def apply_modern_styles(self):
        """应用现代化全局样式"""
        # 使用统一的配色主题
        theme = ModernColorTheme
        
        global_css = f"""
            QMainWindow {{
                background-color: {theme.SURFACE};
                color: {theme.TEXT_PRIMARY};
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            }}
            
            /* 输入控件样式 */
            QLineEdit, QTextEdit, QComboBox {{
                background-color: {theme.BACKGROUND};
                color: {theme.TEXT_PRIMARY};
                border: 1px solid {theme.BORDER};
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 13px;
                selection-background-color: {theme.PRIMARY};
                selection-color: white;
            }}
            QLineEdit:focus, QTextEdit:focus, QComboBox:focus {{
                border-color: {theme.PRIMARY};
                outline: 2px solid rgba(9, 105, 218, 0.2);
            }}
            QLineEdit:hover, QComboBox:hover {{
                border-color: {theme.TEXT_MUTED};
            }}
            
            /* 按钮样式 */
            QPushButton {{
                background: {theme.GRADIENT_BUTTON};
                color: {theme.TEXT_PRIMARY};
                border: 1px solid {theme.BORDER_MUTED};
                border-radius: 6px;
                padding: 6px 16px;
                font-size: 13px;
                font-weight: 500;
                min-height: 18px;
            }}
            QPushButton:hover {{
                background: {theme.GRADIENT_BUTTON_HOVER};
                border-color: rgba(27, 31, 36, 0.2);
            }}
            QPushButton:pressed {{
                background: {theme.GRADIENT_BUTTON_ACTIVE};
                border-color: rgba(27, 31, 36, 0.25);
            }}
            QPushButton:disabled {{
                background-color: {theme.SURFACE};
                color: {theme.TEXT_MUTED};
                border-color: {theme.BORDER_MUTED};
            }}
            
            /* 工具栏样式 */
            QToolBar {{
                background: {theme.GRADIENT_BUTTON};
                border-bottom: 1px solid {theme.BORDER_LIGHT};
                spacing: 6px;
                padding: 6px;
                border-radius: 0px;
            }}
            QToolBar::separator {{
                background-color: {theme.BORDER};
                width: 1px;
                margin: 6px 4px;
                border-radius: 1px;
            }}
            
            /* 分割器样式 */
            QSplitter::handle {{
                background-color: {theme.BORDER};
                border-radius: 3px;
                margin: 1px;
            }}
            QSplitter::handle:horizontal {{
                width: 4px;
                margin: 2px 0;
                background: {theme.GRADIENT_BUTTON};
                border: 1px solid {theme.BORDER_MUTED};
            }}
            QSplitter::handle:vertical {{
                height: 4px;
                margin: 0 2px;
                background: {theme.GRADIENT_BUTTON};
                border: 1px solid {theme.BORDER_MUTED};
            }}
            QSplitter::handle:hover {{
                background: {theme.GRADIENT_BUTTON_HOVER};
                border-color: {theme.PRIMARY};
            }}
            QSplitter::handle:pressed {{
                background: {theme.GRADIENT_BUTTON_ACTIVE};
                border-color: {theme.PRIMARY_ACTIVE};
            }}
        """
        
        self.setStyleSheet(global_css)
        
        # 应用状态栏专门的样式
        self.apply_status_styles()
        
        # 应用树形视图样式
        self.apply_tree_styles()
        
        # 应用表格样式
        self.apply_table_styles()

    def apply_status_styles(self):
        """应用状态栏样式"""
        theme = ModernColorTheme
        # 应用状态标签颜色
        self.status_info_label.setStyleSheet(f"color: {theme.PRIMARY}; font-size: 12px; font-weight: 500;")
        self.status_time_label.setStyleSheet(f"color: {theme.PRIMARY}; font-size: 12px;")
        self.status_metrics_label.setStyleSheet(f"color: {theme.PRIMARY}; font-size: 12px; font-weight: 600;")

    def apply_tree_styles(self):
        """应用树形视图样式"""
        theme = ModernColorTheme
        tree_style = f"""
            QTreeWidget {{
                background-color: {theme.BACKGROUND};
                border: 1px solid {theme.BORDER};
                border-radius: 6px;
                color: {theme.TEXT_PRIMARY};
                font-size: 13px;
                alternate-background-color: {theme.SURFACE};
            }}
            QTreeWidget::item {{
                padding: 4px 8px;
                margin: 1px 0;
                border-radius: 3px;
            }}
            QTreeWidget::item:hover {{
                background-color: {theme.SURFACE_HOVER};
            }}
            QTreeWidget::item:selected {{
                background: {theme.GRADIENT_PRIMARY};
                color: white;
                font-weight: 500;
            }}
            QTreeWidget::item:selected:hover {{
                background: {theme.GRADIENT_PRIMARY_HOVER};
            }}
            QTreeWidget::branch:has-children:closed {{
                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iMTIiIHZpZXdCb3g9IjAgMCAxMiAxMiIgZmlsbD0ibm9uZSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KPHBhdGggZD0iTTQgMyA4IDYgNCA5VlowIiBmaWxsPSIjNTY2YTc1Ii8+Cjwvc3ZnPgo=);
            }}
            QTreeWidget::branch:has-children:open {{
                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iMTIiIHZpZXdCb3g9IjAgMCAxMiAxMiIgZmlsbD0ibm9uZSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KPHBhdGggZD0iTTMgNCBMNiA4IDkgNEgzWiIgZmlsbD0iIzU2NmE3NSIvPgo8L3N2Zz4K);
            }}
        """
        self.solutions_tree.setStyleSheet(tree_style)
        self.table_tree.setStyleSheet(tree_style)

    def apply_table_styles(self):
        """应用表格样式"""
        if hasattr(self, 'table_view') and self.table_view:
            theme = ModernColorTheme
            table_style = f"""
                QTableView {{
                    background-color: {theme.BACKGROUND};
                    alternate-background-color: {theme.SURFACE};
                    gridline-color: {theme.BORDER};
                    border: 1px solid {theme.BORDER};
                    border-radius: 6px;
                    selection-background-color: {theme.PRIMARY_LIGHT};
                    font-size: 13px;
                }}
                QHeaderView::section {{
                    background: {theme.GRADIENT_BUTTON};
                    color: {theme.TEXT_PRIMARY};
                    border: 1px solid {theme.BORDER};
                    border-top: none;
                    border-left: none;
                    padding: 6px 8px;
                    font-weight: 600;
                    font-size: 12px;
                }}
                QHeaderView::section:first {{
                    border-left: 1px solid {theme.BORDER};
                }}
                QHeaderView::section:hover {{
                    background-color: {theme.PRIMARY_LIGHT};
                }}
            """
            self.table_view.setStyleSheet(table_style)
    
    def setup_fonts(self):
        """设置应用程序字体层次"""
        # 设置主要字体 - 更大更清晰
        if sys.platform == 'win32':
            self.primary_font = QFont("Segoe UI", 10)
            self.heading_font = QFont("Segoe UI", 12, QFont.Weight.DemiBold)
            self.code_font = QFont("Consolas", 10)
        elif sys.platform == 'darwin':
            self.primary_font = QFont("SF Pro Text", 13)
            self.heading_font = QFont("SF Pro Display", 15, QFont.Weight.DemiBold)
            self.code_font = QFont("Menlo", 12)
        else:  # Linux
            self.primary_font = QFont("Ubuntu", 11)
            self.heading_font = QFont("Ubuntu", 13, QFont.Weight.DemiBold)
            self.code_font = QFont("Ubuntu Mono", 11)
        
        # 设置应用程序默认字体
        QApplication.setFont(self.primary_font)
        
        # 配置代码字体
        self.code_font.setFixedPitch(True)
        
        # 创建字体变体
        self.small_font = QFont(self.primary_font)
        self.small_font.setPointSize(self.primary_font.pointSize() - 1)
        
        self.large_font = QFont(self.primary_font)
        self.large_font.setPointSize(self.primary_font.pointSize() + 2)
        
        # 应用字体到主要控件
        self.apply_font_hierarchy()
        self.apply_enhanced_control_styles()
    
    def apply_font_hierarchy(self):
        """应用字体层次到各个控件"""
        try:
            # 工具栏按钮使用主要字体
            if hasattr(self, 'toolbar') and self.toolbar:
                for action in self.toolbar.actions():
                    if action.text():
                        widget = self.toolbar.widgetForAction(action)
                        if widget:
                            widget.setFont(self.primary_font)
            
            # SQL编辑器使用代码字体
            if hasattr(self, 'sql_editor'):
                self.sql_editor.setFont(self.code_font)
            
            # 树形控件使用主要字体
            if hasattr(self, 'table_tree'):
                self.table_tree.setFont(self.primary_font)
            
            # 状态栏标签使用小字体
            if hasattr(self, 'status_message_label'):
                self.status_message_label.setFont(self.small_font)
            if hasattr(self, 'status_info_label'):
                self.status_info_label.setFont(self.small_font)
            if hasattr(self, 'status_time_label'):
                self.status_time_label.setFont(self.small_font)
            if hasattr(self, 'status_metrics_label'):
                self.status_metrics_label.setFont(self.small_font)
                
        except Exception as e:
            print(f"应用字体层次时出错: {e}")
    
    def apply_enhanced_control_styles(self):
        """应用增强的控件样式"""
        theme = ModernColorTheme
        
        # 增强的按钮样式
        enhanced_button_style = f"""
            QPushButton {{
                background: {theme.GRADIENT_BUTTON};
                color: {theme.TEXT_PRIMARY};
                border: 1px solid {theme.BORDER_MUTED};
                border-radius: 8px;
                padding: 8px 18px;
                font-size: 13px;
                font-weight: 500;
                min-height: 20px;
            }}
            QPushButton:hover {{
                background: {theme.GRADIENT_BUTTON_HOVER};
                border-color: {theme.BORDER};
            }}
            QPushButton:pressed {{
                background: {theme.GRADIENT_BUTTON_ACTIVE};
                border-color: {theme.BORDER};
            }}
            QPushButton:disabled {{
                background-color: {theme.SURFACE};
                color: {theme.TEXT_MUTED};
                border-color: {theme.BORDER_MUTED};
            }}
        """
        
        # 增强的输入框样式
        enhanced_input_style = f"""
            QLineEdit, QTextEdit, QComboBox {{
                background-color: {theme.BACKGROUND};
                color: {theme.TEXT_PRIMARY};
                border: 2px solid {theme.BORDER};
                border-radius: 8px;
                padding: 8px 12px;
                font-size: 13px;
                selection-background-color: {theme.PRIMARY_LIGHT};
                selection-color: {theme.TEXT_PRIMARY};
            }}
            QLineEdit:focus, QTextEdit:focus, QComboBox:focus {{
                border-color: {theme.PRIMARY};
                background-color: {theme.BACKGROUND};
                outline: none;
            }}
            QLineEdit:hover, QComboBox:hover {{
                border-color: {theme.TEXT_SECONDARY};
                background-color: {theme.BACKGROUND};
            }}
            QLineEdit:disabled, QTextEdit:disabled, QComboBox:disabled {{
                background-color: {theme.SURFACE};
                color: {theme.TEXT_MUTED};
                border-color: {theme.BORDER_MUTED};
            }}
        """
        
        # 应用样式到特定控件
        try:
            # 应用到所有按钮
            for widget in self.findChildren(QPushButton):
                current_style = widget.styleSheet()
                widget.setStyleSheet(current_style + enhanced_button_style)
            
            # 应用到所有输入控件
            for widget in self.findChildren(QLineEdit):
                current_style = widget.styleSheet()
                widget.setStyleSheet(current_style + enhanced_input_style)
            for widget in self.findChildren(QTextEdit):
                current_style = widget.styleSheet()
                widget.setStyleSheet(current_style + enhanced_input_style)
            for widget in self.findChildren(QComboBox):
                current_style = widget.styleSheet()
                widget.setStyleSheet(current_style + enhanced_input_style)
                
        except Exception as e:
            print(f"应用增强控件样式时出错: {e}")
    
    def show_structure_detail(self, item, column):
        """显示表格结构详情对话框"""
        try:
            # 只有双击第3列(表结构列)时才显示详情
            if column != 3:
                return
            
            # 获取表格别名和文件路径
            alias = item.text(0)
            file_path = item.text(2)
            
            # 检查文件是否存在
            if not os.path.exists(file_path):
                QMessageBox.warning(
                    None,
                    "警告",
                    f"文件不存在: {file_path}\n请重新添加该表格。"
                )
                return
            
            try:
                # 使用工具函数读取数据
                df = self.read_data_file(file_path, nrows=5)  # 只读取前5行用于预览
                
                # 创建表结构详情对话框
                self.structure_dialog = QDialog()
                self.structure_dialog.setWindowTitle(f"表结构详情 - {alias}")
                self.structure_dialog.setMinimumSize(800, 500)  # 设置更大的对话框尺寸
                
                # 创建对话框布局
                layout = QVBoxLayout(self.structure_dialog)
                
                # 添加文件信息
                info_layout = QHBoxLayout()
                info_layout.addWidget(QLabel(f"表格别名: {alias}"))
                info_layout.addStretch()
                info_layout.addWidget(QLabel(f"文件: {os.path.basename(file_path)}"))
                layout.addLayout(info_layout)
                
                # 添加路径信息
                layout.addWidget(QLabel(f"路径: {file_path}"))
                
                # 创建标签页控件
                tab_widget = QTabWidget()
                layout.addWidget(tab_widget)
                
                # 创建结构标签页
                structure_tab = QWidget()
                structure_layout = QVBoxLayout(structure_tab)
                
                # 创建表格结构表格
                structure_table = QTableWidget()
                structure_table.setColumnCount(5)  # 增加一列用于复选框
                structure_table.setHorizontalHeaderLabels(["选择", "列名", "数据类型", "非空", "示例值"])
                structure_table.setRowCount(len(df.columns))
                structure_table.setAlternatingRowColors(True)
                
                # 设置表格列宽
                structure_table.setColumnWidth(0, 50)   # 复选框列
                structure_table.setColumnWidth(1, 200)  # 列名
                structure_table.setColumnWidth(2, 150)  # 数据类型
                structure_table.setColumnWidth(3, 80)   # 非空
                structure_table.setColumnWidth(4, 300)  # 示例值
                
                # 填充表格结构数据
                for i, col in enumerate(df.columns):
                    # 复选框
                    checkbox_item = QTableWidgetItem()
                    checkbox_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
                    checkbox_item.setCheckState(Qt.CheckState.Unchecked)
                    structure_table.setItem(i, 0, checkbox_item)
                    
                    # 列名
                    column_item = QTableWidgetItem(str(col))
                    column_item.setData(Qt.ItemDataRole.UserRole, alias)  # 存储表格别名
                    structure_table.setItem(i, 1, column_item)
                    
                    # 数据类型
                    dtype = df[col].dtype
                    structure_table.setItem(i, 2, QTableWidgetItem(str(dtype)))
                    
                    # 非空情况
                    non_null_count = df[col].count()
                    non_null_percent = (non_null_count / len(df)) * 100 if len(df) > 0 else 0
                    structure_table.setItem(i, 3, QTableWidgetItem(f"{non_null_percent:.1f}%"))
                    
                    # 示例值 (第一个非空值)
                    example = ""
                    for val in df[col]:
                        if pd.notna(val):
                            example = str(val)
                            if len(example) > 50:  # 截断过长的值
                                example = example[:50] + "..."
                            break
                    structure_table.setItem(i, 4, QTableWidgetItem(example))
                
                structure_layout.addWidget(structure_table)
                
                # 创建数据预览标签页
                preview_tab = QWidget()
                preview_layout = QVBoxLayout(preview_tab)
                
                # 创建数据预览表格
                preview_table = QTableWidget()
                preview_table.setColumnCount(len(df.columns))
                preview_table.setRowCount(min(5, len(df)))  # 最多显示5行
                preview_table.setHorizontalHeaderLabels([str(col) for col in df.columns])
                preview_table.setAlternatingRowColors(True)
                
                # 填充数据预览
                for i in range(min(5, len(df))):
                    for j, col in enumerate(df.columns):
                        value = df.iloc[i, j]
                        if pd.isna(value):
                            preview_table.setItem(i, j, QTableWidgetItem("NULL"))
                        else:
                            preview_table.setItem(i, j, QTableWidgetItem(str(value)))
                
                preview_layout.addWidget(preview_table)
                
                # 添加标签页
                tab_widget.addTab(structure_tab, "表结构")
                tab_widget.addTab(preview_tab, "数据预览")
                
                # 创建按钮区域
                button_layout = QHBoxLayout()
                
                # 添加"添加到SQL"按钮
                add_to_sql_btn = QPushButton("添加到SQL")
                add_to_sql_btn.clicked.connect(lambda: self.add_selected_columns_to_sql(structure_table))
                button_layout.addWidget(add_to_sql_btn)
                layout.addLayout(button_layout)
                
                # 显示对话框
                self.structure_dialog.exec()
            except Exception as e:
                QMessageBox.warning(self, "错误", f"创建表结构预览失败: {str(e)}")
                return None
        except Exception as e:
            QMessageBox.warning(self, "错误", f"显示表结构详情失败: {str(e)}")
    
    def add_selected_columns_to_sql(self, table):
        """将选中的列添加到SQL编辑区"""
        try:
            selected_columns = []
            
            # 遍历所有行，检查复选框状态
            for row in range(table.rowCount()):
                if table.item(row, 0).checkState() == Qt.CheckState.Checked:
                    # 获取列名和表别名
                    column_name = table.item(row, 1).text()
                    table_alias = table.item(row, 1).data(Qt.ItemDataRole.UserRole)
                    # 组合带别名的列引用
                    column_ref = f"{table_alias}.{column_name}"
                    selected_columns.append(column_ref)
            
            if selected_columns:
                # 将选中的列用逗号连接
                columns_text = ", ".join(selected_columns)
                
                # 将列引用插入到SQL编辑区的当前光标位置
                cursor = self.txt_query.textCursor()
                cursor.insertText(columns_text)
                
                # 更新状态栏
                self.update_status(f"已插入{len(selected_columns)}个列", "info", auto_clear=True, clear_after=3000)
            else:
                self.update_status("未选择任何列", "info", auto_clear=True, clear_after=3000)
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"插入列名时发生错误:\n{str(e)}")
    
    def add_file(self):
        """添加文件按钮点击事件处理"""
        try:
            # 打开文件选择对话框
            file_paths, _ = QFileDialog.getOpenFileNames(
                None,
                "选择数据文件",
                "",
                "数据文件 (*.csv *.xlsx *.xls)"
            )
            
            if not file_paths:  # 如果用户取消，返回空列表
                return
            
            # 处理每个选中的文件
            for file_path in file_paths:
                # 检查文件是否存在
                if not os.path.exists(file_path):
                    QMessageBox.warning(
                        None,
                        "警告",
                        f"文件不存在: {file_path}"
                    )
                    continue
                
                # 获取文件名和基本名称（不含扩展名）
                file_name = os.path.basename(file_path)
                base_name = os.path.splitext(file_name)[0]
                
                # 创建别名输入对话框
                dialog = QDialog()
                dialog.setWindowTitle("设置表格别名")
                dialog.setMinimumWidth(400)
                
                layout = QVBoxLayout(dialog)
                
                # 文件信息
                layout.addWidget(QLabel(f"文件: {file_name}"))
                layout.addWidget(QLabel(f"路径: {file_path}"))
                
                # 别名输入
                layout.addWidget(QLabel("请输入表格别名 (用于SQL查询中引用):"))
                alias_input = QLineEdit(base_name)  # 默认使用文件名作为别名
                layout.addWidget(alias_input)
                
                # 按钮区域
                btn_layout = QHBoxLayout()
                btn_ok = QPushButton("确定")
                btn_cancel = QPushButton("取消")
                
                btn_ok.clicked.connect(dialog.accept)
                btn_cancel.clicked.connect(dialog.reject)
                
                btn_layout.addWidget(btn_ok)
                btn_layout.addWidget(btn_cancel)
                layout.addLayout(btn_layout)
                
                # 显示对话框
                if dialog.exec() != QDialog.DialogCode.Accepted:
                    continue  # 如果用户取消，跳过当前文件
                
                # 获取用户输入的别名
                alias = alias_input.text().strip()
                if not alias:
                    QMessageBox.warning(None, "警告", "别名不能为空，已跳过该文件。")
                    continue
                
                # 检查别名是否已存在
                if alias in self.tables:
                    reply = QMessageBox.question(
                        None,
                        "别名已存在",
                        f"别名 '{alias}' 已存在，是否覆盖?",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                    )
                    if reply != QMessageBox.StandardButton.Yes:
                        continue  # 如果用户不覆盖，跳过当前文件
                
                # 尝试读取文件获取表结构
                try:
                    file_ext = os.path.splitext(file_path)[1].lower()
                    if file_ext == '.csv':
                        # CSV文件尝试不同编码
                        df = None
                        for encoding in ['utf-8', 'gbk', 'gb2312', 'gb18030']:
                            try:
                                df = pd.read_csv(file_path, encoding=encoding, nrows=1)
                                break
                            except Exception:
                                continue
                        if df is None:
                            raise Exception("无法读取CSV文件")
                    else:
                        # Excel文件尝试不同引擎
                        try:
                            df = pd.read_excel(file_path, engine='openpyxl', nrows=1)
                        except Exception:
                            df = pd.read_excel(file_path, engine='xlrd', nrows=1)
                    
                    # 生成表结构预览
                    columns = df.columns.tolist()
                    if len(columns) > 3:
                        structure_preview = f"{', '.join(columns[:3])}... (共{len(columns)}列)"
                    else:
                        structure_preview = f"{', '.join(columns)}"
                    
                    # 添加到界面
                    self.tables[alias] = file_path
                    item = QTreeWidgetItem([alias, file_name, file_path, structure_preview])
                    self.table_tree.addTopLevelItem(item)
                    self.table_count += 1
                    
                    # 更新状态栏，使用新的增强功能
                    self.update_status(f"已添加表格: {alias}", "success", f"文件: {file_name}", auto_clear=True, clear_after=3000)
                    
                except Exception as e:
                    QMessageBox.warning(
                        None,
                        "警告",
                        f"读取文件 {file_path} 失败:\n{str(e)}"
                    )
        
        except Exception as e:
            QMessageBox.critical(None, "错误", f"添加文件时发生错误:\n{str(e)}")
    
    def delete_file(self):
        """删除选中的文件"""
        try:
            # 获取当前选中的项
            selected_items = self.table_tree.selectedItems()
            if not selected_items:
                QMessageBox.warning(None, "警告", "请先选择要删除的文件。")
                return
            
            # 获取选中项
            selected_item = selected_items[0]
            alias = selected_item.text(0)
            
            # 确认是否删除
            reply = QMessageBox.question(
                None,
                "确认删除",
                f"确定要删除文件 '{alias}' 吗?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            
            if reply != QMessageBox.StandardButton.Yes:
                return  # 用户取消
            
            # 从字典和界面中删除
            if alias in self.tables:
                del self.tables[alias]
                
                # 从树形视图中移除
                root = self.table_tree.invisibleRootItem()
                root.removeChild(selected_item)
                
                self.table_count -= 1
                
                # 更新状态栏
                self.update_status(f"已删除文件: {alias}", "success", auto_clear=True, clear_after=3000)
                
                QMessageBox.information(
                    None,
                    "成功",
                    f"已删除文件 '{alias}'。"
                )
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"删除文件时发生错误:\n{str(e)}")

    def search_file(self):
        """搜索文件"""
        try:
            # 获取搜索关键词
            keyword, ok = QInputDialog.getText(self, "搜索文件", "请输入搜索关键词:")
            if not ok or not keyword.strip():
                return
            
            # 搜索文件
            found_items = []
            for i in range(self.table_tree.topLevelItemCount()):
                item = self.table_tree.topLevelItem(i)
                if keyword.lower() in item.text(0).lower() or keyword.lower() in item.text(1).lower() or keyword.lower() in item.text(2).lower():
                    found_items.append(item)
            
            # 如果没有找到任何文件，显示提示
            if not found_items:
                QMessageBox.information(self, "搜索结果", "没有找到匹配的文件。")
                return
            
            # 展开所有树形视图项
            self.table_tree.expandAll()
            
            # 选中第一个匹配的文件
            self.table_tree.setCurrentItem(found_items[0])
            
            # 滚动到第一个匹配的文件
            self.table_tree.scrollToItem(found_items[0])
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"搜索文件时发生错误:\n{str(e)}")

    def filter_table_tree(self, text):
        """根据过滤输入框内容筛选数据源树 (按文件名/路径/结构)"""
        try:
            if not hasattr(self, 'table_tree') or self.table_tree is None:
                return

            filter_text = (text or '').strip().lower()

            # 性能优化：批量更新
            self.table_tree.setUpdatesEnabled(False)

            # 如果为空，显示全部
            if filter_text == '':
                for i in range(self.table_tree.topLevelItemCount()):
                    item = self.table_tree.topLevelItem(i)
                    item.setHidden(False)
                self.table_tree.setUpdatesEnabled(True)
                return

            # 逐项匹配过滤
            for i in range(self.table_tree.topLevelItemCount()):
                item = self.table_tree.topLevelItem(i)
                # 检查前3列：0-名称/别名 1-路径 2-结构概览
                texts = []
                for col in range(min(3, item.columnCount())):
                    texts.append(item.text(col))
                item_text = ' '.join(texts).lower()
                matched = filter_text in item_text
                item.setHidden(not matched)

            # 可选：过滤时展开，便于查看
            self.table_tree.expandAll()

        except Exception as e:
            QMessageBox.critical(None, "错误", f"过滤数据源时发生错误:\n{str(e)}")
        finally:
            if hasattr(self, 'table_tree') and self.table_tree is not None:
                self.table_tree.setUpdatesEnabled(True)

    def clear_status(self):
        """清除状态栏消息，恢复到就绪状态"""
        self.update_status("就绪", "normal", "", animate=True)
    
    def show_status_context_menu(self, pos):
        """显示状态栏右键菜单"""
        menu = QMenu()
        clear_action = menu.addAction("清除状态消息")
        clear_action.triggered.connect(self.clear_status)
        menu.exec(self.statusBar.mapToGlobal(pos))
    
    def update_status(self, message, status_type="normal", info="", auto_clear=False, clear_after=3000, animate=True, execution_time=None):
        """更新状态栏显示
        
        参数:
            message (str): 状态消息
            status_type (str): 状态类型，可选值: normal, success, error, warning, busy, info, pending
            info (str): 右侧附加信息
            auto_clear (bool): 是否自动清除消息
            clear_after (int): 自动清除前等待的毫秒数
            animate (bool): 是否使用动画效果
            execution_time (float): 操作执行时间（秒）
        """
        # 设置状态图标和颜色
        icon_text = ""
        if status_type == "normal":
            icon_text = "🔹"
            self.status_message_label.setStyleSheet("color: #495057;")
            progress_color = "#4CAF50"
        elif status_type == "success":
            icon_text = "✅"
            self.status_message_label.setStyleSheet("color: #28a745;")
            progress_color = "#28a745"
        elif status_type == "error":
            icon_text = "❌"
            self.status_message_label.setStyleSheet("color: #dc3545;")
            progress_color = "#dc3545"
        elif status_type == "warning":
            icon_text = "⚠️"
            self.status_message_label.setStyleSheet("color: #ffc107;")
            progress_color = "#ffc107"
        elif status_type == "busy":
            icon_text = "⏳"
            self.status_message_label.setStyleSheet("color: #007bff;")
            progress_color = "#007bff"
        elif status_type == "info":
            icon_text = "ℹ️"
            self.status_message_label.setStyleSheet("color: #17a2b8;")
            progress_color = "#17a2b8"
        elif status_type == "pending":
            icon_text = "⌛"
            self.status_message_label.setStyleSheet("color: #6c757d;")
            progress_color = "#6c757d"
            
        # 更新执行时间显示 - 增强精度和格式
        if execution_time is not None:
            if execution_time < 0.001:
                time_text = "< 0.001 秒"
            elif execution_time < 0.01:
                time_text = f"{execution_time:.3f} 秒"
            elif execution_time < 1:
                time_text = f"{execution_time:.2f} 秒"
            elif execution_time < 60:
                time_text = f"{execution_time:.1f} 秒"
            elif execution_time < 3600:  # 小于1小时
                minutes = int(execution_time // 60)
                seconds = execution_time % 60
                time_text = f"{minutes}分{seconds:.1f}秒"
            else:  # 大于1小时
                hours = int(execution_time // 3600)
                minutes = int((execution_time % 3600) // 60) 
                seconds = execution_time % 60
                time_text = f"{hours}时{minutes}分{seconds:.0f}秒"
            self.status_time_label.setText(f"耗时: {time_text}")
            self.status_time_label.setVisible(True)
        else:
            self.status_time_label.setVisible(False)
            
        # 隐藏结果行数显示
        self.status_metrics_label.setVisible(False)
        
        # 应用进度条颜色
        if hasattr(self, 'status_progress_bar'):
            theme = ModernColorTheme
            self.status_progress_bar.setStyleSheet(f"""
                QProgressBar {{
                    border: 1px solid {theme.BORDER};
                    border-radius: 4px;
                    background-color: {theme.SURFACE};
                    text-align: center;
                }}
                QProgressBar::chunk {{
                    background-color: {progress_color};
                    border-radius: 3px;
                }}
            """)
        
        # 使用动画效果更新状态栏组件
        if animate and hasattr(self, 'status_icon_label'):
            # 创建淡入效果
            from PyQt6.QtCore import QPropertyAnimation, QEasingCurve, QPoint
            from PyQt6.QtGui import QColor
            
            # 图标动画
            self.status_icon_label.setText(icon_text)
            
            # 消息标签动画
            old_text = self.status_message_label.text()
            if old_text != message:
                self.status_message_label.setGraphicsEffect(None)  # 清除之前的效果
                from PyQt6.QtWidgets import QGraphicsOpacityEffect
                opacity_effect = QGraphicsOpacityEffect(self.status_message_label)
                self.status_message_label.setGraphicsEffect(opacity_effect)
                
                # 创建透明度动画
                self.fade_anim = QPropertyAnimation(opacity_effect, b"opacity")
                self.fade_anim.setDuration(200)  # 200毫秒
                self.fade_anim.setStartValue(0.5)
                self.fade_anim.setEndValue(1.0)
                self.fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                self.fade_anim.start()
                
                # 设置文本
                self.status_message_label.setText(message)
            else:
                self.status_message_label.setText(message)
            
            # 信息标签动画
            if self.status_info_label.text() != info:
                self.status_info_label.setText(info)
                if info:  # 只有当有信息时才应用动画
                    self.status_info_label.setGraphicsEffect(None)  # 清除之前的效果
                    from PyQt6.QtWidgets import QGraphicsOpacityEffect
                    info_effect = QGraphicsOpacityEffect(self.status_info_label)
                    self.status_info_label.setGraphicsEffect(info_effect)
                    
                    # 创建透明度动画
                    self.info_anim = QPropertyAnimation(info_effect, b"opacity")
                    self.info_anim.setDuration(300)  # 300毫秒
                    self.info_anim.setStartValue(0.3)
                    self.info_anim.setEndValue(1.0)
                    self.info_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                    self.info_anim.start()
            else:
                self.status_info_label.setText(info)
        else:
            # 无动画直接更新
            self.status_icon_label.setText(icon_text)
            self.status_message_label.setText(message)
            self.status_info_label.setText(info)
        
        # 隐藏进度条
        if hasattr(self, 'status_progress_bar'):
            self.status_progress_bar.setVisible(False)
        
        # 显示或隐藏操作按钮
        if hasattr(self, 'status_action_button'):
            # 只有在非normal状态下才显示清除按钮
            should_show_button = status_type != "normal"
            if should_show_button != self.status_action_button.isVisible():
                self.status_action_button.setVisible(should_show_button)
                if animate and should_show_button:
                    # 添加按钮显示动画
                    self.status_action_button.setGraphicsEffect(None)  # 清除之前的效果
                    from PyQt6.QtWidgets import QGraphicsOpacityEffect
                    button_effect = QGraphicsOpacityEffect(self.status_action_button)
                    self.status_action_button.setGraphicsEffect(button_effect)
                    
                    # 创建透明度动画
                    self.button_anim = QPropertyAnimation(button_effect, b"opacity")
                    self.button_anim.setDuration(300)  # 300毫秒
                    self.button_anim.setStartValue(0.0)
                    self.button_anim.setEndValue(1.0)
                    self.button_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                    self.button_anim.start()
        
        # 设置自动清除消息的定时器（更健壮：防止重复连接导致的多次触发）
        if hasattr(self, 'status_timer'):
            try:
                self.status_timer.stop()
                # 清理之前的连接，避免重复绑定
                try:
                    self.status_timer.timeout.disconnect()
                except Exception:
                    pass
                
                if auto_clear:
                    self.status_timer.setSingleShot(True)
                    self.status_timer.timeout.connect(lambda: self.update_status("就绪", "normal", "", animate=True))
                    self.status_timer.start(max(0, int(clear_after)))
            except Exception:
                pass
        
        # 确保UI更新
        QApplication.processEvents()
    
    def load_solution_list(self):
        """加载方案列表到左侧树形视图"""
        try:
            # 更新状态栏 - 显示忙碌状态
            self.update_status("正在加载方案列表...", "busy")
            QApplication.processEvents()
            
            # 清空当前树形视图
            self.solutions_tree.clear()
            
            # 检查方案文件是否存在
            if not os.path.exists(self.solutions_file):
                print(f"方案文件不存在: {self.solutions_file}，将创建新文件")
                with open(self.solutions_file, 'w', encoding='utf-8') as f:
                    json.dump({}, f, ensure_ascii=False, indent=4)
                return
            
            # 读取方案文件
            try:
                with open(self.solutions_file, 'r', encoding='utf-8') as f:
                    solutions = json.load(f)
            except Exception as e:
                QMessageBox.critical(
                    None,
                    "错误",
                    f"读取方案文件失败:\n{str(e)}"
                )
                return
            
            # 检查方案文件格式
            if isinstance(solutions, list):
                # 转换为字典格式
                solutions_dict = {}
                for solution in solutions:
                    group_name = solution.get("group", "默认分组")
                    solution_name = solution.get("name", "")
                    
                    if not solution_name:  # 跳过没有名称的方案
                        continue
                    
                    if group_name not in solutions_dict:
                        solutions_dict[group_name] = {}
                    
                    solutions_dict[group_name][solution_name] = solution
                
                # 保存转换后的方案文件
                with open(self.solutions_file, 'w', encoding='utf-8') as f:
                    json.dump(solutions_dict, f, ensure_ascii=False, indent=4)
                
                # 使用转换后的方案字典
                solutions = solutions_dict
            
            # 添加方案到树形视图
            for group, group_solutions in solutions.items():
                # 创建分组项
                group_item = QTreeWidgetItem([group])
                group_item.setFont(0, QFont(QApplication.font().family(), QApplication.font().pointSize(), QFont.Weight.Bold))
                self.solutions_tree.addTopLevelItem(group_item)
                
                # 添加该分组下的所有方案
                for solution_name, solution_data in group_solutions.items():
                    solution_item = QTreeWidgetItem([solution_name])
                    group_item.addChild(solution_item)
            
            # 展开所有分组
            self.solutions_tree.expandAll()
            
            # 更新状态栏 - 显示成功状态
            self.update_status("方案列表加载完成", "success", f"共加载 {len(solutions)} 个方案")
            
        except Exception as e:
            self.update_status(f"加载方案列表失败: {str(e)}", "error")
            QMessageBox.critical(None, "错误", f"加载方案列表时发生错误:\n{str(e)}")

    def add_solution_group(self):
        """添加新的方案分组"""
        try:
            # 获取分组名称
            group_name, ok = QInputDialog.getText(
                None,
                "添加分组",
                "请输入新分组名称:"
            )
            
            if not ok or not group_name.strip():
                return  # 用户取消或输入为空
            
            # 检查分组名称是否已存在
            for i in range(self.solutions_tree.topLevelItemCount()):
                if self.solutions_tree.topLevelItem(i).text(0) == group_name:
                    QMessageBox.warning(
                        None,
                        "警告",
                        f"分组 '{group_name}' 已存在。"
                    )
                    return
            
            # 读取当前方案文件
            solutions = {}
            if os.path.exists(self.solutions_file):
                try:
                    with open(self.solutions_file, 'r', encoding='utf-8') as f:
                        solutions = json.load(f)
                except Exception:
                    pass  # 如果读取失败，使用空字典
            
            # 添加新分组
            if group_name not in solutions:
                solutions[group_name] = {}
                
                with open(self.solutions_file, 'w', encoding='utf-8') as f:
                    json.dump(solutions, f, ensure_ascii=False, indent=4)
                
                # 更新树形视图
                group_item = QTreeWidgetItem([group_name])
                group_item.setFont(0, QFont(QApplication.font().family(), QApplication.font().pointSize(), QFont.Weight.Bold))
                self.solutions_tree.addTopLevelItem(group_item)
                
                # 展开新添加的分组
                group_item.setExpanded(True)
                
                # 更新状态栏
                self.update_status(f"已添加分组: {group_name}", "success", auto_clear=True, clear_after=3000)
                
                QMessageBox.information(
                    None,
                    "成功",
                    f"已添加分组 '{group_name}'。"
                )
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"添加分组时发生错误:\n{str(e)}")

    def rename_solution_group(self, item):
        """重命名方案分组"""
        try:
            # 获取新的分组名称
            new_name, ok = QInputDialog.getText(
                None,
                "重命名分组",
                "请输入新的分组名称:",
                text=item.text(0)
            )
            
            if not ok or not new_name.strip():
                return  # 用户取消或输入为空
            
            old_name = item.text(0)
            
            # 检查新名称是否已存在
            for i in range(self.solutions_tree.topLevelItemCount()):
                if self.solutions_tree.topLevelItem(i).text(0) == new_name:
                    QMessageBox.warning(
                        None,
                        "警告",
                        f"分组 '{new_name}' 已存在。"
                    )
                    return
            
            # 读取方案文件
            if not os.path.exists(self.solutions_file):
                QMessageBox.warning(None, "警告", "方案文件不存在。")
                return
            
            try:
                with open(self.solutions_file, 'r', encoding='utf-8') as f:
                    solutions = json.load(f)
            except Exception as e:
                QMessageBox.critical(None, "错误", f"读取方案文件失败:\n{str(e)}")
                return
            
            # 重命名分组
            if old_name in solutions:
                solutions[new_name] = solutions.pop(old_name)
                
                with open(self.solutions_file, 'w', encoding='utf-8') as f:
                    json.dump(solutions, f, ensure_ascii=False, indent=4)
                
                # 更新树形视图中的分组名称
                item.setText(0, new_name)
                
                # 更新状态栏
                self.update_status(f"已重命名分组: {old_name} -> {new_name}", "success", auto_clear=True, clear_after=3000)
                
                QMessageBox.information(
                    None,
                    "成功",
                    f"已将分组 '{old_name}' 重命名为 '{new_name}'。"
                )
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"重命名分组时发生错误:\n{str(e)}")

    def rename_solution(self, item):
        """重命名查询方案"""
        try:
            # 获取新的方案名称
            new_name, ok = QInputDialog.getText(
                None,
                "重命名方案",
                "请输入新的方案名称:",
                text=item.text(0)
            )
            
            if not ok or not new_name.strip():
                return  # 用户取消或输入为空
            
            old_name = item.text(0)
            group_name = item.parent().text(0)
            
            # 检查新名称是否已存在
            parent = item.parent()
            for i in range(parent.childCount()):
                if parent.child(i).text(0) == new_name:
                    QMessageBox.warning(
                        None,
                        "警告",
                        f"方案 '{new_name}' 已存在。"
                    )
                    return
            
            # 读取方案文件
            if not os.path.exists(self.solutions_file):
                QMessageBox.warning(None, "警告", "方案文件不存在。")
                return
            
            try:
                with open(self.solutions_file, 'r', encoding='utf-8') as f:
                    solutions = json.load(f)
            except Exception as e:
                QMessageBox.critical(None, "错误", f"读取方案文件失败:\n{str(e)}")
                return
            
            # 重命名方案
            if group_name in solutions and old_name in solutions[group_name]:
                solutions[group_name][new_name] = solutions[group_name].pop(old_name)
                
                with open(self.solutions_file, 'w', encoding='utf-8') as f:
                    json.dump(solutions, f, ensure_ascii=False, indent=4)
                
                # 更新树形视图中的方案名称
                item.setText(0, new_name)
                
                # 更新状态栏
                self.update_status(f"已重命名方案: {old_name} -> {new_name}", "success", auto_clear=True, clear_after=3000)
                
                QMessageBox.information(
                    None,
                    "成功",
                    f"已将方案 '{old_name}' 重命名为 '{new_name}'。"
                )
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"重命名方案时发生错误:\n{str(e)}")

    def on_solution_double_clicked(self, item, column):
        """处理方案双击事件"""
        try:
            # 检查是否是方案项（非分组项）
            if item.parent() is None:
                return  # 如果是分组项，不处理
            
            # 获取方案名称和分组名称
            solution_name = item.text(0)
            group_name = item.parent().text(0)
            
            # 读取方案文件
            if not os.path.exists(self.solutions_file):
                QMessageBox.warning(
                    None,
                    "警告",
                    "方案文件不存在。"
                )
                return
            
            try:
                with open(self.solutions_file, 'r', encoding='utf-8') as f:
                    solutions = json.load(f)
            except Exception as e:
                QMessageBox.critical(
                    None,
                    "错误",
                    f"读取方案文件失败:\n{str(e)}"
                )
                return
            
            # 检查分组和方案是否存在
            if group_name not in solutions or solution_name not in solutions[group_name]:
                QMessageBox.warning(
                    None,
                    "警告",
                    f"方案 '{solution_name}' 不存在。"
                )
                return
            
            # 获取方案数据
            solution = solutions[group_name][solution_name]
            
            # 加载方案
            self.load_solution(solution)
            
            # 更新状态栏
            self.update_status(f"已加载方案: {solution_name}", "success", auto_clear=True, clear_after=3000)
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"加载方案时发生错误:\n{str(e)}")

    def save_solution(self):
        """保存当前的查询方案"""
        try:
            # 获取当前SQL查询
            sql_query = self.txt_query.toPlainText().strip()
            if not sql_query:
                QMessageBox.warning(None, "警告", "请先编写SQL查询语句。")
                self.update_status("保存失败：缺少SQL查询", "warning", auto_clear=True, clear_after=3000)
                return
            
            # 检查是否有表格
            if not self.tables:
                QMessageBox.warning(None, "警告", "请先添加数据源。")
                self.update_status("保存失败：缺少数据源", "warning", auto_clear=True, clear_after=3000)
                return
            
            # 创建保存方案对话框
            dialog = QDialog()
            dialog.setWindowTitle("保存查询方案")
            dialog.setMinimumWidth(400)
            
            layout = QVBoxLayout(dialog)
            
            # 方案名称输入
            layout.addWidget(QLabel("方案名称:"))
            solution_name_input = QLineEdit()
            layout.addWidget(solution_name_input)
            
            # 方案分组选择
            layout.addWidget(QLabel("选择分组:"))
            group_combo = QComboBox()
            
            # 添加现有分组
            groups = []
            for i in range(self.solutions_tree.topLevelItemCount()):
                group_name = self.solutions_tree.topLevelItem(i).text(0)
                groups.append(group_name)
                group_combo.addItem(group_name)
            
            # 如果没有分组，添加默认分组
            if not groups:
                default_group = "默认分组"
                group_combo.addItem(default_group)
            
            layout.addWidget(group_combo)
            
            # 按钮区域
            btn_layout = QHBoxLayout()
            btn_ok = QPushButton("保存")
            btn_cancel = QPushButton("取消")
            
            btn_ok.clicked.connect(dialog.accept)
            btn_cancel.clicked.connect(dialog.reject)
            
            btn_layout.addWidget(btn_ok)
            btn_layout.addWidget(btn_cancel)
            layout.addLayout(btn_layout)
            
            # 显示对话框
            if dialog.exec() != QDialog.DialogCode.Accepted:
                self.update_status("保存已取消", "info", auto_clear=True, clear_after=3000)
                return  # 用户取消
            
            # 获取用户输入
            solution_name = solution_name_input.text().strip()
            if not solution_name:
                QMessageBox.warning(None, "警告", "方案名称不能为空。")
                self.update_status("保存失败：方案名称为空", "warning", auto_clear=True, clear_after=3000)
                return
            
            group_name = group_combo.currentText()
            
            # 读取当前方案文件
            solutions = {}
            if os.path.exists(self.solutions_file):
                try:
                    with open(self.solutions_file, 'r', encoding='utf-8') as f:
                        solutions = json.load(f)
                except Exception as e:
                    self.update_status(f"读取方案文件失败: {str(e)}", "warning")
                    pass  # 如果读取失败，使用空字典
            
            # 确保分组存在
            if group_name not in solutions:
                solutions[group_name] = {}
            
            # 检查方案名称是否已存在
            if solution_name in solutions[group_name]:
                reply = QMessageBox.question(
                    None,
                    "方案已存在",
                    f"方案 '{solution_name}' 已存在，是否覆盖?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply != QMessageBox.StandardButton.Yes:
                    self.update_status("保存已取消：用户选择不覆盖", "info", auto_clear=True, clear_after=3000)
                    return  # 用户不覆盖
            
            # 创建方案数据 - 增强数据完整性检查
            solution_data = {
                "sql_query": sql_query,
                "tables": self.tables.copy(),  # 使用副本避免意外修改
                "created_time": datetime.now().isoformat(),
                "table_count": len(self.tables)
            }
            
            # 保存方案 - 增强文件操作错误处理
            try:
                solutions[group_name][solution_name] = solution_data
                # 创建备份（如果原文件存在）
                backup_created = False
                if os.path.exists(self.solutions_file):
                    backup_path = self.solutions_file + '.backup'
                    try:
                        import shutil
                        shutil.copy2(self.solutions_file, backup_path)
                        backup_created = True
                    except Exception:
                        pass  # 备份失败不影响主流程
                
                # 保存更新后的方案文件
                with open(self.solutions_file, 'w', encoding='utf-8') as f:
                    json.dump(solutions, f, ensure_ascii=False, indent=4)
                
                # 删除备份文件（保存成功后）
                if backup_created:
                    try:
                        os.remove(backup_path)
                    except Exception:
                        pass
                        
            except Exception as e:
                self.update_status(f"保存方案文件失败: {str(e)}", "error")
                QMessageBox.critical(None, "错误", f"保存方案文件失败:\n{str(e)}")
                return
            
            # 更新树形视图
            found_group = False
            for i in range(self.solutions_tree.topLevelItemCount()):
                group_item = self.solutions_tree.topLevelItem(i)
                if group_item.text(0) == group_name:
                    found_group = True
                    
                    # 检查方案是否已存在于树形视图中
                    found_solution = False
                    for j in range(group_item.childCount()):
                        if group_item.child(j).text(0) == solution_name:
                            found_solution = True
                            break
                    
                    # 如果方案不存在，添加到树形视图
                    if not found_solution:
                        solution_item = QTreeWidgetItem([solution_name])
                        group_item.addChild(solution_item)
                    
                    break
            
            # 如果分组不存在于树形视图中，添加分组和方案
            if not found_group:
                group_item = QTreeWidgetItem([group_name])
                group_item.setFont(0, QFont(QApplication.font().family(), QApplication.font().pointSize(), QFont.Weight.Bold))
                self.solutions_tree.addTopLevelItem(group_item)
                
                solution_item = QTreeWidgetItem([solution_name])
                group_item.addChild(solution_item)
                
                # 展开新添加的分组
                group_item.setExpanded(True)
            
            # 更新状态栏
            self.update_status(f"已保存方案: {solution_name}", "success", auto_clear=True, clear_after=3000)
            
            # 保存当前方案引用
            self.current_solution = {
                "name": solution_name,
                "group": group_name,
                "data": solution_data
            }
            
            QMessageBox.information(
                None,
                "成功",
                f"已保存方案 '{solution_name}'。"
            )
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"保存方案时发生错误:\n{str(e)}")

    def load_solution(self, solution, dialog=None):
        """加载选中的查询方案"""
        try:
            # 清空当前表格列表
            self.table_tree.clear()
            self.tables = {}
            self.table_count = 0
            
            # 设置SQL查询
            self.txt_query.setPlainText(solution["sql_query"])
            

            
            # 加载表格
            # 检查tables是否为列表格式（旧格式）或字典格式（新格式）
            if isinstance(solution["tables"], list):
                # 旧格式：列表格式 [[alias, filename, filepath], ...]
                for table_info in solution["tables"]:
                    if len(table_info) >= 3:
                        alias, file_name, file_path = table_info[:3]
                        # 检查文件是否存在
                        if not os.path.exists(file_path):
                            QMessageBox.warning(
                                None,
                                "警告",
                                f"文件不存在: {file_path}\n该表格将被跳过。"
                            )
                            continue
                        
                        # 尝试读取文件获取表结构
                        try:
                            # 统一使用 read_data_file 以复用编码/引擎与错误处理逻辑
                            df = self.read_data_file(file_path, nrows=1)
                            if df is None or not hasattr(df, 'columns'):
                                raise Exception(f"无法读取文件: {file_path}")
                            
                            # 生成表结构预览
                            columns = df.columns.tolist()
                            if len(columns) > 3:
                                structure_preview = f"{', '.join(columns[:3])}... (共{len(columns)}列)"
                            else:
                                structure_preview = f"{', '.join(columns)}"
                            
                            # 添加到界面
                            self.tables[alias] = file_path
                            item = QTreeWidgetItem([alias, file_name, file_path, structure_preview])
                            self.table_tree.addTopLevelItem(item)
                            self.table_count += 1
                        except Exception as e:
                            QMessageBox.warning(
                                None,
                                "警告",
                                f"读取文件 {file_path} 失败:\n{str(e)}\n该表格将被跳过。"
                            )
            else:
                # 新格式：字典格式 {alias: filepath, ...}
                for alias, file_path in solution["tables"].items():
                    # 检查文件是否存在
                    if not os.path.exists(file_path):
                        QMessageBox.warning(
                            None,
                            "警告",
                            f"文件不存在: {file_path}\n该表格将被跳过。"
                        )
                        continue
                    
                    # 获取文件名
                    file_name = os.path.basename(file_path)
                    
                    # 尝试读取文件获取表结构
                    try:
                        # 统一使用 read_data_file 以复用编码/引擎与错误处理逻辑
                        df = self.read_data_file(file_path, nrows=1)
                        if df is None or not hasattr(df, 'columns'):
                            raise Exception(f"无法读取文件: {file_path}")

                        # 生成表结构预览
                        columns = df.columns.tolist()
                        if len(columns) > 3:
                            structure_preview = f"{', '.join(columns[:3])}... (共{len(columns)}列)"
                        else:
                            structure_preview = f"{', '.join(columns)}"
                        
                        # 添加到界面
                        self.tables[alias] = file_path
                        item = QTreeWidgetItem([alias, file_name, file_path, structure_preview])
                        self.table_tree.addTopLevelItem(item)
                        self.table_count += 1
                    except Exception as e:
                        QMessageBox.warning(
                            None,
                            "警告",
                            f"读取文件 {file_path} 失败:\n{str(e)}\n该表格将被跳过。"
                        )
            
            # 如果是从对话框中加载的方案，关闭对话框
            if dialog is not None:
                dialog.accept()
            
            # 更新状态栏
            self.update_status(f"已加载方案，包含 {self.table_count} 个表格", "success", auto_clear=True, clear_after=3000)
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"加载方案时发生错误:\n{str(e)}")

    def show_solutions_context_menu(self, position):
        """显示方案列表的右键菜单"""
        try:
            # 获取点击位置的项
            item = self.solutions_tree.itemAt(position)
            
            # 创建右键菜单
            menu = QMenu(self.solutions_tree)
            
            # 设置菜单样式，使其更美观
            menu_style = """
                QMenu {
                    background-color: {theme.BACKGROUND};
                    border: 1px solid {theme.BORDER};
                    border-radius: 3px;
                    padding: 2px 1px;
                    margin: 0px;
                    /* box-shadow removed for Qt compatibility */
                    border: 1px solid {theme.BORDER_MUTED};
                    padding-top: 3px;
                    background: {theme.GRADIENT_BUTTON};
                }
                QMenu::item {
                    padding: 4px 8px;
                    border: none;
                    border-radius: 2px;
                    margin: 1px 2px;
                    color: {theme.TEXT_PRIMARY};
                    font-size: 12px;
                    min-width: 80px;
                    font-weight: normal;
                    text-align: left;
                }
                QMenu::item:selected {
                    background: {theme.GRADIENT_PRIMARY};
                    color: white;
                    font-weight: 600;
                }
                QMenu::separator {
                    height: 1px;
                    background-color: {theme.BORDER};
                    margin: 2px 3px;
                }
            """
            menu.setStyleSheet(menu_style)
            
            # 如果点击在空白处，只显示添加分组选项
            if item is None:
                add_group_action = menu.addAction("添加分组")
                add_group_action.triggered.connect(self.add_solution_group)
            
            # 如果点击在分组上
            elif item.parent() is None:
                # 添加分组相关操作
                add_group_action = menu.addAction("添加分组")
                add_group_action.triggered.connect(self.add_solution_group)
                
                menu.addSeparator()
                
                rename_group_action = menu.addAction("重命名分组")
                rename_group_action.triggered.connect(lambda: self.rename_solution_group(item))
                
                # 只有当分组为空时才允许删除
                if item.childCount() == 0:
                    delete_group_action = menu.addAction("删除分组")
                    delete_group_action.triggered.connect(lambda: self.delete_solution_dialog(item))
            
            # 如果点击在方案上
            else:
                rename_solution_action = menu.addAction("重命名方案")
                rename_solution_action.triggered.connect(lambda: self.rename_solution(item))
                
                menu.addSeparator()
                
                delete_solution_action = menu.addAction("删除方案")
                delete_solution_action.triggered.connect(lambda: self.delete_solution_dialog(item))
            
            # 显示菜单
            menu.exec(self.solutions_tree.viewport().mapToGlobal(position))
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"显示右键菜单时发生错误:\n{str(e)}")

    def delete_solution_dialog(self, item):
        """显示删除查询方案的对话框
        
        Args:
            item: 要删除的方案或分组项
        """
        try:
            # 获取当前选中的项
            selected_items = self.solutions_tree.selectedItems()
            if not selected_items:
                QMessageBox.warning(None, "警告", "请先选择要删除的方案。")
                return
            
            # 获取选中项
            selected_item = selected_items[0]
            
            # 判断是分组还是方案
            if selected_item.parent() is None:
                # 选中的是分组
                group_name = selected_item.text(0)
                
                # 确认是否删除分组
                reply = QMessageBox.question(
                    None,
                    "确认删除",
                    f"确定要删除分组 '{group_name}' 及其所有方案吗?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                
                if reply != QMessageBox.StandardButton.Yes:
                    return  # 用户取消
                
                # 读取方案文件
                if not os.path.exists(self.solutions_file):
                    QMessageBox.warning(None, "警告", "方案文件不存在。")
                    return
                
                try:
                    with open(self.solutions_file, 'r', encoding='utf-8') as f:
                        solutions = json.load(f)
                except Exception as e:
                    QMessageBox.critical(None, "错误", f"读取方案文件失败:\n{str(e)}")
                    return
                
                # 删除分组
                if group_name in solutions:
                    del solutions[group_name]
                    
                    with open(self.solutions_file, 'w', encoding='utf-8') as f:
                        json.dump(solutions, f, ensure_ascii=False, indent=4)
                    
                    # 从树形视图中移除分组
                    root = self.solutions_tree.invisibleRootItem()
                    root.removeChild(selected_item)
                    
                    # 更新状态栏
                    self.update_status(f"已删除分组: {group_name}", "success", auto_clear=True, clear_after=3000)
                    
                    QMessageBox.information(
                        None,
                        "成功",
                        f"已删除分组 '{group_name}' 及其所有方案。"
                    )
                
            else:
                # 选中的是方案
                solution_name = selected_item.text(0)
                group_name = selected_item.parent().text(0)
                
                # 确认是否删除方案
                reply = QMessageBox.question(
                    None,
                    "确认删除",
                    f"确定要删除方案 '{solution_name}' 吗?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                
                if reply != QMessageBox.StandardButton.Yes:
                    return  # 用户取消
                
                # 读取方案文件
                if not os.path.exists(self.solutions_file):
                    QMessageBox.warning(None, "警告", "方案文件不存在。")
                    return
                
                try:
                    with open(self.solutions_file, 'r', encoding='utf-8') as f:
                        solutions = json.load(f)
                except Exception as e:
                    QMessageBox.critical(None, "错误", f"读取方案文件失败:\n{str(e)}")
                    return
                
                # 删除方案
                if group_name in solutions and solution_name in solutions[group_name]:
                    del solutions[group_name][solution_name]
                    
                    # 如果分组为空，询问是否删除分组
                    if not solutions[group_name]:
                        reply = QMessageBox.question(
                            None,
                            "分组为空",
                            f"分组 '{group_name}' 已没有方案，是否同时删除该分组?",
                            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                        )
                        
                        if reply == QMessageBox.StandardButton.Yes:
                            del solutions[group_name]
                            
                            # 从树形视图中移除分组
                            root = self.solutions_tree.invisibleRootItem()
                            root.removeChild(selected_item.parent())
                        else:
                            # 只从树形视图中移除方案
                            selected_item.parent().removeChild(selected_item)
                    else:
                        # 从树形视图中移除方案
                        selected_item.parent().removeChild(selected_item)
                    
                    with open(self.solutions_file, 'w', encoding='utf-8') as f:
                        json.dump(solutions, f, ensure_ascii=False, indent=4)
                    
                    # 更新状态栏
                    self.update_status(f"已删除方案: {solution_name}", "success", auto_clear=True, clear_after=3000)
                    
                    QMessageBox.information(
                        None,
                        "成功",
                        f"已删除方案 '{solution_name}'。"
                    )
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"删除方案时发生错误:\n{str(e)}")

    def on_item_changed(self, item, column):
        """处理项目变更事件"""
        try:
            # 获取项目的父项（分组）
            parent = item.parent()
            if parent is None:
                return  # 如果是分组项，不处理
            
            # 获取项目的文本
            text = item.text(column)
            
            # 获取方案文件
            if not os.path.exists(self.solutions_file):
                QMessageBox.warning(None, "警告", "方案文件不存在。")
                return
            
            try:
                with open(self.solutions_file, 'r', encoding='utf-8') as f:
                    solutions = json.load(f)
            except Exception as e:
                QMessageBox.critical(None, "错误", f"读取方案文件失败:\n{str(e)}")
                return
            
            # 更新方案名称
            group_name = parent.text(0)
            if group_name in solutions:
                solution_name = item.text(0)
                solutions[group_name][solution_name] = solutions[group_name].pop(text)
                item.setText(0, text)
            
            with open(self.solutions_file, 'w', encoding='utf-8') as f:
                json.dump(solutions, f, ensure_ascii=False, indent=4)
            
            # 更新状态栏
            self.update_status(f"已重命名方案: {text}", "success", auto_clear=True, clear_after=3000)
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"处理项目变更时发生错误:\n{str(e)}")

    def dropEvent(self, event):
        """重写拖放事件处理，保存拖放后的顺序"""
        # 调用父类方法处理拖放
        super().dropEvent(event)
        
        # 保存新的顺序
        self.save_solutions_order()
        
    def save_solutions_order(self):
        """保存方案和分组的顺序到solutions.json文件"""
        try:
            # 读取当前方案文件
            if not os.path.exists(self.solutions_file):
                return
            
            try:
                with open(self.solutions_file, 'r', encoding='utf-8') as f:
                    solutions = json.load(f)
            except Exception as e:
                QMessageBox.critical(None, "错误", f"读取方案文件失败:\n{str(e)}")
                return
            
            # 创建一个新的有序字典来保存排序后的方案
            from collections import OrderedDict
            ordered_solutions = OrderedDict()
            
            # 首先创建所有分组，确保分组顺序正确
            for i in range(self.solutions_tree.topLevelItemCount()):
                group_item = self.solutions_tree.topLevelItem(i)
                group_name = group_item.text(0)
                ordered_solutions[group_name] = OrderedDict()
            
            # 创建一个平面字典，包含所有方案及其数据
            all_solutions = {}
            for group_name, group_solutions in solutions.items():
                for solution_name, solution_data in group_solutions.items():
                    all_solutions[solution_name] = solution_data
            
            # 遍历树形视图中的分组和方案，按顺序添加到有序字典中
            for i in range(self.solutions_tree.topLevelItemCount()):
                group_item = self.solutions_tree.topLevelItem(i)
                group_name = group_item.text(0)
                
                # 遍历分组下的所有方案
                for j in range(group_item.childCount()):
                    solution_item = group_item.child(j)
                    solution_name = solution_item.text(0)
                    
                    # 如果方案存在于平面字典中，添加到当前分组
                    if solution_name in all_solutions:
                        ordered_solutions[group_name][solution_name] = all_solutions[solution_name]
            
            # 保存有序方案到文件
            with open(self.solutions_file, 'w', encoding='utf-8') as f:
                json.dump(ordered_solutions, f, ensure_ascii=False, indent=4)
                
            # 更新状态栏
            self.update_status("已保存方案顺序", "success", auto_clear=True, clear_after=3000)
            
        except Exception as e:
            QMessageBox.critical(None, "错误", f"保存方案顺序时发生错误:\n{str(e)}")
    

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Sexcel()
    window.show()
    sys.exit(app.exec())
