from flask import Flask, render_template, request, redirect
import sqlite3
from datetime import datetime
import os
import re


def format_no_hp(no_hp):
    if not no_hp:
        return ""

    # hapus spasi, strip, tanda aneh
    no_hp = re.sub(r"[^\d+]", "", no_hp)

    # kalau mulai 08 → +628
    if no_hp.startswith("08"):
        return "+62" + no_hp[1:]

    # kalau mulai 628 → +628
    if no_hp.startswith("628"):
        return "+" + no_hp

    # kalau sudah +62 → biarin
    if no_hp.startswith("+62"):
        return no_hp

    return no_hp


print("DB PATH:", os.path.abspath("database.db"))

app = Flask(__name__)


def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn


@app.route("/")
def menu():
    return render_template("menu.html")


@app.route("/order")
def order_list():
    db = get_db()
    db.row_factory = sqlite3.Row

    orders = db.execute(
        """
        SELECT
            o.id,
            o.tgl_masuk,
            o.nama_customer,
            o.no_hp,
            o.produk,
            o.mobil,
            o.harga,
            o.dp,
            o.tukang,
            o.upah_tukang,
            o.status,

            -- TOTAL BIAYA BAHAN
            IFNULL((
                SELECT SUM(p.nominal)
                FROM pengeluaran_order p
                WHERE p.order_id = o.id
            ), 0) AS total_biaya,

            -- TOTAL BAYAR UPAH
            IFNULL((
                SELECT SUM(u.jumlah)
                FROM upah_bayar u
                WHERE u.order_id = o.id
            ), 0) AS total_bayar_upah,

            -- STATUS UPAH
            CASE
                WHEN IFNULL((
                    SELECT SUM(u.jumlah)
                    FROM upah_bayar u
                    WHERE u.order_id = o.id
                ), 0) >= o.upah_tukang
                THEN 'LUNAS'
                ELSE 'BELUM'
            END AS status_upah,

            -- LABA BERSIH
            (
                o.harga
                - IFNULL((
                    SELECT SUM(p.nominal)
                    FROM pengeluaran_order p
                    WHERE p.order_id = o.id
                ), 0)
                - IFNULL((
                    SELECT SUM(u.jumlah)
                    FROM upah_bayar u
                    WHERE u.order_id = o.id
                ), 0)
            ) AS laba

        FROM orders o
        ORDER BY o.tgl_masuk DESC
    """
    ).fetchall()

    db.close()
    return render_template("order_list.html", orders=orders)


@app.route("/order/hapus/<int:id>")
def order_hapus(id):
    db = get_db()
    db.execute("DELETE FROM orders WHERE id = ?", (id,))
    db.commit()
    db.close()
    return redirect("/order")


@app.route("/order/edit/<int:id>", methods=["GET", "POST"])
def edit_order(id):
    conn = get_db()
    conn.row_factory = sqlite3.Row  # 🔥 wajib biar bisa order['kolom']
    cur = conn.cursor()

    # ambil data order
    order = cur.execute("SELECT * FROM orders WHERE id=?", (id,)).fetchone()

    if not order:
        conn.close()
        return "Order tidak ditemukan", 404

    # ambil daftar tukang
    tukang_list = cur.execute("SELECT nama FROM tukang").fetchall()

    if request.method == "POST":
        # 🔹 ambil data form
        nama_customer = request.form["nama_customer"]
        no_hp_raw = request.form["no_hp"]
        no_hp = format_no_hp(no_hp_raw)  # ✅ AUTO +62
        produk = request.form["produk"]
        mobil = request.form["mobil"]
        harga = request.form["harga"]
        dp = request.form["dp"]
        tukang = request.form["tukang"]
        upah_tukang = request.form["upah_tukang"]
        status = request.form["status"]
        # 🔹 update database
        cur.execute(
            """
            UPDATE orders SET
                nama_customer=?,
                no_hp=?,
                produk=?,
                mobil=?,
                harga=?,
                dp=?,
                tukang=?,
                upah_tukang=?,
                status=?
            WHERE id=?
        """,
            (
                nama_customer,
                no_hp,
                produk,
                mobil,
                harga,
                dp,
                tukang,
                upah_tukang,
                status,
                id,
            ),
        )

        conn.commit()
        conn.close()
        return redirect("/order")

    conn.close()
    return render_template("order_edit.html", order=order, tukang_list=tukang_list)


