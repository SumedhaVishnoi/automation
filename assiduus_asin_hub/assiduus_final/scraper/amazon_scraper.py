"""
scraper/amazon_scraper.py  —  Amazon.in Selenium Automation
=============================================================
Extracts every field that dashboard.html displays:

    Core:      title, category, price, mrp, discount
    Seller:    seller, fulfillment, buybox
    Stock:     availability, delivery
    Ratings:   rating, reviews
    Meta:      listing quality, product_url

ChromeDriver is auto-downloaded by webdriver-manager.
Browser is NOT headless (better anti-bot fingerprint, easier to demo).
A fresh browser is opened and closed for every single request.
"""

import os
import re
import time
import random
from typing import Optional

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    ElementClickInterceptedException,
    WebDriverException,
)

from utils.logger import get_logger

logger = get_logger("scraper")

# ─────────────────────────────────────────────────────────────────────────────
# Timing
# ─────────────────────────────────────────────────────────────────────────────
PAGE_LOAD_TIMEOUT = 30
ELEMENT_TIMEOUT   = 15
SLEEP_MIN         = 1.0
SLEEP_MAX         = 2.5

# ─────────────────────────────────────────────────────────────────────────────
# Selectors  (multiple fallbacks per field — Amazon changes DOM regularly)
# ─────────────────────────────────────────────────────────────────────────────

LOCATION_BTN = [
    "#nav-global-location-popover-link",
    "#glow-ingress-block",
    "#nav-global-location-slot",
]
PINCODE_INPUT = [
    "#GLUXZipUpdateInput",
    "input[placeholder*='PIN']",
    "input[placeholder*='pincode']",
    "input[name='glux_zip_update_input']",
]
APPLY_BTN = [
    "#GLUXZipUpdate input[type='submit']",
    ".a-popover-footer input[type='submit']",
    "input[aria-labelledby='GLUXZipUpdate-announce']",
    "span#GLUXZipUpdate input",
    ".a-button-primary input[type='submit']",
]

TITLE_SEL = [
    "#productTitle",
    "#title span",
    "h1.a-size-large",
]
PRICE_SEL = [
    ".priceToPay .a-offscreen",
    "#corePrice_feature_div .a-price .a-offscreen",
    "#priceblock_ourprice",
    "#priceblock_dealprice",
    ".a-price .a-offscreen",
    "#apex_offerDisplay_desktop .a-price .a-offscreen",
    "#price_inside_buybox",
    "#newBuyBoxPrice",
]
MRP_SEL = [
    ".basisPrice .a-offscreen",
    "#corePriceDisplay_desktop_feature_div .a-text-price .a-offscreen",
    "span.a-price.a-text-price .a-offscreen",
    ".a-text-strike",
]
SELLER_SEL = [
    "#sellerProfileTriggerId",
    "#merchant-info a",
    ".offer-display-feature-text a",
    "#tabular-buybox-truncate-0 .tabular-buybox-text a",
    "#tabular-buybox .tabular-buybox-text a",
    "#soldByThirdParty a",
    ".mbcMerchantName",
]
AVAILABILITY_SEL = [
    "#availability span",
    "#outOfStock .a-color-price",
    "#deliveryBlockMessage",
    "#mir-layout-DELIVERY_BLOCK span",
    ".a-color-success",
]
DELIVERY_SEL = [
    "#mir-layout-DELIVERY_BLOCK-slot-PRIMARY_DELIVERY_MESSAGE_LARGE span",
    "#deliveryMessageMirId span",
    "#ddmDeliveryMessage",
    "#contextualIngressPtLabel_deliveryShortLine",
    "#amazonGlobal_feature_div .a-color-secondary",
    "[data-csa-c-slot-id='delivery-sla-primary'] span",
]
RATING_SEL = [
    "#acrPopover span.a-size-base",
    "#averageCustomerReviews .a-icon-alt",
    "span[data-hook='rating-out-of-text']",
]
REVIEWS_SEL = [
    "#acrCustomerReviewText",
    "span[data-hook='total-review-count']",
    "#ratings-count",
]
CATEGORY_SEL = [
    "#wayfinding-breadcrumbs_feature_div ul li:last-child span",
    ".a-breadcrumb li:last-child span",
    "#nav-subnav .nav-a-content",
]
DISCOUNT_SEL = [
    ".savingsPercentage",
    ".a-color-price .a-text-bold",
    "#dealprice_savings .priceBlockSavingsString",
    ".reinventPriceSavingsPercentageMargin",
]
BUYBOX_SEL = [
    "#buybox",
    "#buy-now-button",
    "#add-to-cart-button",
    "#submit.add-to-cart-announce",
]
FULFILLMENT_SEL = [
    "#fulfilledByThirdParty",
    "#tabular-buybox .tabular-buybox-text",
    "#merchant-info",
]
LISTING_SEL = [
    "#aplusBrandStory_feature_div",
    "#aplus",
    "#aplus3p_feature_div",
]

