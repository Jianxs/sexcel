import os
import pandas as pd
import duckdb
from typing import Dict, Optional, Tuple
from ..utils.logger import get_logger

logger = get_logger()


class DataCache:
    """LRU 数据缓存管理器"""
    
    def __init__(self, max_size: int = 10):
        self._cache: Dict[str, dict] = {}
        self._access_order: list = []
        self.max_size = max_size
    
    def get(self, file_path: str) -> Optional[pd.DataFrame]:
        """获取缓存的数据"""
        if file_path not in self._cache:
            return None
        
        # 更新访问顺序
        self._access_order.remove(file_path)
        self._access_order.append(file_path)
        
        cached = self._cache[file_path]
        mtime = os.path.getmtime(file_path)
        
        if cached.get("mtime") == mtime:
            logger.debug(f"缓存命中: {file_path}")
            return cached["df"]
        
        logger.debug(f"缓存过期: {file_path}")
        return None
    
    def put(self, file_path: str, df: pd.DataFrame):
        """添加数据到缓存"""
        if len(self._cache) >= self.max_size:
            # 淘汰最久未访问的
            oldest = self._access_order.pop(0)
            del self._cache[oldest]
            logger.debug(f"缓存淘汰: {oldest}")
        
        mtime = os.path.getmtime(file_path)
        self._cache[file_path] = {"mtime": mtime, "df": df}
        self._access_order.append(file_path)
        logger.debug(f"缓存添加: {file_path}")


class DataManager:
    """数据管理器 - 负责文件读取、缓存和 DuckDB 连接"""
    
    def __init__(self):
        self.conn = duckdb.connect()
        self.tables: Dict[str, str] = {}  # alias -> file_path
        self._cache = DataCache(max_size=10)
        self._table_count = 0
        logger.info("DataManager 初始化完成")
    
    def read_data_file(self, file_path: str, nrows: Optional[int] = None) -> pd.DataFrame:
        """读取数据文件并返回 DataFrame
        
        Args:
            file_path: 文件路径
            nrows: 读取的最大行数
            
        Returns:
            DataFrame
            
        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 文件格式不支持或为空
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"数据文件不存在: {file_path}")
        
        if not os.path.isfile(file_path):
            raise ValueError(f"路径不是有效的文件: {file_path}")
        
        file_ext = os.path.splitext(file_path)[1].lower()
        file_size = os.path.getsize(file_path)
        
        logger.info(f"读取文件: {file_path} ({file_size} bytes)")
        
        if file_ext == '.csv':
            return self._read_csv(file_path, nrows)
        elif file_ext in ['.xlsx', '.xls', '.xlsm']:
            return self._read_excel(file_path, nrows)
        else:
            raise ValueError(f"不支持的文件格式: {file_ext}")
    
    def _read_csv(self, file_path: str, nrows: Optional[int] = None) -> pd.DataFrame:
        """读取 CSV 文件"""
        encoding_attempts = ['utf-8', 'gbk', 'gb2312', 'gb18030', 'latin-1']
        last_error = None
        
        for encoding in encoding_attempts:
            try:
                df = pd.read_csv(file_path, encoding=encoding, nrows=nrows)
                if df.empty:
                    raise ValueError(f"CSV文件为空: {file_path}")
                logger.debug(f"CSV 读取成功，编码: {encoding}")
                return df
            except (UnicodeDecodeError, UnicodeError) as e:
                last_error = f"编码 {encoding} 失败: {str(e)}"
                continue
            except Exception as e:
                last_error = f"使用编码 {encoding} 读取失败: {str(e)}"
                continue
        
        raise Exception(f"无法读取CSV文件: {file_path}\n尝试的编码: {', '.join(encoding_attempts)}\n最后错误: {last_error}")
    
    def _read_excel(self, file_path: str, nrows: Optional[int] = None) -> pd.DataFrame:
        """读取 Excel 文件"""
        file_ext = os.path.splitext(file_path)[1].lower()
        engines = ['openpyxl'] if file_ext in ['.xlsx', '.xlsm'] else ['xlrd', 'openpyxl']
        last_error = None
        
        for engine in engines:
            try:
                df = pd.read_excel(file_path, engine=engine, nrows=nrows)
                if df.empty:
                    raise ValueError(f"Excel文件为空: {file_path}")
                logger.debug(f"Excel 读取成功，引擎: {engine}")
                return df
            except Exception as e:
                last_error = f"引擎 {engine} 失败: {str(e)}"
                continue
        
        raise Exception(f"无法读取Excel文件: {file_path}\n尝试的引擎: {', '.join(engines)}\n最后错误: {last_error}")
    
    def register_table(self, alias: str, file_path: str) -> pd.DataFrame:
        """注册表格到 DuckDB
        
        Args:
            alias: 表格别名
            file_path: 文件路径
            
        Returns:
            DataFrame
        """
        # 先尝试从缓存获取
        df = self._cache.get(file_path)
        
        if df is None:
            df = self.read_data_file(file_path)
            self._cache.put(file_path, df)
        
        # 注册到 DuckDB
        self.conn.register(alias, df)
        self.tables[alias] = file_path
        
        logger.info(f"表格注册成功: {alias} -> {file_path}")
        return df
    
    def execute_query(self, sql_query: str) -> pd.DataFrame:
        """执行 SQL 查询
        
        Args:
            sql_query: SQL 查询语句
            
        Returns:
            查询结果 DataFrame
            
        Raises:
            duckdb.Error: SQL 执行错误
        """
        logger.info(f"执行查询: {sql_query[:100]}...")
        try:
            result = self.conn.execute(sql_query).fetchdf()
            logger.info(f"查询完成，返回 {len(result)} 行")
            return result
        except duckdb.ParserException as e:
            logger.error(f"SQL 语法错误: {e}")
            raise
        except duckdb.BinderException as e:
            logger.error(f"SQL 绑定错误: {e}")
            raise
        except Exception as e:
            logger.error(f"查询执行错误: {e}")
            raise
    
    def remove_table(self, alias: str):
        """移除表格"""
        if alias in self.tables:
            del self.tables[alias]
            logger.info(f"表格移除: {alias}")
    
    def clear(self):
        """清理所有资源"""
        self.tables.clear()
        self._cache = DataCache(max_size=10)
        logger.info("DataManager 已清理")
    
    def close(self):
        """关闭连接"""
        if self.conn:
            self.conn.close()
            logger.info("DuckDB 连接已关闭")