@app.route("/tukang", methods=["GET", "POST"])
def tukang():
    db = get_db()

    if request.method == "POST":
        tgl_lahir = request.form["tgl_lahir"]
        tahun_lahir = int(tgl_lahir.split("-")[0])
        umur = datetime.now().year - tahun_lahir

        db.execute(
            """
            INSERT INTO tukang
            (nama, tgl_lahir, no_hp, alamat, tgl_masuk)
            VALUES (?,?,?,?,?)
        """,
            (
                request.form["nama"],
                tgl_lahir,
                request.form["no_hp"],
                request.form["alamat"],
                request.form["tgl_masuk"],
            ),
        )
        db.commit()

    db.row_factory = sqlite3.Row
    tukang_raw = db.execute("SELECT * FROM tukang").fetchall()
    db.close()

    tukang = []
    for t in tukang_raw:
        data = dict(t)  # 🔑 ubah Row → dict
        tahun_lahir = int(data["tgl_lahir"].split("-")[0])
        data["umur"] = datetime.now().year - tahun_lahir
        tukang.append(data)

    return render_template("tukang.html", tukang=tukang)


@app.route("/tukang/hapus/<int:id>")
def tukang_hapus(id):
    db = get_db()

    # optional: cek apakah tukang dipakai di order
    dipakai = db.execute(
        "SELECT COUNT(*) FROM orders WHERE tukang = ?", (id,)
    ).fetchone()[0]

    if dipakai > 0:
        db.close()
        return "❌ Tukang masih dipakai di order, tidak bisa dihapus"

    db.execute("DELETE FROM tukang WHERE id = ?", (id,))
    db.commit()
    db.close()
    return redirect("/tukang")


@app.route("/tukang/edit/<int:id>", methods=["GET", "POST"])
def tukang_edit(id):
    db = get_db()
    db.row_factory = sqlite3.Row

    if request.method == "POST":
        db.execute(
            """
            UPDATE tukang SET
                nama = ?,
                tgl_lahir = ?,
                no_hp = ?,
                alamat = ?,
                tgl_masuk = ?
            WHERE id = ?
        """,
            (
                request.form["nama"],
                request.form["tgl_lahir"],
                request.form["no_hp"],
                request.form["alamat"],
                request.form["tgl_masuk"],
                id,
            ),
        )
        db.commit()
        db.close()
        return redirect("/tukang")

    tukang = db.execute("SELECT * FROM tukang WHERE id = ?", (id,)).fetchone()
    db.close()

    return render_template("tukang_edit.html", tukang=tukang)


