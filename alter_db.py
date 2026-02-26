import sqlite3
import os

db_path = os.path.abspath("database.db")
print("ALTER DB:", db_path)

db = sqlite3.connect(db_path)
db.execute("ALTER TABLE orders ADD COLUMN tukang TEXT")
db.commit()
db.close()

print("Kolom tukang berhasil ditambahkan")