CAPTCHA_XPATHS = [
    "//form[@action='/errors/validateCaptcha']",
    "//*[contains(text(),'Enter the characters you see below')]",
    "//*[contains(text(),'Type the characters')]",
    "//*[contains(text(),'Sorry, we just need to make sure')]",
]


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _sleep(lo: float = SLEEP_MIN, hi: float = SLEEP_MAX) -> None:
    time.sleep(random.uniform(lo, hi))


def _text(driver, selectors: list) -> Optional[str]:
    """Try a list of CSS selectors, return first non-empty text found."""
    for sel in selectors:
        try:
            el = driver.find_element(By.CSS_SELECTOR, sel)
            t  = (el.get_attribute("textContent") or el.text or "").strip()
            if t:
                return t
        except NoSuchElementException:
            continue
    return None


def _get_chrome_options() -> Options:
    """Build Chrome options shared across all driver strategies."""
    options = Options()
    options.add_argument("--start-maximized")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-infobars")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
    return options


def _clear_wdm_cache() -> None:
    """
    Delete the webdriver-manager cache folder.
    Fixes [WinError 193] caused by a corrupted / wrong-arch cached ChromeDriver.
    """
    import shutil
    cache_paths = []

    # Default WDM cache location
    home = os.path.expanduser("~")
    cache_paths.append(os.path.join(home, ".wdm"))

    # Also check LOCALAPPDATA on Windows
    localappdata = os.environ.get("LOCALAPPDATA", "")
    if localappdata:
        cache_paths.append(os.path.join(localappdata, ".wdm"))

    for path in cache_paths:
        if os.path.isdir(path):
            try:
                shutil.rmtree(path)
                logger.info("Cleared WDM cache: %s", path)
            except Exception as e:
                logger.warning("Could not clear WDM cache at %s: %s", path, e)


