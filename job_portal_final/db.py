"""MySQL repository. All user values are parameterized; table/column names are fixed by service code."""
import os
from decimal import Decimal

class Store:
    def __init__(self, conn):
        self.conn = conn
    def all(self, sql, values=()):
        with self.conn.cursor(dictionary=True) as cur:
            cur.execute(sql, tuple(values))
            return [self.convert(row) for row in cur.fetchall()]
    def one(self, sql, values=()):
        with self.conn.cursor(dictionary=True) as cur:
            cur.execute(sql, tuple(values))
            row = cur.fetchone()
            return self.convert(row) if row else None
    def execute(self, sql, values=()):
        with self.conn.cursor() as cur:
            cur.execute(sql, tuple(values))
            return cur.rowcount
    def insert(self, table, data):
        cols = ", ".join(f"`{col}`" for col in data)
        marks = ", ".join(["%s"] * len(data))
        self.execute(f"INSERT INTO `{table}` ({cols}) VALUES ({marks})", data.values())
    def update(self, table, data, key, value):
        cols = ", ".join(f"`{col}`=%s" for col in data)
        self.execute(f"UPDATE `{table}` SET {cols} WHERE `{key}`=%s", [*data.values(),value])
    @staticmethod
    def convert(row):
        return {k: float(v) if isinstance(v, Decimal) else v for k,v in row.items()}

def connect():
    import mysql.connector
    return mysql.connector.connect(host=os.getenv("DB_HOST","127.0.0.1"),
      port=int(os.getenv("DB_PORT","3306")), user=os.getenv("DB_USER","placement_app"),
      password=os.getenv("DB_PASSWORD",""), database=os.getenv("DB_NAME","placement_crm"),
      charset="utf8mb4", connection_timeout=5, autocommit=False)
