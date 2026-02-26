import sqlite3

db = sqlite3.connect("database.db")
db.execute("ALTER TABLE orders ADD COLUMN kode_order TEXT")
db.commit()
db.close()

print("kolom kode_order ditambahkan")
