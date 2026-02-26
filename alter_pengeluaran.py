import sqlite3

db = sqlite3.connect("database.db")

db.execute("""
CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nama TEXT,
    produk TEXT,
    mobil TEXT,
    harga INTEGER,
    dp INTEGER,
    tukang TEXT,
    upah_tukang INTEGER,
    tgl_masuk TEXT
);

""")

db.commit()
db.close()

print("✅ Tabel pengeluaran siap")
