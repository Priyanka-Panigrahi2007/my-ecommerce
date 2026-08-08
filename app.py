"""
app.py - Main Flask Application
E-commerce website with NO database - sirf JSON files + Flask session use ho rahe hain.
"""

import json
import os
from datetime import datetime
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash

app = Flask(__name__)
app.secret_key = "change-this-secret-key-in-production"  # session encrypt karne ke liye zaroori

from werkzeug.security import generate_password_hash, check_password_hash

# -------------------- FILE PATHS --------------------
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
PRODUCTS_FILE = os.path.join(DATA_DIR, "products.json")
USERS_FILE = os.path.join(DATA_DIR, "users.json")
ORDERS_FILE = os.path.join(DATA_DIR, "orders.json")


# -------------------- JSON HELPER FUNCTIONS --------------------
# Yeh functions baar baar JSON read/write karne ke liye reuse honge (DRY principle)

def load_json(filepath):
    """JSON file read karke Python list/dict return karta hai"""
    if not os.path.exists(filepath):
        return []
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(filepath, data):
    """Python list/dict ko JSON file me save karta hai"""
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def get_next_id(items):
    """Naya unique ID generate karta hai (list me sabse bada id + 1)"""
    if not items:
        return 1
    return max(item["id"] for item in items) + 1