@app.route("/upah/<int:order_id>", methods=["GET", "POST"])
def upah(order_id):
    db = get_db()

    # ==============================
    # PROSES BAYAR UPAH
    # ==============================
    if request.method == "POST":
        jumlah = int(request.form["jumlah"])

        # cek sisa upah saat ini
        cek = db.execute(
            """
            SELECT
                IFNULL(o.upah_tukang,0) - IFNULL(SUM(u.jumlah),0) AS sisa
            FROM orders o
            LEFT JOIN upah_bayar u ON o.id = u.order_id
            WHERE o.id = ?
            GROUP BY o.id
        """,
            (order_id,),
        ).fetchone()

        sisa = cek["sisa"]

        # ❌ validasi bayar melebihi sisa
        if jumlah > sisa:
            db.close()
            return "<script>alert('Jumlah bayar melebihi sisa upah!');history.back();</script>"

        # simpan pembayaran
        tanggal = datetime.now().strftime("%Y-%m-%d")
        db.execute(
            """
            INSERT INTO upah_bayar
            (order_id, tukang_id, tanggal, jumlah, keterangan)
            VALUES (?,?,?,?,?)
        """,
            (
                order_id,
                request.form["tukang_id"],
                tanggal,
                jumlah,
                request.form["keterangan"],
            ),
        )
        db.commit()

        # cek ulang sisa setelah bayar
        cek2 = db.execute(
            """
            SELECT
                IFNULL(o.upah_tukang,0) - IFNULL(SUM(u.jumlah),0) AS sisa
            FROM orders o
            LEFT JOIN upah_bayar u ON o.id = u.order_id
            WHERE o.id = ?
            GROUP BY o.id
        """,
            (order_id,),
        ).fetchone()

        # ✅ jika sisa = 0 → status LUNAS
        if cek2["sisa"] == 0:
            db.execute(
                """
                UPDATE orders
                SET status_upah = 'LUNAS'
                WHERE id = ?
            """,
                (order_id,),
            )
            db.commit()

    # ==============================
    # AMBIL DATA ORDER + REKAP
    # ==============================
    order = db.execute(
        """
        SELECT
            o.id,
            o.nama_customer,
            o.produk,
            o.tukang,
            IFNULL(o.upah_tukang,0) AS upah_tukang,
            IFNULL(SUM(u.jumlah),0) AS total_bayar,
            IFNULL(o.upah_tukang,0) - IFNULL(SUM(u.jumlah),0) AS sisa
        FROM orders o
        LEFT JOIN upah_bayar u ON o.id = u.order_id
        WHERE o.id = ?
        GROUP BY o.id
    """,
        (order_id,),
    ).fetchone()

    bayar = db.execute(
        """
        SELECT tanggal, jumlah, keterangan
        FROM upah_bayar
        WHERE order_id = ?
        ORDER BY tanggal
    """,
        (order_id,),
    ).fetchall()

    db.close()
    return render_template("upah.html", order=order, bayar=bayar)


@app.route("/upah/mingguan")
def upah_mingguan():
    db = get_db()
    data = db.execute(
        """
    SELECT tanggal, SUM(jumlah)
    FROM upah_bayar
    GROUP BY tanggal
    ORDER BY tanggal DESC
    """
    ).fetchall()
    db.close()
    return render_template("upah_mingguan.html", data=data)


@app.route("/pengeluaran", methods=["GET", "POST"])
def pengeluaran():
    db = get_db()

    if request.method == "POST":
        try:
            qty = float(request.form["qty"])

            # ===== HAPUS TITIK DARI FORMAT 5.000.000 =====
            harga_str = request.form["harga_satuan"].replace(".", "")
            harga = int(harga_str)

            total = int(qty * harga)

            db.execute(
                """
                INSERT INTO pengeluaran
                (tanggal, nama_barang, qty, satuan, harga_satuan, total_harga, keterangan)
                VALUES (?,?,?,?,?,?,?)
                """,
                (
                    request.form["tanggal"],
                    request.form["nama_barang"],
                    qty,
                    request.form["satuan"],
                    harga,
                    total,
                    request.form["keterangan"],
                ),
            )
            db.commit()

        except:
            pass  # supaya tidak crash kalau ada error input

    # ===== AMBIL DATA =====
    data = db.execute("SELECT * FROM pengeluaran ORDER BY id DESC").fetchall()

    # ===== HITUNG TOTAL KESELURUHAN =====
    total_semua = sum([row["total_harga"] for row in data]) if data else 0

    db.close()

    return render_template("pengeluaran.html", data=data, total_semua=total_semua)


