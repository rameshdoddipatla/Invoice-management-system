"""SQLite connection and tables. Money is stored as TEXT to stay exact."""
import sqlite3
from pathlib import Path
from flask import g

PATH = Path(__file__).parent / "instance" / "invoices.db"
FIELDS = ["vendor_name", "invoice_number", "invoice_date", "due_date", "po_number",
          "currency", "subtotal", "tax_amount", "total_amount"]
ITEM_FIELDS = ["description", "quantity", "unit_price", "amount"]

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS uploads(id INTEGER PRIMARY KEY, original_name TEXT,
  stored_name TEXT, sha256 TEXT, local_text TEXT, ai_json TEXT,
  uploaded_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS invoices(id INTEGER PRIMARY KEY, upload_id INTEGER REFERENCES uploads,
  {", ".join(f + " TEXT" for f in FIELDS)},
  checked INTEGER DEFAULT 0, status TEXT, decision TEXT DEFAULT 'Pending');
CREATE TABLE IF NOT EXISTS line_items(id INTEGER PRIMARY KEY, invoice_id INTEGER REFERENCES invoices,
  {", ".join(f + " TEXT" for f in ITEM_FIELDS)});
CREATE TABLE IF NOT EXISTS verification_results(id INTEGER PRIMARY KEY,
  invoice_id INTEGER REFERENCES invoices, severity TEXT, kind TEXT, message TEXT);
"""

def get():
    """One connection per web request."""
    if "db" not in g:
        PATH.parent.mkdir(exist_ok=True)
        g.db = sqlite3.connect(PATH)
        g.db.row_factory = sqlite3.Row
        g.db.executescript(SCHEMA)
    return g.db

def close(_error=None):
    conn = g.pop("db", None)
    if conn:
        conn.close()
