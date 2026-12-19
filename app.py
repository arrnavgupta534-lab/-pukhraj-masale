import os
import sqlite3
import secrets
import uuid
from datetime import datetime
from functools import wraps

from werkzeug.utils import secure_filename
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, abort
)

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "change-this-secret-key-before-deploying"
)

app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

DB_PATH = os.path.join(app.root_path, "store.db")
UPLOAD_FOLDER = os.path.join(app.root_path, "static", "uploads")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

WHATSAPP_NUMBER = os.environ.get(
    "WHATSAPP_NUMBER",
    "919XXXXXXXXX"
)

DEFAULT_PRODUCTS = [
    ("Pukhraj Haldi Powder", "Pure, vibrant turmeric for everyday cooking.", 80, "100 g", "haldi", "🌼"),
    ("Pukhraj Red Chilli Powder", "Bold colour and balanced heat for your favourite dishes.", 95, "100 g", "mirchi", "🌶️"),
    ("Pukhraj Dhaniya Powder", "Aromatic coriander powder with a homestyle flavour.", 75, "100 g", "dhaniya", "🌿"),
    ("Pukhraj Garam Masala", "A warming blend to finish curries and snacks.", 110, "100 g", "blend", "✨"),
    ("Pukhraj Kitchen King Masala", "A versatile blend for rich, delicious gravies.", 100, "100 g", "blend", "🍲"),
    ("Pukhraj Jeera Powder", "Fresh earthy flavour for chaas, curries and snacks.", 85, "100 g", "spice", "🌱"),
]


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                price REAL NOT NULL,
                pack_size TEXT,
                category TEXT,
                emoji TEXT,
                active INTEGER DEFAULT 1
            )
        """)

        columns = {
            row[1]
            for row in con.execute(
                "PRAGMA table_info(products)"
            ).fetchall()
        }

        if "image" not in columns:
            con.execute(
                "ALTER TABLE products ADD COLUMN image TEXT"
            )

        con.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                address TEXT NOT NULL,
                notes TEXT,
                items TEXT NOT NULL,
                total REAL NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        count = con.execute(
            "SELECT COUNT(*) FROM products"
        ).fetchone()[0]

        if count == 0:
            con.executemany(
                """
                INSERT INTO products
                (name, description, price, pack_size, category, emoji)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                DEFAULT_PRODUCTS
            )


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(24)
    return session["csrf_token"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def protect_post_requests():
    if request.method == "POST" and request.path.startswith("/admin"):
        token = request.form.get("csrf_token", "")

        if not token or not secrets.compare_digest(
            token, session.get("csrf_token", "")
        ):
            abort(400)


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(
                url_for("admin_login", next=request.path)
            )
        return fn(*args, **kwargs)

    return wrapper


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def save_product_image(file):
    if not file or not file.filename:
        return None

    if not allowed_file(file.filename):
        raise ValueError(
            "Only JPG, PNG and WEBP images are allowed."
        )

    ext = file.filename.rsplit(".", 1)[1].lower()
    filename = secure_filename(f"{uuid.uuid4().hex}.{ext}")

    file.save(
        os.path.join(app.config["UPLOAD_FOLDER"], filename)
    )

    return filename


def delete_product_image(filename):
    if filename:
        path = os.path.join(
            app.config["UPLOAD_FOLDER"],
            os.path.basename(filename)
        )

        if os.path.isfile(path):
            os.remove(path)


@app.template_filter("money")
def money(value):
    return f"₹{float(value):,.0f}"


def cart_details():
    cart = session.get("cart", {})

    ids = [
        int(k) for k in cart.keys()
        if str(k).isdigit()
    ]

    if not ids:
        return [], 0

    with db() as con:
        rows = con.execute(
            f"""
            SELECT * FROM products
            WHERE active=1
            AND id IN ({','.join('?' for _ in ids)})
            """,
            ids
        ).fetchall()

    items = []
    total = 0

    for p in rows:
        qty = int(cart.get(str(p["id"]), 0))

        if qty > 0:
            subtotal = p["price"] * qty

            items.append({
                "product": p,
                "qty": qty,
                "subtotal": subtotal
            })

            total += subtotal

    return items, total


@app.context_processor
def inject_cart_count():
    return {
        "cart_count": sum(
            int(v) for v in session.get("cart", {}).values()
        )
    }


@app.route("/")
def home():
    with db() as con:
        products = con.execute(
            """
            SELECT * FROM products
            WHERE active=1
            ORDER BY id LIMIT 6
            """
        ).fetchall()

    return render_template("index.html", products=products)


@app.route("/shop")
def shop():
    category = request.args.get("category", "").strip()

    with db() as con:
        if category:
            products = con.execute(
                """
                SELECT * FROM products
                WHERE active=1 AND category=?
                ORDER BY id
                """,
                (category,)
            ).fetchall()
        else:
            products = con.execute(
                """
                SELECT * FROM products
                WHERE active=1
                ORDER BY id
                """
            ).fetchall()

    return render_template(
        "shop.html",
        products=products,
        category=category
    )


@app.route("/product/<int:product_id>")
def product(product_id):
    with db() as con:
        p = con.execute(
            """
            SELECT * FROM products
            WHERE id=? AND active=1
            """,
            (product_id,)
        ).fetchone()

    if not p:
        abort(404)

    return render_template("product.html", p=p)


@app.post("/add-to-cart/<int:product_id>")
def add_to_cart(product_id):
    with db() as con:
        p = con.execute(
            """
            SELECT id FROM products
            WHERE id=? AND active=1
            """,
            (product_id,)
        ).fetchone()

    if not p:
        abort(404)

    cart = session.get("cart", {})

    try:
        qty = max(1, int(request.form.get("qty", 1)))
    except ValueError:
        qty = 1

    cart[str(product_id)] = min(
        int(cart.get(str(product_id), 0)) + qty,
        20
    )

    session["cart"] = cart
    flash("Added to your cart!", "success")

    return redirect(request.referrer or url_for("shop"))


@app.route("/cart")
def cart():
    items, total = cart_details()

    return render_template(
        "cart.html",
        items=items,
        total=total
    )


@app.post("/update-cart")
def update_cart():
    cart = session.get("cart", {})

    for key, value in request.form.items():
        if key.startswith("qty_"):
            pid = key[4:]

            try:
                qty = max(0, min(20, int(value)))
            except ValueError:
                qty = 1

            if qty == 0:
                cart.pop(pid, None)
            else:
                cart[pid] = qty

    session["cart"] = cart

    return redirect(url_for("cart"))


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    items, total = cart_details()

    if not items:
        flash("Your cart is empty.", "warning")
        return redirect(url_for("shop"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        notes = request.form.get("notes", "").strip()

        if not name or not phone or not address:
            flash(
                "Please fill in your name, phone number and delivery address.",
                "error"
            )

            return render_template(
                "checkout.html",
                items=items,
                total=total
            )

        summary = "; ".join(
            f'{x["product"]["name"]} x{x["qty"]}'
            for x in items
        )

        with db() as con:
            cur = con.execute(
                """
                INSERT INTO orders
                (customer_name, phone, address, notes, items, total, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    phone,
                    address,
                    notes,
                    summary,
                    total,
                    datetime.now().strftime("%d-%m-%Y %I:%M %p")
                )
            )

            order_id = cur.lastrowid

        session["cart"] = {}

        return render_template(
            "order_success.html",
            order_id=order_id,
            name=name,
            whatsapp_number=WHATSAPP_NUMBER,
            summary=summary,
            total=total
        )

    return render_template(
        "checkout.html",
        items=items,
        total=total
    )


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact")
def contact():
    return render_template(
        "contact.html",
        whatsapp_number=WHATSAPP_NUMBER
    )


@app.route("/admin", methods=["GET"])
@admin_required
def admin_dashboard():
    with db() as con:
        products = con.execute(
            "SELECT * FROM products ORDER BY id DESC"
        ).fetchall()

        orders = con.execute(
            "SELECT * FROM orders ORDER BY id DESC LIMIT 30"
        ).fetchall()

    return render_template(
        "admin/dashboard.html",
        products=products,
        orders=orders
    )


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        expected = os.environ.get("ADMIN_PASSWORD", "")
        supplied = request.form.get("password", "")

        if not expected:
            flash(
                "Admin password is not configured in Render Environment.",
                "error"
            )

        elif secrets.compare_digest(supplied, expected):
            session["is_admin"] = True
            session.pop("csrf_token", None)

            flash("Welcome to Admin Dashboard.", "success")

            return redirect(url_for("admin_dashboard"))

        else:
            flash("Incorrect password.", "error")

    return render_template("admin/login.html")


@app.post("/admin/logout")
@admin_required
def admin_logout():
    session.pop("is_admin", None)
    session.pop("csrf_token", None)

    return redirect(url_for("admin_login"))


@app.route("/admin/product/new", methods=["GET", "POST"])
@admin_required
def admin_product_new():
    if request.method == "POST":
        try:
            name = request.form.get("name", "").strip()
            price = float(request.form.get("price", "0"))

            if not name or price <= 0:
                raise ValueError(
                    "Enter a product name and a price greater than zero."
                )

            image = save_product_image(
                request.files.get("image")
            )

            with db() as con:
                con.execute(
                    """
                    INSERT INTO products
                    (name, description, price, pack_size,
                     category, emoji, image, active)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                    """,
                    (
                        name,
                        request.form.get("description", "").strip(),
                        price,
                        request.form.get("pack_size", "").strip(),
                        request.form.get("category", "spice"),
                        request.form.get("emoji", "🌶️"),
                        image
                    )
                )

            flash("Product added successfully.", "success")

            return redirect(url_for("admin_dashboard"))

        except ValueError as e:
            flash(str(e), "error")

    return render_template(
        "admin/product_form.html",
        product=None
    )


@app.route("/admin/product/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_product_edit(product_id):
    with db() as con:
        product = con.execute(
            "SELECT * FROM products WHERE id=?",
            (product_id,)
        ).fetchone()

    if not product:
        abort(404)

    if request.method == "POST":
        try:
            name = request.form.get("name", "").strip()
            price = float(request.form.get("price", "0"))

            if not name or price <= 0:
                raise ValueError(
                    "Enter a product name and a price greater than zero."
                )

            image = product["image"]

            new_image = save_product_image(
                request.files.get("image")
            )

            if new_image:
                delete_product_image(image)
                image = new_image

            with db() as con:
                con.execute(
                    """
                    UPDATE products
                    SET name=?, description=?, price=?,
                        pack_size=?, category=?, emoji=?, image=?
                    WHERE id=?
                    """,
                    (
                        name,
                        request.form.get("description", "").strip(),
                        price,
                        request.form.get("pack_size", "").strip(),
                        request.form.get("category", "spice"),
                        request.form.get("emoji", "🌶️"),
                        image,
                        product_id
                    )
                )

            flash("Product updated successfully.", "success")

            return redirect(url_for("admin_dashboard"))

        except ValueError as e:
            flash(str(e), "error")

    return render_template(
        "admin/product_form.html",
        product=product
    )


@app.post("/admin/product/<int:product_id>/delete")
@admin_required
def admin_product_delete(product_id):
    with db() as con:
        product = con.execute(
            "SELECT image FROM products WHERE id=?",
            (product_id,)
        ).fetchone()

        if product:
            con.execute(
                "DELETE FROM products WHERE id=?",
                (product_id,)
            )

            delete_product_image(product["image"])

    flash("Product deleted.", "success")

    return redirect(url_for("admin_dashboard"))


@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


init_db()


if __name__ == "__main__":
    app.run(debug=True)
    
