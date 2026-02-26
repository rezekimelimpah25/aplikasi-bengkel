import sqlite3

db = sqlite3.connect("database.db")
db.execute("ALTER TABLE orders ADD COLUMN status_upah TEXT DEFAULT 'BELUM'")
db.commit()
db.close()

print("Kolom upah_tukang ditambahkan")
