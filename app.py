from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, g, abort)
import sqlite3, os, datetime, secrets, hmac
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from uuid import uuid4
from functools import wraps

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "database.db")
UPLOAD_DIR = os.path.join(BASE, "static", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif"}
ON_DUTY_HOURS = 4          # a staff member counts as on duty while signed in and active within this window


def load_secret_key():
    """Use SECRET_KEY if set, otherwise create one once and keep it so logins survive restarts."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = os.path.join(BASE, "instance", "secret.key")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read().strip()


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.secret_key = load_secret_key()


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


STARTER_PRODUCTS = [
        ("Smart Watch","ELEC001","Electronics",1499,20),
        ("Bluetooth Earbuds","ELEC002","Electronics",999,30),
        ("Wireless Headphones","ELEC003","Electronics",1499,15),
        ("Bluetooth Speaker","ELEC004","Electronics",899,20),
        ("Power Bank","ELEC005","Electronics",1299,25),
        ("Mobile Charger","ACC001","Mobile Accessories",499,40),
        ("USB Cable","ACC002","Mobile Accessories",149,60),
        ("Mobile Phone Case","ACC003","Mobile Accessories",199,50),
        ("Tempered Glass","ACC004","Mobile Accessories",99,100),
        ("Wireless Mouse","ELEC006","Computer Accessories",599,25),
        ("Computer Keyboard","ELEC007","Computer Accessories",799,20),
        ("USB Flash Drive 32GB","ELEC008","Storage",399,30),
        ("Wi-Fi Router","ELEC009","Networking",1499,10),
        ("Smartphone","ELEC010","Mobile Phones",12999,8),
        ("Laptop","ELEC011","Computers",45999,5),
        ("Men's T-Shirt","CLO001","Clothing",399,50),
        ("Women's T-Shirt","CLO002","Clothing",349,40),
        ("Polo Shirt","CLO003","Clothing",599,30),
        ("Men's Jeans","CLO004","Clothing",999,25),
        ("Women's Jeans","CLO005","Clothing",899,20),
        ("Formal Shirt","CLO006","Clothing",799,25),
        ("Hoodie","CLO007","Clothing",1199,15),
        ("Kurta","CLO008","Ethnic Wear",699,20),
        ("Saree","CLO009","Ethnic Wear",1499,15),
        ("Women's Handbag","FAS001","Fashion",799,20),
        ("Wallet","FAS002","Accessories",299,35),
        ("Sports Shoes","FAS005","Footwear",1499,15),
        ("Rice 5kg","GRO001","Grocery",350,30),
        ("Wheat Flour 5kg","GRO002","Grocery",250,25),
        ("Sugar 1kg","GRO003","Grocery",50,50),
        ("Sunflower Oil 1L","GRO005","Grocery",140,40),
        ("Tea Powder 250g","GRO006","Beverages",120,30),
        ("Biscuits Pack","GRO008","Snacks",30,100),
        ("Chocolate Bar","GRO011","Snacks",40,60),
        ("Water Bottle","HOM001","Kitchen",199,50),
        ("Lunch Box","HOM002","Kitchen",299,35),
        ("Electric Kettle","HOM007","Appliances",899,20),
        ("Mixer Grinder","HOM008","Appliances",2499,10),
        ("LED Bulb 9W","HOM011","Lighting",99,80),
        ("Desk Lamp","HOM012","Lighting",699,20),
        ("Shampoo 180ml","PER001","Hair Care",120,35),
        ("Face Wash","PER004","Skin Care",199,30),
        ("Moisturizer","PER005","Skin Care",249,25),
        ("Bathing Soap","PER008","Personal Care",40,100),
        ("Toothpaste","PER010","Oral Care",90,60),
        ("Notebook","STA001","Stationery",60,100),
        ("Ball Pen","STA002","Stationery",10,200),
        ("A4 Paper Ream","STA006","Paper Products",299,5),
        ("Calculator","STA008","Office Supplies",299,15),
        ("Cricket Bat","SPO001","Cricket",1499,12),
        ("Football","SPO003","Football",599,20),
        ("Badminton Racket","SPO006","Badminton",899,12),
        ("Yoga Mat","SPO008","Fitness",499,25),
        ("Toy Car","TOY001","Toys",199,30),
        ("Teddy Bear","TOY004","Soft Toys",399,20),
        ("Baby Diapers Pack","BAB002","Baby Care",499,20),
        ("Car Phone Holder","AUT001","Car Accessories",299,2),
        ("Bike Helmet","AUT004","Safety Gear",1299,10),
        ("Screwdriver Set","HAR001","Hardware",299,20),
        ("Extension Board","HAR007","Electrical",399,20),
        ("Story Book","BOK002","Books",199,25),
        ("Chess Set","GAM002","Board Games",399,12),
        ("Floor Cleaner","CLN001","Cleaning",150,30),
        ("Laundry Detergent","CLN003","Laundry",220,35),
        ("Travel Suitcase","TRV001","Travel",2999,8),
        ("Dog Food 1kg","PET001","Pet Food",299,20),
        ("Photo Frame","DEC001","Home Decor",299,20),
        ("Gardening Pot","GAR001","Gardening",149,30),
    ]


def init_db():
    conn = db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'staff',
        status TEXT NOT NULL DEFAULT 'active',
        last_seen TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        sku TEXT UNIQUE NOT NULL,
        barcode TEXT UNIQUE,
        category TEXT DEFAULT '',
        price REAL NOT NULL DEFAULT 0,
        stock INTEGER NOT NULL DEFAULT 0,
        low_stock INTEGER NOT NULL DEFAULT 5,
        cost_price REAL NOT NULL DEFAULT 0,
        image_path TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS customers(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        phone TEXT DEFAULT '',
        email TEXT DEFAULT '',
        address TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS sales(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER,
        staff_id INTEGER,
        total REAL NOT NULL DEFAULT 0,
        payment_method TEXT NOT NULL DEFAULT 'cash',
        paid_amount REAL NOT NULL DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(customer_id) REFERENCES customers(id) ON DELETE SET NULL,
        FOREIGN KEY(staff_id) REFERENCES users(id) ON DELETE SET NULL
    );
    CREATE TABLE IF NOT EXISTS sale_items(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sale_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        price REAL NOT NULL,
        cost_price REAL NOT NULL DEFAULT 0,
        FOREIGN KEY(sale_id) REFERENCES sales(id) ON DELETE CASCADE,
        FOREIGN KEY(product_id) REFERENCES products(id)
    );
    CREATE TABLE IF NOT EXISTS shifts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        login_at TEXT NOT NULL,
        logout_at TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """)

    # ---- upgrade databases created by earlier versions (data is kept) ----
    def cols(table):
        return {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}

    adds = {
        "products": [("barcode", "TEXT"), ("cost_price", "REAL NOT NULL DEFAULT 0"), ("image_path", "TEXT DEFAULT ''")],
        "sales": [("payment_method", "TEXT NOT NULL DEFAULT 'cash'"), ("paid_amount", "REAL NOT NULL DEFAULT 0"), ("staff_id", "INTEGER")],
        "sale_items": [("cost_price", "REAL NOT NULL DEFAULT 0")],
        "users": [("role", "TEXT NOT NULL DEFAULT 'staff'"), ("status", "TEXT NOT NULL DEFAULT 'active'"), ("last_seen", "TEXT")],
    }
    role_column_is_new = "role" not in cols("users")
    for table, fields in adds.items():
        existing = cols(table)
        for name, definition in fields:
            if name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
    conn.execute("UPDATE products SET barcode=sku WHERE barcode IS NULL OR barcode=''")

    # Migrate legacy manager-like accounts. Admin is promoted in the one-time
    # bootstrap block below so later app restarts never reset a changed password.
    if role_column_is_new:
        conn.execute("UPDATE users SET role='manager' WHERE lower(username) IN ('manager','manger')")
    has_manager = conn.execute("SELECT 1 FROM users WHERE role='manager' LIMIT 1").fetchone()
    if not has_manager and conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        conn.execute("UPDATE users SET role='manager' WHERE id=(SELECT MIN(id) FROM users WHERE role='staff')")
    # First-login accounts. Existing Admin is promoted and receives the documented
    # initial password; change it immediately after signing in.
    admin = conn.execute("SELECT id,role FROM users WHERE lower(username)='admin'").fetchone()
    if admin:
        if admin["role"] != "admin":
            conn.execute("UPDATE users SET role='admin',status='active',password_hash=? WHERE id=?",
                         (generate_password_hash("Admin@12345"), admin["id"]))
    else:
        conn.execute("INSERT INTO users(username,email,password_hash,role,status) VALUES(?,?,?,?, 'active')",
                     ("admin", "admin@shop.local", generate_password_hash("Admin@12345"), "admin"))
    # Demo manager/staff logins are created only when their usernames/emails are free.
    for name, email, pw, role in (("manager", "manager@shop.local", "manager123", "manager"),
                                  ("staff", "staff@shop.local", "staff123", "staff")):
        exists = conn.execute("SELECT 1 FROM users WHERE lower(username)=? OR email=?", (name, email)).fetchone()
        if not exists:
            conn.execute("INSERT INTO users(username,email,password_hash,role,status) VALUES(?,?,?,?, 'active')",
                         (name, email, generate_password_hash(pw), role))

    # Starter catalogue only for a brand-new, empty inventory (deleted items no longer come back).
    if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
        conn.executemany(
            "INSERT OR IGNORE INTO products(name,sku,barcode,category,price,stock,low_stock) VALUES(?,?,?,?,?,?,5)",
            [(n, s, s, c, p, int(st)) for n, s, c, p, st in STARTER_PRODUCTS])
    conn.commit()
    conn.close()