@app.route("/order/tambah", methods=["GET", "POST"])
def order_tambah():
    db = get_db()
    db.row_factory = sqlite3.Row
    cur = db.cursor()

    # ambil daftar tukang
    tukang_list = cur.execute("SELECT nama FROM tukang").fetchall()

    if request.method == "POST":
        nama_customer = request.form["nama_customer"]
        no_hp_raw = request.form["no_hp"]
        no_hp = format_no_hp(no_hp_raw)  # 🔥 AUTO +62
        produk = request.form["produk"]
        mobil = request.form["mobil"]
        harga = request.form["harga"]
        dp = request.form["dp"]
        tukang = request.form["tukang"]
        upah_tukang = request.form["upah_tukang"]

        cur.execute(
            """
            INSERT INTO orders
            (tgl_masuk, nama_customer, no_hp, produk, mobil, harga, dp, tukang, upah_tukang, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                nama_customer,
                no_hp,
                produk,
                mobil,
                harga,
                dp,
                tukang,
                upah_tukang,
                "Baru",
            ),
        )

        order_id = cur.lastrowid  # 🔥 ambil id terakhir

        kode = f"CSB{datetime.now().year}{order_id:03d}"

        cur.execute(
            "UPDATE orders SET kode_order = ? WHERE id = ?",
            (kode, order_id),
        )

        db.commit()
        db.close()
        return redirect("/order")

    db.close()
    return render_template("order_tambah.html", tukang_list=tukang_list)


@app.route("/order/baru", methods=["GET", "POST"])
def order_baru():
    if request.method == "POST":
        db = get_db()
        db.execute(
            """
            INSERT INTO orders
            (tgl_masuk, nama_customer, produk, mobil, harga, dp)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
            (
                datetime.now().strftime("%Y-%m-%d"),
                request.form["nama"],
                request.form["produk"],
                request.form["mobil"],
                request.form["harga"],
                request.form["dp"],
            ),
        )
        db.commit()
        db.close()
        return redirect("/order")
    return render_template("order_baru.html")


# ======================
# BIAYA PRODUKSI
# ======================
@app.route("/order/<int:order_id>/biaya", methods=["GET", "POST"])
def biaya_order(order_id):
    db = get_db()
    db.row_factory = sqlite3.Row
    cur = db.cursor()

    order = cur.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()

    if not order:
        db.close()
        return "Order tidak ditemukan"

    if request.method == "POST":
        cur.execute(
            """
            INSERT INTO pengeluaran_order
            (order_id, nama_produk, nama_pengeluaran, nominal, tanggal)
            VALUES (?, ?, ?, ?, ?)
        """,
            (
                int(order_id),
                order["produk"],
                request.form["nama_pengeluaran"],
                int(request.form["jumlah"]),
                datetime.now().strftime("%Y-%m-%d %H:%M"),
            ),
        )
        db.commit()
        return redirect(f"/order/{order_id}/biaya")

    biaya = cur.execute(
        """
        SELECT * FROM pengeluaran_order
        WHERE order_id = ?
        ORDER BY id DESC
    """,
        (order_id,),
    ).fetchall()

    total_biaya = sum(b["nominal"] for b in biaya)
    laba = order["harga"] - total_biaya

    db.close()
    return render_template(
        "biaya.html", order=order, biaya=biaya, total_biaya=total_biaya, laba=laba
    )


@app.route("/biaya/edit/<int:id>", methods=["GET", "POST"])
def edit_biaya(id):
    db = get_db()
    db.row_factory = sqlite3.Row
    cur = db.cursor()

    biaya = cur.execute(
        "SELECT * FROM pengeluaran_order WHERE id = ?", (id,)
    ).fetchone()

    if not biaya:
        db.close()
        return "Data biaya tidak ditemukan"

    if request.method == "POST":
        cur.execute(
            """
            UPDATE pengeluaran_order
            SET nama_pengeluaran = ?, nominal = ?
            WHERE id = ?
        """,
            (request.form["nama_pengeluaran"], int(request.form["nominal"]), id),
        )
        db.commit()
        return redirect(f"/order/{biaya['order_id']}/biaya")

    db.close()
    return render_template("biaya_edit.html", biaya=biaya)


