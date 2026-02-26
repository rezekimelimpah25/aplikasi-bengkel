import sqlite3

db = sqlite3.connect("database.db")
db.execute("""
CREATE TABLE IF NOT EXISTS upah_bayar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER,
    tukang_id INTEGER,
    tanggal TEXT,
    jumlah INTEGER,
    keterangan TEXT
)
""")
db.commit()
db.close()

print("Tabel upah_bayar siap")