# ----------------------------------------------------------------- security helpers
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


@app.context_processor
def inject_globals():
    return {"csrf_token": csrf_token, "user": g.get("user"),
            "is_manager": bool(g.get("user") and g.user["role"] in ("admin", "manager")),
            "is_admin": bool(g.get("user") and g.user["role"] == "admin")}


@app.template_filter("inr")
def inr(value, decimals=0):
    """Format as rupees with Indian digit grouping, e.g. 1,23,456."""
    v = float(value or 0)
    sign, v = ("-" if v < 0 else ""), abs(v)
    whole, _, frac = f"{v:.{decimals}f}".partition(".")
    if len(whole) > 3:
        head, tail, parts = whole[:-3], whole[-3:], []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    return f"{sign}₹{whole}" + (f".{frac}" if frac else "")


def _parse(ts):
    try:
        return datetime.datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None


@app.template_filter("when")
def when(ts):
    d = _parse(ts)
    if not d:
        return "–"
    if d.date() == datetime.date.today():
        return d.strftime("%I:%M %p").lstrip("0")
    return d.strftime("%d %b, ") + d.strftime("%I:%M %p").lstrip("0")


@app.template_filter("ago")
def ago(ts):
    d = _parse(ts)
    if not d:
        return "never"
    mins = int((datetime.datetime.now() - d).total_seconds() // 60)
    if mins < 1:
        return "just now"
    if mins < 60:
        return f"{mins} min ago"
    return f"{mins // 60} h ago"


@app.before_request
def load_user_and_check_csrf():
    g.user = None
    if request.endpoint == "static":
        return
    uid = session.get("user_id")
    if uid:
        conn = db()
        u = conn.execute("SELECT id,username,email,role,status FROM users WHERE id=?", (uid,)).fetchone()
        if u and u["status"] == "active":
            g.user = u
            conn.execute("UPDATE users SET last_seen=? WHERE id=?", (now(), uid))
            conn.commit()
        else:
            session.clear()
        conn.close()
    if request.method == "POST":
        sent = (request.form.get("csrf_token") or request.headers.get("X-CSRFToken") or "").encode()
        if not sent or not hmac.compare_digest(sent, session.get("csrf", "").encode()):
            abort(400)


def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not g.user:
            return redirect(url_for("login"))
        return f(*a, **kw)
    return wrapper


def manager_required(f):
    @wraps(f)
    @login_required
    def wrapper(*a, **kw):
        if g.user["role"] not in ("admin", "manager"):
            abort(403)
        return f(*a, **kw)
    return wrapper


@app.errorhandler(400)
def bad_request(e):
    return render_template("error.html", code=400, title="This page has expired",
                           message="Your session timed out or the form was opened in another tab. Go back, refresh the page and try again."), 400


@app.errorhandler(403)
def forbidden(e):
    return render_template("error.html", code=403, title="Managers only",
                           message="Your account does not have access to this page. Ask your manager if you need it."), 403


@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, title="Page not found",
                           message="We couldn't find what you were looking for."), 404