@app.route("/biaya/hapus/<int:id>")
def hapus_biaya(id):
    db = get_db()
    cur = db.cursor()

    order_id = cur.execute(
        "SELECT order_id FROM pengeluaran_order WHERE id = ?", (id,)
    ).fetchone()

    if order_id:
        cur.execute("DELETE FROM pengeluaran_order WHERE id = ?", (id,))
        db.commit()
        db.close()
        return redirect(f"/order/{order_id[0]}/biaya")

    db.close()
    return "Data tidak ditemukan"


@app.route("/laporan")
def laporan():
    db = get_db()
    db.row_factory = sqlite3.Row
    cur = db.cursor()

    data = cur.execute(
        """
        SELECT
            o.id,
            o.tgl_masuk,
            o.nama_customer,
            o.produk,
            o.harga,
            o.dp,

            -- total biaya bahan
            COALESCE(SUM(DISTINCT p.nominal), 0) AS total_biaya,

            -- total upah dibayar
            COALESCE((
                SELECT SUM(u.jumlah)
                FROM upah_bayar u
                WHERE u.order_id = o.id
            ), 0) AS total_upah,

            -- laba bersih
            o.harga
            - COALESCE(SUM(DISTINCT p.nominal), 0)
            - COALESCE((
                SELECT SUM(u.jumlah)
                FROM upah_bayar u
                WHERE u.order_id = o.id
            ), 0) AS laba

        FROM orders o
        LEFT JOIN pengeluaran_order p ON p.order_id = o.id
        GROUP BY o.id
        ORDER BY o.tgl_masuk DESC
    """
    ).fetchall()

    total_harga = sum(d["harga"] for d in data)
    total_biaya = sum(d["total_biaya"] for d in data)
    total_upah = sum(d["total_upah"] for d in data)
    total_laba = sum(d["laba"] for d in data)

    db.close()

    return render_template(
        "laporan.html",
        data=data,
        total_harga=total_harga,
        total_biaya=total_biaya,
        total_upah=total_upah,
        total_laba=total_laba,
    )


@app.route("/laporan/produk")
def laporan_produk():
    db = get_db()
    db.row_factory = sqlite3.Row
    cur = db.cursor()

    data = cur.execute(
        """
        SELECT
            o.id,
            o.tgl_masuk,
            o.produk,
            o.mobil,
            o.harga,

            COALESCE((
                SELECT SUM(p.nominal)
                FROM pengeluaran_order p
                WHERE p.order_id = o.id
            ), 0) AS total_biaya,

            COALESCE((
                SELECT SUM(u.jumlah)
                FROM upah_bayar u
                WHERE u.order_id = o.id
            ), 0) AS total_upah,

            o.harga
            - COALESCE((
                SELECT SUM(p.nominal)
                FROM pengeluaran_order p
                WHERE p.order_id = o.id
            ), 0)
            - COALESCE((
                SELECT SUM(u.jumlah)
                FROM upah_bayar u
                WHERE u.order_id = o.id
            ), 0) AS laba

        FROM orders o
        ORDER BY o.tgl_masuk DESC
    """
    ).fetchall()

    db.close()
    return render_template("laporan_produk.html", data=data)


@app.route("/laporan/produk-bulanan")
def laporan_produk_bulanan():
    db = get_db()
    db.row_factory = sqlite3.Row
    cur = db.cursor()

    data = cur.execute(
        """
        SELECT
            strftime('%Y-%m', o.tgl_masuk) AS bulan,
            o.produk,
            COUNT(DISTINCT o.id) AS total_order,
            SUM(o.harga) AS total_harga,

            COALESCE((
                SELECT SUM(p.nominal)
                FROM pengeluaran_order p
                WHERE p.order_id = o.id
            ), 0) AS total_biaya,

            COALESCE((
                SELECT SUM(u.jumlah)
                FROM upah_bayar u
                WHERE u.order_id = o.id
            ), 0) AS total_upah,

            SUM(o.harga)
            - COALESCE((
                SELECT SUM(p.nominal)
                FROM pengeluaran_order p
                WHERE p.order_id = o.id
            ), 0)
            - COALESCE((
                SELECT SUM(u.jumlah)
                FROM upah_bayar u
                WHERE u.order_id = o.id
            ), 0) AS laba

        FROM orders o
        GROUP BY bulan, o.produk
        ORDER BY bulan DESC, laba DESC
    """
    ).fetchall()

    db.close()
    return render_template("laporan_produk_bulanan.html", data=data)