# -------------------- AUTH DECORATORS --------------------
# Yeh decorators routes ko protect karte hain (login/admin check)

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            flash("Pehle login karein.", "error")
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session or session.get("role") != "admin":
            flash("Admin access required.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


# -------------------- CART HELPER --------------------
# Cart session me is format me store hota hai: {"3": 2, "7": 1}  -> product_id(string): quantity

def get_cart_details():
    """Session cart ko products ki full detail ke saath enrich karta hai (name, price, subtotal etc)"""
    cart = session.get("cart", {})
    products = load_json(PRODUCTS_FILE)
    products_by_id = {str(p["id"]): p for p in products}

    cart_items = []
    total = 0
    for pid, qty in cart.items():
        product = products_by_id.get(pid)
        if not product:
            continue  # product delete ho chuka hoga shayad
        subtotal = product["price"] * qty
        total += subtotal
        cart_items.append({
            "id": product["id"],
            "name": product["name"],
            "price": product["price"],
            "image": product["image"],
            "quantity": qty,
            "subtotal": subtotal
        })
    return cart_items, total


# ==================== HOMEPAGE / PRODUCT LISTING ====================

@app.route("/")
def index():
    products = load_json(PRODUCTS_FILE)
    categories = sorted(set(p["category"] for p in products))

    # Query params se filter (search, category, min_price, max_price)
    search = request.args.get("search", "").strip().lower()
    category = request.args.get("category", "")
    min_price = request.args.get("min_price", type=int)
    max_price = request.args.get("max_price", type=int)

    filtered = filter_products(products, search, category, min_price, max_price)

    cart_count = sum(session.get("cart", {}).values())
    return render_template(
        "index.html",
        products=filtered,
        categories=categories,
        search=search,
        selected_category=category,
        min_price=min_price,
        max_price=max_price,
        cart_count=cart_count
    )


def filter_products(products, search="", category="", min_price=None, max_price=None):
    """Shared filter logic - dono / route aur /api/products route isko use karte hain"""
    result = products
    if search:
        result = [p for p in result if search in p["name"].lower() or search in p["description"].lower()]
    if category:
        result = [p for p in result if p["category"] == category]
    if min_price is not None:
        result = [p for p in result if p["price"] >= min_price]
    if max_price is not None:
        result = [p for p in result if p["price"] <= max_price]
    return result


@app.route("/api/products")
def api_products():
    """AJAX endpoint - JavaScript fetch() isko call karega bina page reload ke search/filter ke liye"""
    products = load_json(PRODUCTS_FILE)
    search = request.args.get("search", "").strip().lower()
    category = request.args.get("category", "")
    min_price = request.args.get("min_price", type=int)
    max_price = request.args.get("max_price", type=int)

    filtered = filter_products(products, search, category, min_price, max_price)
    return jsonify(filtered)


# ==================== PRODUCT DETAIL ====================

@app.route("/product/<int:product_id>")
def product_detail(product_id):
    products = load_json(PRODUCTS_FILE)
    product = next((p for p in products if p["id"] == product_id), None)
    if not product:
        flash("Product nahi mila.", "error")
        return redirect(url_for("index"))
    cart_count = sum(session.get("cart", {}).values())
    return render_template("product_detail.html", product=product, cart_count=cart_count)


# ==================== CART ROUTES ====================

@app.route("/cart")
def cart():
    cart_items, total = get_cart_details()
    cart_count = sum(session.get("cart", {}).values())
    return render_template("cart.html", cart_items=cart_items, total=total, cart_count=cart_count)


@app.route("/api/cart/add", methods=["POST"])
def api_cart_add():
    """Fetch API se call hoga - product ko cart me add karta hai (session me)"""
    data = request.get_json()
    product_id = str(data.get("product_id"))
    qty = int(data.get("quantity", 1))

    cart = session.get("cart", {})
    cart[product_id] = cart.get(product_id, 0) + qty
    session["cart"] = cart
    session.modified = True

    cart_count = sum(cart.values())
    return jsonify({"success": True, "message": "Cart me add ho gaya", "cart_count": cart_count})


@app.route("/api/cart/update", methods=["POST"])
def api_cart_update():
    """Quantity update karta hai; agar 0 ya kam ho to item remove ho jaata hai"""
    data = request.get_json()
    product_id = str(data.get("product_id"))
    qty = int(data.get("quantity", 1))

    cart = session.get("cart", {})
    if qty <= 0:
        cart.pop(product_id, None)
    else:
        cart[product_id] = qty
    session["cart"] = cart
    session.modified = True

    cart_items, total = get_cart_details()
    cart_count = sum(cart.values())
    return jsonify({"success": True, "cart_items": cart_items, "total": total, "cart_count": cart_count})


@app.route("/api/cart/remove", methods=["POST"])
def api_cart_remove():
    data = request.get_json()
    product_id = str(data.get("product_id"))

    cart = session.get("cart", {})
    cart.pop(product_id, None)
    session["cart"] = cart
    session.modified = True

    cart_items, total = get_cart_details()
    cart_count = sum(cart.values())
    return jsonify({"success": True, "cart_items": cart_items, "total": total, "cart_count": cart_count})


# ==================== AUTHENTICATION ====================

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not username or not email or not password:
            flash("Saare fields fill karein.", "error")
            return redirect(url_for("signup"))

        users = load_json(USERS_FILE)
        if any(u["username"] == username for u in users):
            flash("Yeh username pehle se maujood hai.", "error")
            return redirect(url_for("signup"))

        new_user = {
            "id": get_next_id(users),
            "username": username,
            "email": email,
            "password": generate_password_hash(password),  # kabhi bhi plain password store mat karo
            "role": "customer"
        }
        users.append(new_user)
        save_json(USERS_FILE, users)

        flash("Signup successful! Ab login karein.", "success")
        return redirect(url_for("login"))

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        users = load_json(USERS_FILE)
        user = next((u for u in users if u["username"] == username), None)

        if user and check_password_hash(user["password"], password):
            session["username"] = user["username"]
            session["role"] = user.get("role", "customer")
            flash(f"Welcome back, {username}!", "success")
            next_page = request.args.get("next")
            return redirect(next_page or url_for("index"))
        else:
            flash("Galat username ya password.", "error")
            return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("username", None)
    session.pop("role", None)
    # Note: cart session me hi rehne dete hain taaki logout ke baad bhi cart na ude
    flash("Logout ho gaya.", "success")
    return redirect(url_for("index"))


# ==================== CHECKOUT ====================

@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    cart_items, total = get_cart_details()

    if not cart_items:
        flash("Aapka cart khali hai.", "error")
        return redirect(url_for("cart"))

    if request.method == "POST":
        # Dummy payment form data - real gateway nahi hai
        full_name = request.form.get("full_name")
        address = request.form.get("address")
        phone = request.form.get("phone")
        payment_method = request.form.get("payment_method")
        card_number = request.form.get("card_number", "")

        orders = load_json(ORDERS_FILE)
        new_order = {
            "id": get_next_id(orders),
            "username": session["username"],
            "items": cart_items,
            "total": total,
            "shipping": {
                "full_name": full_name,
                "address": address,
                "phone": phone
            },
            "payment_method": payment_method,
            "card_last4": card_number[-4:] if card_number else "N/A",
            "status": "Confirmed",
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        orders.append(new_order)
        save_json(ORDERS_FILE, orders)

        # Order complete hone ke baad cart khali kar do
        session["cart"] = {}
        session.modified = True

        flash("Order successfully place ho gaya!", "success")
        return redirect(url_for("orders"))

    cart_count = sum(session.get("cart", {}).values())
    return render_template("checkout.html", cart_items=cart_items, total=total, cart_count=cart_count)


# ==================== ORDER HISTORY ====================

@app.route("/orders")
@login_required
def orders():
    all_orders = load_json(ORDERS_FILE)
    my_orders = [o for o in all_orders if o["username"] == session.get("username")]
    my_orders.reverse()  # naya order sabse upar dikhe
    cart_count = sum(session.get("cart", {}).values())
    return render_template("orders.html", orders=my_orders, cart_count=cart_count)


# ==================== ADMIN PANEL ====================

@app.route("/admin")
@admin_required
def admin_dashboard():
    products = load_json(PRODUCTS_FILE)
    return render_template("admin.html", products=products)


@app.route("/admin/add", methods=["GET", "POST"])
@admin_required
def admin_add_product():
    if request.method == "POST":
        products = load_json(PRODUCTS_FILE)
        new_product = {
            "id": get_next_id(products),
            "name": request.form.get("name"),
            "category": request.form.get("category"),
            "price": int(request.form.get("price")),
            "description": request.form.get("description"),
            "image": request.form.get("image") or "https://picsum.photos/400/400",
            "stock": int(request.form.get("stock", 0))
        }
        products.append(new_product)
        save_json(PRODUCTS_FILE, products)
        flash("Product add ho gaya.", "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("admin_form.html", product=None, action="Add")


@app.route("/admin/edit/<int:product_id>", methods=["GET", "POST"])
@admin_required
def admin_edit_product(product_id):
    products = load_json(PRODUCTS_FILE)
    product = next((p for p in products if p["id"] == product_id), None)
    if not product:
        flash("Product nahi mila.", "error")
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":
        product["name"] = request.form.get("name")
        product["category"] = request.form.get("category")
        product["price"] = int(request.form.get("price"))
        product["description"] = request.form.get("description")
        product["image"] = request.form.get("image")
        product["stock"] = int(request.form.get("stock", 0))
        save_json(PRODUCTS_FILE, products)
        flash("Product update ho gaya.", "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("admin_form.html", product=product, action="Edit")


@app.route("/admin/delete/<int:product_id>", methods=["POST"])
@admin_required
def admin_delete_product(product_id):
    products = load_json(PRODUCTS_FILE)
    products = [p for p in products if p["id"] != product_id]
    save_json(PRODUCTS_FILE, products)
    flash("Product delete ho gaya.", "success")
    return redirect(url_for("admin_dashboard"))


# -------------------- MAIN --------------------
if __name__ == "__main__":
    app.run(debug=True)
