# PUKHRAJ MASALE — Flask Shopping Website

A beginner-friendly Flask + SQLite starter store with a product catalogue, session cart, checkout form and order storage.

## 1) Install Python
Install Python 3.10 or newer from https://www.python.org/downloads/ .
On Windows, tick **Add Python to PATH** during installation.

## 2) Open the project folder in a terminal
```bash
cd pukhraj_masale_store
```

## 3) Create a virtual environment (recommended)
Windows:
```bash
py -m venv venv
venv\Scripts\activate
```
Mac/Linux:
```bash
python3 -m venv venv
source venv/bin/activate
```

## 4) Install dependencies
```bash
pip install -r requirements.txt
```

## 5) Run the website
```bash
python app.py
```
Open http://127.0.0.1:5000 in your browser.

The SQLite database `store.db` is created automatically on first run.

## Important customisation
- Edit `DEFAULT_PRODUCTS` in `app.py` to add your real products and prices. The sample products/prices are placeholders—verify them before publishing.
- Replace `919XXXXXXXXX` in `WHATSAPP_NUMBER` with your WhatsApp number (country code + number, digits only).
- Update brand story/contact details in `templates/about.html` and `templates/contact.html`.
- Replace the illustrated product emoji with real product photos by adding image files in `static/images/` and updating the product templates.
- Change `SECRET_KEY` to a long random secret before deployment. Set it as an environment variable.

## Orders and payments
Checkout currently saves customer orders in local SQLite and displays a WhatsApp follow-up link. It does **not** collect online payments. Add a trusted payment gateway (such as Razorpay) only after setting up a merchant account and server-side payment verification.

## Admin / privacy notes
This starter does not include a public admin dashboard. Orders are stored in `store.db` on the server. Keep the database private, use HTTPS in production, validate orders, and publish a privacy/return/shipping policy before accepting real customers.

## Deploying
For production, use a production WSGI server (for example Gunicorn), set `SECRET_KEY`, configure persistent database storage, and deploy behind HTTPS. Do not use Flask's debug server in production.