@app.errorhandler(413)
def too_large(e):
    return render_template("error.html", code=413, title="File too large",
                           message="Product pictures must be 5 MB or smaller."), 413


# ----------------------------------------------------------------- helpers
class FormError(ValueError):
    pass


def save_product_image(file):
    if not file or not file.filename:
        return ""
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise FormError("Product image must be JPG, PNG, WEBP or GIF.")
    filename = secure_filename(f"{uuid4().hex}.{ext}")
    file.save(os.path.join(UPLOAD_DIR, filename))
    return f"uploads/{filename}"


def remove_image(path):
    if path:
        full = os.path.join(app.static_folder, path)
        if os.path.isfile(full):
            os.remove(full)


def product_form_values():
    f = request.form
    sku = f["sku"].strip()
    values = dict(name=f["name"].strip(), sku=sku, barcode=f.get("barcode", "").strip() or sku,
                  category=f.get("category", "").strip(), price=float(f["price"]),
                  stock=int(f["stock"]), low_stock=int(f["low_stock"]),
                  cost_price=float(f.get("cost_price") or 0))
    if not values["name"] or not sku:
        raise FormError("Name and SKU are required.")
    if min(values["price"], values["stock"], values["low_stock"], values["cost_price"]) < 0:
        raise FormError("Prices and stock cannot be negative.")
    return values


