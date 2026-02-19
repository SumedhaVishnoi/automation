"""
app.py  —  ASIN Intelligence Hub (Assiduus Global)
====================================================
Flask app that:
  • Serves login.html  and  dashboard.html  (already built by frontend dev)
  • Handles session-based login / logout
  • On form submit, calls the real Selenium scraper and returns all 17 fields
    that the dashboard.html template expects

Run:
    python app.py
    → http://localhost:5000
"""

import threading
from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for, session

from scraper.amazon_scraper import AmazonScraper
from utils.logger import get_logger

# ─────────────────────────────────────────────────────────────────────────────
# App setup
# ─────────────────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = 'assiduus_secret_key_2024'

logger = get_logger("app")

# ─────────────────────────────────────────────────────────────────────────────
# Users  (add / remove here — no database needed)
# ─────────────────────────────────────────────────────────────────────────────
USERS = {
    'admin':      'assiduus123',
    'operations': 'ops2024',
    'team':       'asin@123',
}

# ─────────────────────────────────────────────────────────────────────────────
# Pincodes shown in the dashboard dropdown
# Add / remove pincodes here as needed
# ─────────────────────────────────────────────────────────────────────────────
PINCODES = [
    '452018',   # Indore
    '400060',   # Mumbai
    '440008',   # Nagpur
    '110001',   # Delhi
    '560001',   # Bangalore
    '600001',   # Chennai
    '700001',   # Kolkata
    '500001',   # Hyderabad
]

# ─────────────────────────────────────────────────────────────────────────────
# Global lock — only ONE Chrome browser runs at a time
# All concurrent form submits queue here safely
# ─────────────────────────────────────────────────────────────────────────────
_scraper_lock = threading.Lock()


# ─────────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/', methods=['GET', 'POST'])
def login():
    """Login page — renders login.html, handles form POST."""
    error = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()

        if username in USERS and USERS[username] == password:
            session['user'] = username
            logger.info("LOGIN  user='%s'", username)
            return redirect(url_for('dashboard'))

        error = 'Invalid username or password. Please try again.'
        logger.warning("FAILED LOGIN  user='%s'", username)

    return render_template('login.html', error=error)


@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    """
    Dashboard page — renders dashboard.html.
    On POST: runs the Selenium scraper and passes all result fields to the template.
    """
    if 'user' not in session:
        return redirect(url_for('login'))

    result  = None
    asin    = ''
    pincode = ''
    error   = None

    if request.method == 'POST':
        asin    = request.form.get('asin',    '').strip().upper()
        pincode = request.form.get('pincode', '').strip()

        if asin and pincode:
            logger.info("CHECK  user='%s'  asin='%s'  pincode='%s'",
                        session['user'], asin, pincode)

            # Acquire lock → only one browser at a time
            with _scraper_lock:
                logger.info("Lock acquired → scraping ASIN '%s'", asin)
                scraper     = AmazonScraper()
                scrape_data = scraper.check_product(asin, pincode)

            if scrape_data.get('success'):
                # Build the full result dict with all 17 keys dashboard.html needs
                result = _build_result(asin, pincode, scrape_data)
                logger.info("SUCCESS  seller='%s'  price='%s'",
                            result['seller'], result['price'])
            else:
                error = scrape_data.get('error', 'Unknown error occurred.')
                logger.warning("SCRAPE FAILED  asin='%s'  error='%s'", asin, error)
        else:
            error = 'Please enter an ASIN and select a pincode.'

    return render_template(
        'dashboard.html',
        user     = session['user'],
        result   = result,
        error    = error,
        asin     = asin,
        pincode  = pincode,
        pincodes = PINCODES,
    )


@app.route('/logout')
def logout():
    username = session.get('user', 'unknown')
    session.clear()
    logger.info("LOGOUT  user='%s'", username)
    return redirect(url_for('login'))


# ─────────────────────────────────────────────────────────────────────────────
# Result builder
# Maps the scraper's raw output → the 17-key dict that dashboard.html expects
# ─────────────────────────────────────────────────────────────────────────────

def _build_result(asin: str, pincode: str, scrape: dict) -> dict:
    """
    Takes the raw dict returned by AmazonScraper.check_product() and
    maps it to every key that dashboard.html renders.

    Keys dashboard.html needs:
        asin, pincode, url, title, category, price, mrp, discount,
        availability, seller, fulfillment, buybox, rating, reviews,
        delivery, listing, timestamp
    """
    raw_price  = scrape.get('price',  'N/A')
    raw_seller = scrape.get('seller', 'N/A')
    raw_title  = scrape.get('title',  'N/A')

    # Determine fulfillment method from seller name heuristic
    amazon_sellers = {'cloudtail', 'amazon', 'appario', 'cocoblu'}
    seller_lower   = raw_seller.lower()
    fulfillment    = 'Amazon' if any(s in seller_lower for s in amazon_sellers) else 'Seller'

    # Build Amazon product URL
    product_url = scrape.get('product_url',
                             f'https://www.amazon.in/dp/{asin}?th=1&psc=1')

    return {
        'asin':         asin,
        'pincode':      pincode,
        'url':          product_url,
        'title':        raw_title,
        'category':     scrape.get('category',     'N/A'),
        'price':        raw_price,
        'mrp':          scrape.get('mrp',          raw_price),   # fallback to price if MRP not found
        'discount':     scrape.get('discount',     'N/A'),
        'availability': scrape.get('availability', 'In Stock'),
        'seller':       raw_seller,
        'fulfillment':  fulfillment,
        'buybox':       scrape.get('buybox',       'Yes'),
        'rating':       scrape.get('rating',       'N/A'),
        'reviews':      scrape.get('reviews',      'N/A'),
        'delivery':     scrape.get('delivery',     'See product page'),
        'listing':      scrape.get('listing',      'N/A'),
        'timestamp':    datetime.now().strftime('%d %b %Y, %I:%M %p'),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    logger.info("=" * 55)
    logger.info("ASIN Intelligence Hub  →  http://localhost:5000")
    logger.info("=" * 55)
    app.run(debug=False, threaded=True, host='0.0.0.0', port=5000)