@app.route("/laporan_bulanan", methods=["GET", "POST"])
def laporan_bulanan():
    db = get_db()
    db.row_factory = sqlite3.Row

    bulan = request.form.get("bulan")  # format: 2026-02
    data = []
    total = 0

    if bulan:
        data = db.execute(
            """
            SELECT * FROM orders
            WHERE strftime('%Y-%m', tgl_masuk) = ?
        """,
            (bulan,),
        ).fetchall()

        total = (
            db.execute(
                """
            SELECT SUM(harga) 
            FROM orders
            WHERE strftime('%Y-%m', tgl_masuk) = ?
        """,
                (bulan,),
            ).fetchone()[0]
            or 0
        )

    return render_template("laporan_bulanan.html", data=data, total=total)


@app.route("/laporan_per_produk", methods=["GET", "POST"])
def laporan_per_produk():
    data = []

    if request.method == "POST":
        keyword = request.form["keyword"]

        conn = sqlite3.connect("database.db")
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        query = """
        SELECT * FROM orders
        WHERE id = ?
        OR kode_order LIKE ?
        OR nama_customer LIKE ?
        """

        cur.execute(
            query,
            (int(keyword) if keyword.isdigit() else -1, f"%{keyword}%", f"%{keyword}%"),
        )

        orders_data = cur.fetchall()

        for o in orders_data:
            cur.execute(
                """
                SELECT nama_pengeluaran, nominal
                FROM pengeluaran_order
                WHERE order_id = ?
            """,
                (o["id"],),
            )

            pengeluaran = cur.fetchall()

            pengeluaran_list = []
            total_bahan = 0

            for p in pengeluaran:
                pengeluaran_list.append(
                    {"nama": p["nama_pengeluaran"], "nominal": p["nominal"]}
                )
                total_bahan += p["nominal"]

            laba = o["harga"] - total_bahan - o["upah_tukang"]

            data.append(
                {
                    "kode_order": o["kode_order"],
                    "tgl_masuk": o["tgl_masuk"],
                    "nama_customer": o["nama_customer"],
                    "no_hp": o["no_hp"],
                    "produk": o["produk"],
                    "mobil": o["mobil"],
                    "harga": o["harga"],
                    "dp": o["dp"],
                    "upah_tukang": o["upah_tukang"],
                    "tukang": o["tukang"],
                    "status_upah": o["status_upah"],
                    "status": o["status"],
                    "pengeluaran": pengeluaran_list,
                    "total_bahan": total_bahan,
                    "laba": laba,
                }
            )

        conn.close()

    return render_template("laporan_per_produk.html", data=data)