def _build_driver() -> webdriver.Chrome:
    """
    Create a Chrome WebDriver using multiple fallback strategies.

    Strategy 1 — webdriver-manager (normal, cached download)
    Strategy 2 — webdriver-manager with cache cleared  (fixes WinError 193)
    Strategy 3 — Selenium's built-in ChromeDriverManager (selenium ≥ 4.6)
    Strategy 4 — chromedriver from system PATH

    [WinError 193] means the cached ChromeDriver binary is corrupted or the
    wrong architecture.  Clearing the cache and re-downloading always fixes it.
    """
    options = _get_chrome_options()

    last_error = None

    # ── Strategy 1: webdriver-manager (use cache if available) ───────────────
    try:
        from webdriver_manager.chrome import ChromeDriverManager
        path = ChromeDriverManager().install()
        logger.info("Strategy 1: WDM path = %s", path)
        service = Service(executable_path=path)
        driver  = webdriver.Chrome(service=service, options=options)
        logger.info("Strategy 1 SUCCESS")
        _patch_driver(driver)
        return driver
    except Exception as e:
        last_error = e
        logger.warning("Strategy 1 failed: %s", e)

    # ── Strategy 2: clear WDM cache, re-download ─────────────────────────────
    # This is the direct fix for [WinError 193] — stale/corrupted cache
    try:
        _clear_wdm_cache()
        from webdriver_manager.chrome import ChromeDriverManager
        # Force fresh download by creating a new manager instance after cache clear
        path = ChromeDriverManager().install()
        logger.info("Strategy 2 (cache cleared): WDM path = %s", path)

        # Verify the file is actually executable (not a JSON/text file)
        if os.path.isfile(path) and os.path.getsize(path) > 100_000:
            service = Service(executable_path=path)
            driver  = webdriver.Chrome(service=service, options=options)
            logger.info("Strategy 2 SUCCESS")
            _patch_driver(driver)
            return driver
        else:
            raise RuntimeError(f"Downloaded file looks invalid: {path} "
                               f"({os.path.getsize(path)} bytes)")
    except Exception as e:
        last_error = e
        logger.warning("Strategy 2 failed: %s", e)

    # ── Strategy 3: Selenium's own driver manager (selenium ≥ 4.6) ───────────
    try:
        from selenium.webdriver.chrome.service import Service as ChromeService
        from selenium.webdriver.common.driver_finder import DriverFinder   # selenium 4.6+
        service = ChromeService()
        driver  = webdriver.Chrome(service=service, options=options)
        logger.info("Strategy 3 (Selenium built-in) SUCCESS")
        _patch_driver(driver)
        return driver
    except Exception as e:
        last_error = e
        logger.warning("Strategy 3 failed: %s", e)

    # ── Strategy 4: chromedriver on system PATH ───────────────────────────────
    try:
        service = Service()   # no executable_path → uses PATH
        driver  = webdriver.Chrome(service=service, options=options)
        logger.info("Strategy 4 (system PATH) SUCCESS")
        _patch_driver(driver)
        return driver
    except Exception as e:
        last_error = e
        logger.warning("Strategy 4 failed: %s", e)

    # All strategies failed
    raise RuntimeError(
        f"Could not start Chrome. All 4 driver strategies failed.\n"
        f"Last error: {last_error}\n\n"
        "MANUAL FIX:\n"
        "  1. Check your Chrome version: chrome://settings/help\n"
        "  2. Download matching ChromeDriver from https://chromedriver.chromium.org/downloads\n"
        "  3. Place chromedriver.exe in the same folder as app.py\n"
    )


def _patch_driver(driver: webdriver.Chrome) -> None:
    """Apply anti-detection patch and page-load timeout after driver is created."""
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {"source": "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"},
    )
    driver.set_page_load_timeout(PAGE_LOAD_TIMEOUT)


# ─────────────────────────────────────────────────────────────────────────────
# Main scraper class
# ─────────────────────────────────────────────────────────────────────────────

