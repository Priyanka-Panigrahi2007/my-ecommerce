# ShopEasy - Flask E-commerce Website (No Database)

Moderate-level e-commerce project. Backend: Flask + Python. Storage: JSON files + Flask session (koi database nahi).

## Setup / Run karne ka tarika

```bash
# 1. Project folder me jao
cd ecommerce_app

# 2. Virtual environment banao (recommended)
python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

# 3. Dependencies install karo
pip install -r requirements.txt

# 4. App run karo
python app.py
```

Browser me kholo: **http://127.0.0.1:5000**

## Demo Login

- **Admin panel:** username `admin`, password `admin123` (already `data/users.json` me hai)
- Naya normal user banane ke liye `/signup` page use karo.

## Folder Structure

```
ecommerce_app/
├── app.py                  # Saare Flask routes
├── requirements.txt
├── data/
│   ├── products.json       # Product database (edit ya reset kar sakte ho)
│   ├── users.json          # Registered users (hashed passwords)
│   └── orders.json         # Placed orders
├── templates/              # Jinja2 HTML pages
└── static/
    ├── css/style.css
    └── js/script.js        # AJAX (fetch API) cart + filter logic
```

## Features

- Homepage: search + category filter + price range filter (bina page reload ke, fetch API se)
- Product detail page
- Cart: add / update quantity / remove (session-based, fetch API se)
- Signup / Login / Logout (Flask session, hashed passwords via Werkzeug)
- Checkout: dummy payment form (Card / UPI / COD) — koi real gateway nahi
- Order history (per-user, `data/orders.json` se)
- Admin panel: `/admin` route par products add / edit / delete kar sakte ho (`admin` role wale user ke liye)

## Important Notes

- Data JSON files me store hota hai — server restart karne par bhi data persist rahega (session cart chhod kar).
- `app.secret_key` production me change zaroor karna — abhi ek placeholder value hai.
- Yeh project demo/learning purpose ke liye hai — production-grade security (CSRF protection, rate limiting, real payment gateway) iske scope se bahar hai.
