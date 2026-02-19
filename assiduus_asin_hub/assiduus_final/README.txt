# ASIN Intelligence Hub — Assiduus Global

## Quick Start (Windows)

```
1. Double-click  setup.bat     ← one-time install
2. Double-click  start.bat     ← launch server
3. Open browser → http://localhost:5000
```

## Login Credentials

| Username   | Password    |
|------------|-------------|
| admin      | assiduus123 |
| operations | ops2024     |
| team       | asin@123    |

Add/remove users in the USERS dict at the top of app.py.

## File Structure

```
assiduus_asin_hub/
├── app.py                    ← Flask app (routes + session + lock)
├── scraper/
│   ├── __init__.py
│   └── amazon_scraper.py     ← Selenium automation (all 17 fields)
├── utils/
│   ├── __init__.py
│   └── logger.py             ← Console + rotating file logger
├── templates/
│   ├── login.html            ← Login page (untouched from frontend)
│   └── dashboard.html        ← Dashboard (error banner + spinner added)
├── static/
│   └── logo.jpg              ← Assiduus logo
├── logs/
│   └── app.log               ← Created automatically
├── requirements.txt
├── setup.bat                 ← Windows: install everything
└── start.bat                 ← Windows: start server
```

## What the Scraper Extracts

| Field | Source |
|---|---|
| title | #productTitle |
| category | Breadcrumb nav |
| price | Buy Box price |
| mrp | Strikethrough price |
| discount | Calculated from price vs MRP |
| availability | #availability span |
| seller | #sellerProfileTriggerId / #merchant-info |
| fulfillment | Page text + seller name heuristic |
| buybox | Presence of Add-to-Cart button |
| rating | #acrPopover |
| reviews | #acrCustomerReviewText |
| delivery | Delivery message block |
| listing | A+ content presence |

## Pincodes

Edit the PINCODES list in app.py to add/remove pincodes from the dropdown.

Currently included:
- 452018 (Indore)
- 400060 (Mumbai)
- 440008 (Nagpur)
- 110001 (Delhi)
- 560001 (Bangalore)
- 600001 (Chennai)
- 700001 (Kolkata)
- 500001 (Hyderabad)

## Troubleshooting

| Problem | Fix |
|---|---|
| Chrome opens then crashes | Run again — webdriver-manager will re-download ChromeDriver |
| CAPTCHA error | Wait 2-3 mins, then retry |
| Seller / Price = N/A | Amazon updated its layout; update CSS selectors in amazon_scraper.py |
| ModuleNotFoundError | Run from the project root folder, not from inside scraper/ |
