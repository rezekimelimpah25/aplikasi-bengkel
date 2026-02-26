import sqlite3

db = sqlite3.connect("database.db")
cursor = db.cursor()

try:
    cursor.execute("ALTER TABLE orders ADD COLUMN tukang TEXT")
    print("✅ Kolom tukang BERHASIL ditambahkan")
except Exception as e:
    print("⚠️ INFO:", e)

db.commit()
db.close()