# ======================================
# FUNGSI TERBILANG LENGKAP
# ======================================
def terbilang(angka):
    angka = int(angka)
    satuan = [
        "",
        "Satu",
        "Dua",
        "Tiga",
        "Empat",
        "Lima",
        "Enam",
        "Tujuh",
        "Delapan",
        "Sembilan",
    ]

    def penyebut(n):
        if n < 10:
            return satuan[n]
        elif n < 20:
            if n == 10:
                return "Sepuluh"
            elif n == 11:
                return "Sebelas"
            else:
                return satuan[n - 10] + " Belas"
        elif n < 100:
            return penyebut(n // 10) + " Puluh " + penyebut(n % 10)
        elif n < 200:
            return "Seratus " + penyebut(n - 100)
        elif n < 1000:
            return penyebut(n // 100) + " Ratus " + penyebut(n % 100)
        elif n < 2000:
            return "Seribu " + penyebut(n - 1000)
        elif n < 1000000:
            return penyebut(n // 1000) + " Ribu " + penyebut(n % 1000)
        elif n < 1000000000:
            return penyebut(n // 1000000) + " Juta " + penyebut(n % 1000000)
        else:
            return ""

    hasil = penyebut(angka)
    return " ".join(hasil.split()) + " Rupiah"


# ======================================
# KUITANSI + NOMOR OTOMATIS + SISA
# ======================================
@app.route("/kuitansi/<int:id>")
def kuitansi(id):
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("SELECT * FROM orders WHERE id = ?", (id,))
    order = cur.fetchone()
    if not order:
        conn.close()
        return "Order tidak ditemukan"

    # convert ke dict biar bisa pakai dot notation
    order = dict(order)

    # Hitung sisa (DP)
    sisa = order["harga"] - order["dp"]

    # Nomor kuitansi DP
    tahun = datetime.now().year
    cur.execute("SELECT COUNT(*) FROM orders WHERE no_kuitansi IS NOT NULL")
    total = cur.fetchone()[0] + 1
    nomor = str(total).zfill(4)
    no_kuitansi = f"BMB/{tahun}/{nomor}"

    # Update nomor kuitansi
    cur.execute("UPDATE orders SET no_kuitansi = ? WHERE id = ?", (no_kuitansi, id))
    conn.commit()
    conn.close()

    tanggal = datetime.now().strftime("%d %B %Y")
    terbilang_text = terbilang(order["dp"]) + " Rupiah"

    return render_template(
        "cetak_kuitansi.html",
        order=order,
        sisa=sisa,
        tanggal=tanggal,
        no_kuitansi=no_kuitansi,
        terbilang=terbilang_text,
    )


# ======================================
# KUITANSI PELUNASAN
# ======================================
@app.route("/pelunasan/<int:id>")
def pelunasan(id):
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("SELECT * FROM orders WHERE id = ?", (id,))
    order = cur.fetchone()
    conn.close()

    if not order:
        return "Order tidak ditemukan"

    sisa = order["harga"] - order["dp"]

    tanggal = datetime.now().strftime("%d %B %Y")

    return render_template(
        "pelunasan.html",
        order=order,
        sisa=sisa,
        tanggal=tanggal,
        no_kuitansi=order["no_kuitansi_lunas"],
        terbilang=terbilang(sisa),
    )


@app.route("/proses_pelunasan/<int:id>", methods=["POST"])
def proses_pelunasan(id):
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("SELECT * FROM orders WHERE id = ?", (id,))
    order = cur.fetchone()

    if not order:
        conn.close()
        return "Order tidak ditemukan"

    # Kalau sudah lunas, jangan update lagi
    if order["status"] == "LUNAS":
        conn.close()
        return redirect(f"/pelunasan/{id}")

    sisa = order["harga"] - order["dp"]

    # ==========================
    # UPDATE JADI LUNAS
    # ==========================
    cur.execute(
        """
        UPDATE orders
        SET dp = harga,
            status = 'LUNAS'
        WHERE id = ?
    """,
        (id,),
    )
    conn.commit()

    # ==========================
    # BUAT NOMOR KUITANSI
    # ==========================
    tahun = datetime.now().year

    cur.execute("SELECT COUNT(*) FROM orders WHERE no_kuitansi_lunas IS NOT NULL")
    total = cur.fetchone()[0] + 1

    nomor = str(total).zfill(4)
    no_kuitansi_lunas = f"BMB-LUNAS/{tahun}/{nomor}"

    cur.execute(
        """
        UPDATE orders
        SET no_kuitansi_lunas = ?
        WHERE id = ?
    """,
        (no_kuitansi_lunas, id),
    )
    conn.commit()

    conn.close()

    return redirect(f"/pelunasan/{id}")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
