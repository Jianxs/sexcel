import pandas as pd
from PyQt6.QtCore import Qt, QAbstractTableModel


class PandasModel(QAbstractTableModel):
    """Pandas DataFrame 表格模型"""
    
    def __init__(self, data: pd.DataFrame, parent=None):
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
    
    def sort(self, column, order=Qt.SortOrder.AscendingOrder):
        """排序功能"""
        col_name = self._data.columns[column]
        ascending = (order == Qt.SortOrder.AscendingOrder)
        self.layoutAboutToBeChanged.emit()
        self._data = self._data.sort_values(by=col_name, ascending=ascending)
        self.layoutChanged.emit()