def create_sale(conn, wanted, payment, customer_id, staff_id):
    """wanted = {product_id: quantity}. Validates stock, writes the bill and reduces stock atomically."""
    if payment not in ("cash", "online"):
        raise ValueError("Choose Cash or Online as the payment method.")
    if not wanted:
        raise ValueError("Add at least one product.")
    lines, total = [], 0.0
    for pid, qty in wanted.items():
        p = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        if not p:
            raise ValueError("A product on this bill no longer exists.")
        if qty <= 0:
            raise ValueError("Quantity must be at least 1.")
        if qty > p["stock"]:
            raise ValueError(f"Only {p['stock']} unit(s) of {p['name']} are in stock.")
        lines.append((p, qty))
        total += float(p["price"]) * qty
    cur = conn.execute("INSERT INTO sales(customer_id,staff_id,total,payment_method,paid_amount,created_at) VALUES(?,?,?,?,?,?)",
                       (customer_id, staff_id, round(total, 2), payment, round(total, 2), now()))
    sale_id = cur.lastrowid
    for p, qty in lines:
        updated = conn.execute("UPDATE products SET stock=stock-? WHERE id=? AND stock>=?", (qty, p["id"], qty))
        if updated.rowcount != 1:
            raise ValueError(f"{p['name']} just ran out of stock.")
        conn.execute("INSERT INTO sale_items(sale_id,product_id,quantity,price,cost_price) VALUES(?,?,?,?,?)",
                     (sale_id, p["id"], qty, p["price"], p["cost_price"]))
    return sale_id, round(total, 2)


# ----------------------------------------------------------------- public pages and auth
@app.route("/")
def index():
    if g.user:
        return redirect(url_for("dashboard"))
    return render_template("landing.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        ident = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = db()
        u = conn.execute("SELECT * FROM users WHERE lower(username)=lower(?) OR email=?", (ident, ident.lower())).fetchone()
        if not u or not check_password_hash(u["password_hash"], password):
            conn.close()
            flash("Wrong username/email or password.", "danger")
            return render_template("login.html")
        if u["status"] == "pending":
            conn.close()
            flash("Your account is waiting for manager approval.", "danger")
            return render_template("login.html")
        if u["status"] != "active":
            conn.close()
            flash("This account has been disabled. Please contact your manager.", "danger")
            return render_template("login.html")
        t = now()
        conn.execute("UPDATE shifts SET logout_at=? WHERE user_id=? AND logout_at IS NULL", (t, u["id"]))
        conn.execute("INSERT INTO shifts(user_id,login_at) VALUES(?,?)", (u["id"], t))
        conn.execute("UPDATE users SET last_seen=? WHERE id=?", (t, u["id"]))
        conn.commit()
        conn.close()
        session.clear()
        session["user_id"] = u["id"]
        flash(f"Welcome back, {u['username']}.", "success")
        return redirect(url_for("dashboard"))
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        error = None
        if len(username) < 3:
            error = "Username must contain at least 3 characters."
        elif "@" not in email:
            error = "Enter a valid email address."
        elif len(password) < 6:
            error = "Password must contain at least 6 characters."
        elif password != request.form.get("confirm_password", ""):
            error = "Passwords do not match."
        if not error:
            conn = db()
            if conn.execute("SELECT 1 FROM users WHERE lower(username)=lower(?) OR email=?", (username, email)).fetchone():
                error = "That username or email is already registered."
            else:
                conn.execute("INSERT INTO users(username,email,password_hash,role,status) VALUES(?,?,?,'staff','pending')",
                             (username, email, generate_password_hash(password)))
                conn.commit()
            conn.close()
        if error:
            flash(error, "danger")
            return render_template("register.html")
        flash("Account created. A manager needs to approve it before you can sign in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    conn = db()
    conn.execute("UPDATE shifts SET logout_at=? WHERE user_id=? AND logout_at IS NULL", (now(), g.user["id"]))
    conn.commit()
    conn.close()
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))