class AmazonScraper:
    """One instance per /dashboard POST. Opens, scrapes, always closes Chrome."""

    def check_product(self, asin: str, pincode: str) -> dict:
        driver = None
        try:
            driver = _build_driver()
            return self._scrape(driver, asin, pincode)
        except WebDriverException as e:
            err_str = str(e)
            logger.error("WebDriverException: %s", e, exc_info=True)
            if "193" in err_str or "Win32" in err_str:
                msg = (
                    "ChromeDriver architecture mismatch (WinError 193). "
                    "The app will auto-fix this on the next click — please try again."
                )
            elif "executable needs to be in PATH" in err_str:
                msg = "ChromeDriver not found. Please run setup.bat again to install it."
            else:
                msg = f"Browser error: {err_str[:250]}"
            return {"success": False, "error": msg}
        except Exception as e:
            logger.error("Unexpected error: %s", e, exc_info=True)
            return {"success": False, "error": f"Unexpected error: {str(e)[:250]}"}
        finally:
            if driver:
                try:
                    driver.quit()
                    logger.info("Browser closed.")
                except Exception:
                    pass

    # ─────────────────────────────────────────────────────────────────────────
    # Pipeline
    # ─────────────────────────────────────────────────────────────────────────

    def _scrape(self, driver, asin: str, pincode: str) -> dict:
        url = f"https://www.amazon.in/dp/{asin}?th=1&psc=1"
        logger.info("Opening: %s", url)
        driver.get(url)
        _sleep()

        if self._is_captcha(driver):
            return {"success": False,
                    "error": "CAPTCHA detected. Please wait a few minutes and try again."}

        if not self._is_product_page(driver):
            return {"success": False,
                    "error": f"No product found for ASIN '{asin}'. Please verify the ASIN."}

        # Set delivery pincode
        err = self._set_pincode(driver, pincode)
        if err:
            return err

        _sleep(2.0, 3.5)

        if self._is_captcha(driver):
            return {"success": False,
                    "error": "CAPTCHA appeared after changing pincode."}

        # ── Extract all fields ────────────────────────────────────────────────
        product_url  = driver.current_url
        title        = self._get_title(driver)
        price        = self._get_price(driver)
        mrp          = self._get_mrp(driver)
        discount     = self._get_discount(driver, price, mrp)
        seller       = self._get_seller(driver)
        availability = self._get_availability(driver)
        delivery     = self._get_delivery(driver)
        rating       = self._get_rating(driver)
        reviews      = self._get_reviews(driver)
        category     = self._get_category(driver)
        fulfillment  = self._get_fulfillment(driver, seller)
        buybox       = self._get_buybox(driver)
        listing      = self._get_listing_quality(driver)

        # Require at minimum price + seller — everything else has fallbacks
        if price is None and seller is None:
            return {
                "success": False,
                "error": (
                    f"Could not extract data for ASIN '{asin}' at pincode '{pincode}'. "
                    "Product may be unavailable in this area, or Amazon updated its layout."
                ),
            }

        logger.info("Extracted — title='%s'  price='%s'  seller='%s'",
                    (title or "")[:60], price, seller)

        return {
            "success":      True,
            "product_url":  product_url,
            "title":        title        or "N/A",
            "category":     category     or "N/A",
            "price":        price        or "N/A",
            "mrp":          mrp          or price or "N/A",
            "discount":     discount     or "N/A",
            "availability": availability or "In Stock",
            "seller":       seller       or "N/A",
            "fulfillment":  fulfillment,
            "buybox":       buybox,
            "rating":       rating       or "N/A",
            "reviews":      reviews      or "N/A",
            "delivery":     delivery     or "See product page",
            "listing":      listing,
        }

    # ─────────────────────────────────────────────────────────────────────────
    # Pincode dialog
    # ─────────────────────────────────────────────────────────────────────────

    def _set_pincode(self, driver, pincode: str) -> Optional[dict]:
        wait = WebDriverWait(driver, ELEMENT_TIMEOUT)

        # Step 1 — open dialog
        opened = False
        for sel in LOCATION_BTN:
            try:
                btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, sel)))
                driver.execute_script("arguments[0].click();", btn)
                logger.info("Location dialog opened via: %s", sel)
                opened = True
                _sleep(0.8, 1.5)
                break
            except (TimeoutException, NoSuchElementException, ElementClickInterceptedException):
                continue

        if not opened:
            return {"success": False,
                    "error": "Could not open the delivery location dialog. Amazon may have updated its layout."}

        # Step 2 — type pincode
        typed = False
        for sel in PINCODE_INPUT:
            try:
                box = wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, sel)))
                box.clear()
                _sleep(0.3, 0.6)
                box.send_keys(pincode)
                logger.info("Typed pincode '%s'", pincode)
                typed = True
                _sleep(0.5, 1.0)
                break
            except (TimeoutException, NoSuchElementException):
                continue

        if not typed:
            return {"success": False, "error": "Could not find the pincode input field."}

        # Step 3 — click Apply
        applied = False
        for sel in APPLY_BTN:
            try:
                btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, sel)))
                driver.execute_script("arguments[0].click();", btn)
                logger.info("Clicked Apply")
                applied = True
                _sleep(1.0, 2.0)
                break
            except (TimeoutException, NoSuchElementException, ElementClickInterceptedException):
                continue

        if not applied:
            # Fallback: press Enter
            for sel in PINCODE_INPUT:
                try:
                    driver.find_element(By.CSS_SELECTOR, sel).send_keys(Keys.RETURN)
                    applied = True
                    _sleep(1.0, 2.0)
                    break
                except NoSuchElementException:
                    continue

        if not applied:
            return {"success": False,
                    "error": "Entered pincode but could not click Apply button."}

        return None  # success

    # ─────────────────────────────────────────────────────────────────────────
    # Field extractors
    # ─────────────────────────────────────────────────────────────────────────

    def _get_title(self, driver) -> Optional[str]:
        t = _text(driver, TITLE_SEL)
        return t.strip() if t else None

    def _get_price(self, driver) -> Optional[str]:
        for sel in PRICE_SEL:
            try:
                el = driver.find_element(By.CSS_SELECTOR, sel)
                t  = (el.get_attribute("textContent") or el.text or "").strip()
                if t and ("₹" in t or re.search(r'\d', t)):
                    # Clean up duplicated price strings like "₹1,499₹1,499"
                    t = re.sub(r'(₹[\d,]+)\1', r'\1', t)
                    return t.split("\n")[0].strip()
            except NoSuchElementException:
                continue
        return None

    def _get_mrp(self, driver) -> Optional[str]:
        for sel in MRP_SEL:
            try:
                el = driver.find_element(By.CSS_SELECTOR, sel)
                t  = (el.get_attribute("textContent") or el.text or "").strip()
                if t and ("₹" in t or re.search(r'\d', t)):
                    return t.split("\n")[0].strip()
            except NoSuchElementException:
                continue
        return None

    def _get_discount(self, driver, price: Optional[str], mrp: Optional[str]) -> Optional[str]:
        # Try direct scrape first
        t = _text(driver, DISCOUNT_SEL)
        if t and "%" in t:
            return t.strip().replace("(", "").replace(")", "")

        # Calculate from price vs MRP
        if price and mrp:
            try:
                p = float(re.sub(r'[^\d.]', '', price.replace(',', '')))
                m = float(re.sub(r'[^\d.]', '', mrp.replace(',', '')))
                if m > p > 0:
                    pct = round((m - p) / m * 100)
                    return f"{pct}% off"
            except (ValueError, ZeroDivisionError):
                pass
        return None

    def _get_seller(self, driver) -> Optional[str]:
        for sel in SELLER_SEL:
            try:
                el = driver.find_element(By.CSS_SELECTOR, sel)
                t  = el.text.strip()
                if t:
                    return t
            except NoSuchElementException:
                continue
        return None

    def _get_availability(self, driver) -> str:
        t = _text(driver, AVAILABILITY_SEL)
        if t:
            t = t.strip()
            if any(kw in t.lower() for kw in ["in stock", "available", "ships"]):
                return "In Stock"
            if any(kw in t.lower() for kw in ["out of stock", "unavailable", "currently"]):
                return "Out of Stock"
            return t
        # If we can see an Add to Cart button, it's in stock
        try:
            driver.find_element(By.CSS_SELECTOR, "#add-to-cart-button")
            return "In Stock"
        except NoSuchElementException:
            pass
        return "In Stock"  # default assumption if page loaded fine

    def _get_delivery(self, driver) -> Optional[str]:
        for sel in DELIVERY_SEL:
            try:
                el = driver.find_element(By.CSS_SELECTOR, sel)
                t  = (el.get_attribute("textContent") or el.text or "").strip()
                # Only return meaningful delivery messages
                if t and len(t) > 5 and any(
                    kw in t.lower()
                    for kw in ["delivery", "deliver", "tomorrow", "today", "free",
                               "arrive", "get it", "ships", "dispatched"]
                ):
                    return t[:120]  # cap length
            except NoSuchElementException:
                continue
        return None

    def _get_rating(self, driver) -> Optional[str]:
        for sel in RATING_SEL:
            try:
                el = driver.find_element(By.CSS_SELECTOR, sel)
                t  = (el.get_attribute("textContent") or el.text or "").strip()
                # Extract just the number e.g. "4.3 out of 5" → "4.3"
                m = re.search(r'(\d+\.?\d*)\s*out\s*of\s*5', t)
                if m:
                    return m.group(1)
                m = re.search(r'(\d+\.?\d*)', t)
                if m and float(m.group(1)) <= 5:
                    return m.group(1)
            except NoSuchElementException:
                continue
        return None

    def _get_reviews(self, driver) -> Optional[str]:
        for sel in REVIEWS_SEL:
            try:
                el = driver.find_element(By.CSS_SELECTOR, sel)
                t  = (el.get_attribute("textContent") or el.text or "").strip()
                # Extract numeric count e.g. "1,240 ratings" → "1,240"
                m = re.search(r'([\d,]+)', t)
                if m:
                    return m.group(1)
            except NoSuchElementException:
                continue
        return None

    def _get_category(self, driver) -> Optional[str]:
        for sel in CATEGORY_SEL:
            try:
                els = driver.find_elements(By.CSS_SELECTOR, sel)
                if els:
                    # Take the last breadcrumb item (most specific category)
                    t = els[-1].text.strip()
                    if t:
                        return t
            except NoSuchElementException:
                continue
        return None

    def _get_fulfillment(self, driver, seller: Optional[str]) -> str:
        """
        Check if "Fulfilled by Amazon" is mentioned on the page.
        Falls back to seller name heuristic.
        """
        try:
            page = driver.page_source.lower()
            if "fulfilled by amazon" in page or "amazon fulfilled" in page:
                return "Amazon"
        except Exception:
            pass

        # Heuristic from seller name
        if seller:
            amazon_indicators = ['cloudtail', 'amazon', 'appario', 'cocoblu']
            if any(ind in seller.lower() for ind in amazon_indicators):
                return "Amazon"
        return "Seller"

    def _get_buybox(self, driver) -> str:
        """Return 'Yes' if the Add-to-Cart or Buy Now button is present."""
        for sel in BUYBOX_SEL:
            try:
                el = driver.find_element(By.CSS_SELECTOR, sel)
                if el.is_displayed():
                    return "Yes"
            except NoSuchElementException:
                continue
        return "No"

    def _get_listing_quality(self, driver) -> str:
        """
        Return 'A+' if A+ content is present on the page, else 'Standard'.
        """
        for sel in LISTING_SEL:
            try:
                el = driver.find_element(By.CSS_SELECTOR, sel)
                if el.is_displayed():
                    return "A+"
            except NoSuchElementException:
                continue
        return "Standard"

    # ─────────────────────────────────────────────────────────────────────────
    # Guards
    # ─────────────────────────────────────────────────────────────────────────

    def _is_captcha(self, driver) -> bool:
        for xp in CAPTCHA_XPATHS:
            try:
                if driver.find_elements(By.XPATH, xp):
                    return True
            except Exception:
                pass
        return False

    def _is_product_page(self, driver) -> bool:
        title = driver.title.lower()
        if any(kw in title for kw in ("page not found", "404", "robot check", "sorry")):
            return False
        try:
            WebDriverWait(driver, 8).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "#productTitle, #title, #dp, #dp-container")
                )
            )
            return True
        except TimeoutException:
            return "amazon.in" in driver.current_url
