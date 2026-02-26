import sqlite3

db = sqlite3.connect("database.db")

db.execute("DROP TABLE IF EXISTS tukang")

db.execute("""
CREATE TABLE tukang (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nama TEXT,
    tgl_lahir TEXT,
    no_hp TEXT,
    alamat TEXT,
    tgl_masuk TEXT
)
""")

db.commit()
db.close()

print("Tabel tukang berhasil dibuat ulang")