# ----------------------------------------------------------------- dashboard
@app.route("/dashboard")
@login_required
def dashboard():
    conn = db()
    today = datetime.date.today().isoformat()
    manager = g.user["role"] in ("admin", "manager")
    scope, args = ("", (today,)) if manager else ("AND s.staff_id=?", (today, g.user["id"]))
    totals = conn.execute(f"""SELECT COUNT(*) bills, COALESCE(SUM(total),0) revenue,
        COALESCE(SUM(CASE WHEN payment_method='cash' THEN total END),0) cash,
        COALESCE(SUM(CASE WHEN payment_method='online' THEN total END),0) online
        FROM sales s WHERE date(created_at)=? {scope}""", args).fetchone()
    items_sold = conn.execute(f"""SELECT COALESCE(SUM(si.quantity),0) FROM sale_items si
        JOIN sales s ON s.id=si.sale_id WHERE date(s.created_at)=? {scope}""", args).fetchone()[0]
    recent = conn.execute(f"""SELECT s.id,s.total,s.created_at,s.payment_method,
        COALESCE(c.name,'Walk-in customer') customer, COALESCE(u.username,'Not recorded') staff
        FROM sales s LEFT JOIN customers c ON c.id=s.customer_id LEFT JOIN users u ON u.id=s.staff_id
        WHERE date(s.created_at)=? {scope} ORDER BY s.id DESC LIMIT 8""", args).fetchall()
    low = conn.execute("SELECT name,sku,stock,low_stock FROM products WHERE stock<=low_stock ORDER BY stock,name LIMIT 6").fetchall()
    low_count = conn.execute("SELECT COUNT(*) FROM products WHERE stock<=low_stock").fetchone()[0]
    ctx = dict(totals=totals, items_sold=items_sold, recent=recent, low=low, low_count=low_count,
               today_label=datetime.date.today().strftime("%A, %d %B %Y"))
    if manager:
        ctx["profit"] = conn.execute("""SELECT COALESCE(SUM((si.price-si.cost_price)*si.quantity),0) FROM sale_items si
            JOIN sales s ON s.id=si.sale_id WHERE date(s.created_at)=?""", (today,)).fetchone()[0]
        ctx["products_today"] = conn.execute("""SELECT p.name,p.sku,SUM(si.quantity) qty,SUM(si.quantity*si.price) revenue
            FROM sale_items si JOIN sales s ON s.id=si.sale_id JOIN products p ON p.id=si.product_id
            WHERE date(s.created_at)=? GROUP BY p.id ORDER BY qty DESC, revenue DESC LIMIT 10""", (today,)).fetchall()
        ctx["by_staff"] = conn.execute("""SELECT COALESCE(u.username,'Not recorded') name, COUNT(s.id) bills, SUM(s.total) revenue
            FROM sales s LEFT JOIN users u ON u.id=s.staff_id WHERE date(s.created_at)=?
            GROUP BY s.staff_id ORDER BY revenue DESC""", (today,)).fetchall()
        cutoff = (datetime.datetime.now() - datetime.timedelta(hours=ON_DUTY_HOURS)).strftime("%Y-%m-%d %H:%M:%S")
        ctx["on_duty"] = conn.execute("""SELECT u.username,u.role,sh.login_at,u.last_seen,
            (SELECT COUNT(*) FROM sales s WHERE s.staff_id=u.id AND date(s.created_at)=?) bills
            FROM shifts sh JOIN users u ON u.id=sh.user_id
            WHERE sh.logout_at IS NULL AND u.status='active' AND u.role='staff' AND u.last_seen>=?
            ORDER BY sh.login_at""", (today, cutoff)).fetchall()
        ctx["staff_total"] = conn.execute("SELECT COUNT(*) FROM users WHERE role='staff' AND status='active'").fetchone()[0]
        ctx["pending"] = conn.execute("SELECT COUNT(*) FROM users WHERE status='pending'").fetchone()[0]
        rows = conn.execute("""SELECT date(created_at) d, SUM(total) r FROM sales
            WHERE date(created_at)>=date(?, '-6 days') GROUP BY d""", (today,)).fetchall()
        by_day = {r["d"]: float(r["r"] or 0) for r in rows}
        days = []
        for off in range(6, -1, -1):
            d = datetime.date.today() - datetime.timedelta(days=off)
            days.append({"label": "Today" if off == 0 else d.strftime("%a"), "value": by_day.get(d.isoformat(), 0)})
        peak = max(x["value"] for x in days) or 1
        for x in days:
            x["pct"] = max(3, round(x["value"] / peak * 100)) if x["value"] else 3
        ctx["chart_days"] = days
    conn.close()
    return render_template("dashboard.html", **ctx)


