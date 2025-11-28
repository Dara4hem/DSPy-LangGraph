"""
SQLite database access and schema introspection tools.
Provides safe query execution and schema information for the Northwind database.
"""
import sqlite3
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass


@dataclass
class QueryResult:
    """Result of a SQL query execution."""
    columns: List[str]
    rows: List[Tuple]
    error: Optional[str] = None
    success: bool = True


class SQLiteTool:
    """Tool for interacting with SQLite database."""
    
    def __init__(self, db_path: str = "data/northwind.sqlite"):
        self.db_path = db_path
        self._connection = None
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get or create database connection."""
        if self._connection is None:
            self._connection = sqlite3.connect(self.db_path)
            self._connection.row_factory = sqlite3.Row
        return self._connection
    
    def get_schema(self) -> Dict[str, List[Dict[str, str]]]:
        """
        Get database schema for all tables.
        Returns: {table_name: [{'name': col_name, 'type': col_type}, ...]}
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Get all table names
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        tables = [row[0] for row in cursor.fetchall()]
        
        schema = {}
        for table in tables:
            cursor.execute(f"PRAGMA table_info('{table}')")
            columns = []
            for row in cursor.fetchall():
                columns.append({
                    'name': row[1],
                    'type': row[2],
                    'notnull': row[3],
                    'pk': row[5]
                })
            schema[table] = columns
        
        return schema
    
    def get_schema_text(self) -> str:
        """
        Get schema as formatted text for LLM consumption.
        Returns a compact schema description.
        """
        schema = self.get_schema()
        lines = []
        
        for table, columns in schema.items():
            col_strs = []
            for col in columns:
                pk_marker = " PRIMARY KEY" if col['pk'] else ""
                col_strs.append(f"{col['name']} {col['type']}{pk_marker}")
            
            lines.append(f"{table}({', '.join(col_strs)})")
        
        return "\n".join(lines)
    
    def execute_query(self, sql: str, params: Optional[Tuple] = None) -> QueryResult:
        """
        Execute a SQL query safely.
        Returns QueryResult with columns, rows, and any errors.
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            if params:
                cursor.execute(sql, params)
            else:
                cursor.execute(sql)
            
            # Get column names
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            
            # Fetch all rows
            rows = cursor.fetchall()
            
            # Convert Row objects to tuples
            rows = [tuple(row) for row in rows]
            
            return QueryResult(
                columns=columns,
                rows=rows,
                success=True
            )
        
        except Exception as e:
            return QueryResult(
                columns=[],
                rows=[],
                error=str(e),
                success=False
            )
    
    def get_sample_data(self, table: str, limit: int = 3) -> QueryResult:
        """Get sample rows from a table."""
        sql = f'SELECT * FROM "{table}" LIMIT ?'
        return self.execute_query(sql, (limit,))
    
    def test_connection(self) -> bool:
        """Test if database connection works."""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            return True
        except Exception:
            return False
    
    def close(self):
        """Close database connection."""
        if self._connection:
            self._connection.close()
            self._connection = None
    
    def __enter__(self):
        """Context manager support."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager cleanup."""
        self.close()


# Singleton instance
_db_tool_instance = None

def get_db_tool(db_path: str = "data/northwind.sqlite") -> SQLiteTool:
    """Get or create a database tool instance."""
    global _db_tool_instance
    if _db_tool_instance is None:
        _db_tool_instance = SQLiteTool(db_path)
    return _db_tool_instance

