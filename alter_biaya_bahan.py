import sqlite3

db = sqlite3.connect("database.db")
db.execute("ALTER TABLE orders ADD COLUMN biaya_bahan INTEGER DEFAULT 0")
db.commit()
db.close()

print("Kolom biaya_bahan ditambahkan")