# ----------------------------------------------------------------- products
@app.route("/products")
@login_required
def products():
    q = request.args.get("q", "").strip()
    conn = db()
    if q:
        like = f"%{q}%"
        rows = conn.execute("""SELECT * FROM products WHERE name LIKE ? OR sku LIKE ? OR barcode LIKE ? OR category LIKE ?
                               ORDER BY name""", (like, like, like, like)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM products ORDER BY name").fetchall()
    conn.close()
    return render_template("products.html", products=rows, q=q)


@app.route("/products/add", methods=["GET", "POST"])
@manager_required
def add_product():
    if request.method == "POST":
        image_path = ""
        try:
            v = product_form_values()
            image_path = save_product_image(request.files.get("image"))
            conn = db()
            try:
                conn.execute("""INSERT INTO products(name,sku,barcode,category,price,stock,low_stock,cost_price,image_path)
                                VALUES(?,?,?,?,?,?,?,?,?)""",
                             (v["name"], v["sku"], v["barcode"], v["category"], v["price"], v["stock"],
                              v["low_stock"], v["cost_price"], image_path))
                conn.commit()
            finally:
                conn.close()
            flash("Product added.", "success")
            return redirect(url_for("products"))
        except sqlite3.IntegrityError:
            remove_image(image_path)
            flash("That SKU or barcode is already used by another product.", "danger")
        except FormError as e:
            remove_image(image_path)
            flash(str(e), "danger")
        except (ValueError, KeyError):
            remove_image(image_path)
            flash("Check the values you entered. Prices and stock must be valid, non-negative numbers.", "danger")
    return render_template("add_product.html")


@app.route("/products/edit/<int:id>", methods=["GET", "POST"])
@manager_required
def edit_product(id):
    conn = db()
    product = conn.execute("SELECT * FROM products WHERE id=?", (id,)).fetchone()
    if not product:
        conn.close()
        abort(404)
    if request.method == "POST":
        new_image = ""
        try:
            v = product_form_values()
            new_image = save_product_image(request.files.get("image"))
            image_path = new_image or product["image_path"] or ""
            conn.execute("""UPDATE products SET name=?,sku=?,barcode=?,category=?,price=?,stock=?,low_stock=?,
                            cost_price=?,image_path=? WHERE id=?""",
                         (v["name"], v["sku"], v["barcode"], v["category"], v["price"], v["stock"],
                          v["low_stock"], v["cost_price"], image_path, id))
            conn.commit()
            if new_image:
                remove_image(product["image_path"])
            conn.close()
            flash("Product updated.", "success")
            return redirect(url_for("products"))
        except sqlite3.IntegrityError:
            remove_image(new_image)
            flash("That SKU or barcode is already used by another product.", "danger")
        except FormError as e:
            remove_image(new_image)
            flash(str(e), "danger")
        except (ValueError, KeyError):
            remove_image(new_image)
            flash("Check the values you entered. Prices and stock must be valid, non-negative numbers.", "danger")
    conn.close()
    return render_template("edit_product.html", product=product)


@app.route("/products/delete/<int:id>", methods=["POST"])
@manager_required
def delete_product(id):
    conn = db()
    row = conn.execute("SELECT image_path FROM products WHERE id=?", (id,)).fetchone()
    try:
        conn.execute("DELETE FROM products WHERE id=?", (id,))
        conn.commit()
        if row:
            remove_image(row["image_path"])
        flash("Product deleted.", "success")
    except sqlite3.IntegrityError:
        flash("This product appears in past sales, so it can't be deleted. Set its stock to 0 instead.", "danger")
    conn.close()
    return redirect(url_for("products"))


# ----------------------------------------------------------------- selling (staff and managers)
@app.route("/api/product-by-barcode")
@login_required
def product_by_barcode():
    code = request.args.get("code", "").strip()
    if not code:
        return {"error": "Enter or scan a barcode."}, 400
    conn = db()
    p = conn.execute("SELECT id,name,sku,barcode,price,stock FROM products WHERE barcode=? OR sku=?", (code, code)).fetchone()
    conn.close()
    if not p:
        return {"error": "No product found for barcode: " + code}, 404
    return dict(p)


@app.route("/scan")
@login_required
def scan_page():
    return render_template("scan.html")


@app.route("/scan/checkout", methods=["POST"])
@login_required
def scan_checkout():
    payload = request.get_json(silent=True) or {}
    conn = db()
    try:
        wanted = {}
        for item in payload.get("items") or []:
            pid, qty = int(item.get("product_id", 0)), int(item.get("quantity", 0))
            wanted[pid] = wanted.get(pid, 0) + qty
        sale_id, total = create_sale(conn, wanted, payload.get("payment_method", "cash"), None, g.user["id"])
        conn.commit()
        return {"success": True, "sale_id": sale_id, "total": total, "message": f"Bill #{sale_id} saved."}
    except (ValueError, TypeError) as exc:
        conn.rollback()
        return {"error": str(exc)}, 400
    except Exception:
        conn.rollback()
        return {"error": "Could not complete this bill. Please try again."}, 500
    finally:
        conn.close()


@app.route("/sales/add", methods=["GET", "POST"])
@login_required
def add_sale():
    conn = db()
    if request.method == "POST":
        try:
            wanted = {}
            for pid, qty in zip(request.form.getlist("product_id[]"), request.form.getlist("quantity[]")):
                wanted[int(pid)] = wanted.get(int(pid), 0) + int(qty)
            cid = request.form.get("customer_id", type=int)
            sale_id, _ = create_sale(conn, wanted, request.form.get("payment_method", "cash"), cid, g.user["id"])
            conn.commit()
            conn.close()
            flash(f"Bill #{sale_id} saved. Stock updated.", "success")
            return redirect(url_for("sale_detail", id=sale_id))
        except (ValueError, TypeError) as e:
            conn.rollback()
            flash(str(e) if isinstance(e, ValueError) else "Check the quantities on this bill.", "danger")
    customers_ = conn.execute("SELECT * FROM customers ORDER BY name").fetchall()
    products_ = conn.execute("SELECT * FROM products WHERE stock>0 ORDER BY name").fetchall()
    conn.close()
    return render_template("add_sale.html", customers=customers_, products=products_)


@app.route("/sales")
@login_required
def sales():
    day = request.args.get("date", "").strip()
    staff_id = request.args.get("staff", type=int)
    where, args = [], []
    if g.user["role"] not in ("admin", "manager"):
        where.append("s.staff_id=?")
        args.append(g.user["id"])
    elif staff_id:
        where.append("s.staff_id=?")
        args.append(staff_id)
    if day:
        where.append("date(s.created_at)=?")
        args.append(day)
    conn = db()
    rows = conn.execute(f"""SELECT s.*, COALESCE(c.name,'Walk-in customer') customer, COALESCE(u.username,'Not recorded') staff
        FROM sales s LEFT JOIN customers c ON c.id=s.customer_id LEFT JOIN users u ON u.id=s.staff_id
        {'WHERE ' + ' AND '.join(where) if where else ''} ORDER BY s.id DESC LIMIT 500""", args).fetchall()
    staff_list = conn.execute("SELECT id,username FROM users WHERE status='active' ORDER BY username").fetchall() if g.user["role"] in ("admin", "manager") else []
    conn.close()
    return render_template("sales.html", sales=rows, day=day, staff_id=staff_id, staff_list=staff_list,
                           total=sum(r["total"] for r in rows))


@app.route("/sales/<int:id>")
@login_required
def sale_detail(id):
    conn = db()
    sale = conn.execute("""SELECT s.*, COALESCE(c.name,'Walk-in customer') customer, c.phone, c.email,
        COALESCE(u.username,'Not recorded') staff FROM sales s LEFT JOIN customers c ON c.id=s.customer_id
        LEFT JOIN users u ON u.id=s.staff_id WHERE s.id=?""", (id,)).fetchone()
    if not sale:
        conn.close()
        abort(404)
    if g.user["role"] not in ("admin", "manager") and sale["staff_id"] != g.user["id"]:
        conn.close()
        abort(403)
    items = conn.execute("""SELECT si.*,p.name,p.sku,p.image_path FROM sale_items si
                            JOIN products p ON p.id=si.product_id WHERE si.sale_id=?""", (id,)).fetchall()
    conn.close()
    return render_template("sale_detail.html", sale=sale, items=items)


# ----------------------------------------------------------------- customers
@app.route("/customers")
@login_required
def customers():
    conn = db()
    rows = conn.execute("SELECT * FROM customers ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("customers.html", customers=rows)


@app.route("/customers/add", methods=["POST"])
@login_required
def add_customer():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Customer name is required.", "danger")
        return redirect(url_for("customers"))
    conn = db()
    conn.execute("INSERT INTO customers(name,phone,email,address) VALUES(?,?,?,?)",
                 (name, request.form.get("phone", "").strip(), request.form.get("email", "").strip(),
                  request.form.get("address", "").strip()))
    conn.commit()
    conn.close()
    flash("Customer added.", "success")
    return redirect(url_for("customers"))


@app.route("/customers/delete/<int:id>", methods=["POST"])
@manager_required
def delete_customer(id):
    conn = db()
    conn.execute("DELETE FROM customers WHERE id=?", (id,))
    conn.commit()
    conn.close()
    flash("Customer deleted.", "success")
    return redirect(url_for("customers"))


# ----------------------------------------------------------------- manager only
@app.route("/reports")
@manager_required
def reports():
    conn = db()
    top = conn.execute("""SELECT p.name,p.sku,SUM(si.quantity) qty,SUM(si.quantity*si.price) revenue
                          FROM sale_items si JOIN products p ON p.id=si.product_id
                          GROUP BY p.id ORDER BY qty DESC LIMIT 10""").fetchall()
    monthly = conn.execute("""SELECT substr(created_at,1,7) month, SUM(total) revenue, COUNT(*) sales
                              FROM sales GROUP BY month ORDER BY month DESC LIMIT 12""").fetchall()
    month = datetime.date.today().strftime("%Y-%m")
    staff_rows = conn.execute("""SELECT COALESCE(u.username,'Not recorded') name, COUNT(s.id) bills, SUM(s.total) revenue
                                 FROM sales s LEFT JOIN users u ON u.id=s.staff_id
                                 WHERE substr(s.created_at,1,7)=? GROUP BY s.staff_id ORDER BY revenue DESC""", (month,)).fetchall()
    profit = conn.execute("SELECT COALESCE(SUM((price-cost_price)*quantity),0) FROM sale_items").fetchone()[0]
    conn.close()
    return render_template("reports.html", top=top, monthly=monthly, profit=profit,
                           staff_rows=staff_rows, month_label=datetime.date.today().strftime("%B %Y"))


@app.route("/staff")
@manager_required
def staff():
    conn = db()
    cutoff = (datetime.datetime.now() - datetime.timedelta(hours=ON_DUTY_HOURS)).strftime("%Y-%m-%d %H:%M:%S")
    rows = conn.execute("""SELECT u.*, EXISTS(SELECT 1 FROM shifts sh WHERE sh.user_id=u.id AND sh.logout_at IS NULL
                                   AND u.last_seen>=?) on_duty,
        (SELECT COUNT(*) FROM sales s WHERE s.staff_id=u.id AND date(s.created_at)=date('now','localtime')) bills_today,
        (SELECT COALESCE(SUM(total),0) FROM sales s WHERE s.staff_id=u.id AND date(s.created_at)=date('now','localtime')) revenue_today
        FROM users u ORDER BY CASE u.status WHEN 'pending' THEN 0 WHEN 'active' THEN 1 ELSE 2 END, u.role, u.username""",
                        (cutoff,)).fetchall()
    conn.close()
    return render_template("staff.html", people=rows)


@app.route("/staff/add", methods=["POST"])
@manager_required
def add_staff():
    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    role = request.form.get("role", "staff")
    if role not in ("staff", "manager") or (role == "manager" and g.user["role"] != "admin"):
        abort(403)
    if len(username) < 3 or "@" not in email or len(password) < 8:
        flash("Use a username of 3+ characters, a valid email and a password of 8+ characters.", "danger")
        return redirect(url_for("staff"))
    conn = db()
    if conn.execute("SELECT 1 FROM users WHERE lower(username)=lower(?) OR email=?", (username, email)).fetchone():
        flash("That username or email is already registered.", "danger")
    else:
        conn.execute("INSERT INTO users(username,email,password_hash,role,status) VALUES(?,?,?,?, 'active')",
                     (username, email, generate_password_hash(password), role))
        conn.commit()
        flash(f"{role.title()} account '{username}' created.", "success")
    conn.close()
    return redirect(url_for("staff"))


def managed_user_target(conn, id):
    u = conn.execute("SELECT * FROM users WHERE id=?", (id,)).fetchone()
    if not u:
        abort(404)
    if u["role"] == "admin":
        abort(403)
    if u["role"] == "manager" and g.user["role"] != "admin":
        abort(403)
    if u["role"] not in ("staff", "manager"):
        abort(403)
    return u


@app.route("/staff/<int:id>/status", methods=["POST"])
@manager_required
def staff_status(id):
    action = request.form.get("action")
    new = {"approve": "active", "enable": "active", "disable": "disabled"}.get(action)
    if not new:
        abort(400)
    conn = db()
    u = managed_user_target(conn, id)
    conn.execute("UPDATE users SET status=? WHERE id=?", (new, id))
    if new != "active":
        conn.execute("UPDATE shifts SET logout_at=? WHERE user_id=? AND logout_at IS NULL", (now(), id))
    conn.commit()
    conn.close()
    flash(f"{u['username']} is now {new}.", "success")
    return redirect(url_for("staff"))


@app.route("/staff/<int:id>/password", methods=["POST"])
@manager_required
def staff_password(id):
    password = request.form.get("password", "")
    if len(password) < 8:
        flash("The new password must contain at least 8 characters.", "danger")
        return redirect(url_for("staff"))
    conn = db()
    u = managed_user_target(conn, id)
    conn.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(password), id))
    conn.commit()
    conn.close()
    flash(f"Password for {u['username']} was reset.", "success")
    return redirect(url_for("staff"))


@app.route("/account/password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current = request.form.get("current_password", "")
        new = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")
        conn = db()
        record = conn.execute("SELECT password_hash FROM users WHERE id=?", (g.user["id"],)).fetchone()
        if not record or not check_password_hash(record["password_hash"], current):
            flash("Current password is incorrect.", "danger")
        elif len(new) < 8:
            flash("New password must contain at least 8 characters.", "danger")
        elif new != confirm:
            flash("New passwords do not match.", "danger")
        else:
            conn.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(new), g.user["id"]))
            conn.commit()
            flash("Your password has been changed.", "success")
            conn.close()
            return redirect(url_for("dashboard"))
        conn.close()
    return render_template("change_password.html")


init_db()

if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", 5000)),
            debug=os.environ.get("FLASK_DEBUG") == "1")
