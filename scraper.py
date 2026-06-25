import os
import sys
import time
import random
import logging
import subprocess
import json
import re

import config

logger = logging.getLogger(__name__)


# ── Chrome version detection ───────────────────────────────────────────────────

def get_chrome_version():
    """Detect Chrome major version — works on Windows (dev) and Linux (Docker)."""
    if sys.platform == 'win32':
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r'Software\Google\Chrome\BLBeacon'
            )
            version = winreg.QueryValueEx(key, 'version')[0]
            return version.split('.')[0]
        except Exception:
            pass
    for cmd in ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser']:
        try:
            out = subprocess.check_output(
                [cmd, '--version'], stderr=subprocess.DEVNULL
            ).decode()
            return out.strip().split()[-1].split('.')[0]
        except Exception:
            continue
    return None


# ── Human-like delays ──────────────────────────────────────────────────────────

def _human_delay(lo=0.8, hi=2.5):
    time.sleep(random.uniform(lo, hi))


# ── Selenium stealth driver builder ───────────────────────────────────────────

def _build_driver(download_dir=None):
    """
    Build a Selenium stealth Chrome driver — mirrors the proven TLIAD pattern.
    Uses plain webdriver.Chrome (no undetected_chromedriver conflicts).
    """
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    try:
        from selenium_stealth import stealth
    except ImportError:
        stealth = None

    opts = Options()
    if config.HEADLESS_MODE:
        opts.add_argument('--headless=new')
        opts.add_argument('--disable-gpu')

    opts.add_argument('--no-sandbox')
    opts.add_argument('--disable-dev-shm-usage')
    opts.add_argument('--window-size=1920,1080')
    opts.add_argument('--disable-blink-features=AutomationControlled')
    opts.add_argument(
        'user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/131.0.0.0 Safari/537.36'
    )

    prefs = {'download.prompt_for_download': False}
    if download_dir:
        prefs['download.default_directory'] = os.path.abspath(download_dir)
        prefs['download.directory_upgrade'] = True
    opts.add_experimental_option('prefs', prefs)
    opts.add_experimental_option('excludeSwitches', ['enable-automation'])
    opts.add_experimental_option('useAutomationExtension', False)

    chrome_ver = get_chrome_version()
    logger.info(f'Detected Chrome major version: {chrome_ver}')

    driver = webdriver.Chrome(options=opts)
    driver.set_page_load_timeout(config.WAIT_TIMEOUT * 2)

    if stealth is not None:
        stealth(
            driver,
            languages=['en-US', 'en'],
            vendor='Google Inc.',
            platform='Win32',
            webgl_vendor='Intel Inc.',
            renderer='Intel Iris OpenGL Engine',
            fix_hairline=True,
        )
        logger.info('Selenium stealth applied')

    # Suppress navigator.webdriver flag via CDP
    driver.execute_cdp_cmd(
        'Page.addScriptToEvaluateOnNewDocument',
        {'source': 'Object.defineProperty(navigator,"webdriver",{get:()=>undefined})'},
    )

    logger.info('Chrome driver ready')
    return driver


# ── Main scrape function ───────────────────────────────────────────────────────

def scrape_page():
    """
    Navigate to https://www.copera.org/asset-allocation like a human,
    extract the date string (e.g. 'As of September 30, 2025') and
    all raw HTML table content.

    Returns
    -------
    dict with keys:
        'date_str'    : str  — raw text from the "As of …" heading
        'html'        : str  — full page_source (for BeautifulSoup parsing in extractor)
        'tables_html' : list[str] — list of outer HTML for each <table> element found
    """
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC

    driver = _build_driver()
    result = {'date_str': None, 'html': None, 'tables_html': []}

    try:
        logger.info(f'Navigating to {config.BASE_URL}')
        driver.get(config.BASE_URL)
        _human_delay(2, 4)

        # Wait for the main content section to be present
        WebDriverWait(driver, config.WAIT_TIMEOUT).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'table'))
        )
        _human_delay(1, 2)

        # Scroll down slowly to mimic human reading
        total_height = driver.execute_script('return document.body.scrollHeight')
        scroll_step = total_height // 6
        for i in range(1, 7):
            driver.execute_script(f'window.scrollTo(0, {scroll_step * i});')
            _human_delay(0.4, 0.9)

        _human_delay(1, 2)

        page_source = driver.page_source
        result['html'] = page_source

        # ── Extract the "As of …" date heading ────────────────────────────────
        date_str = None

        # Strategy 1: look for <h2> containing "As of"
        try:
            headings = driver.find_elements(By.CSS_SELECTOR, 'h2, h3, h4, p')
            for el in headings:
                text = el.text.strip()
                if re.search(r'as\s+of\s+\w+\s+\d+,\s*\d{4}', text, re.IGNORECASE):
                    date_str = text
                    logger.info(f'Found date heading: {date_str}')
                    break
        except Exception as e:
            logger.warning(f'Date heading search failed: {e}')

        # Strategy 2: scan raw HTML with regex
        if not date_str:
            m = re.search(
                r'As\s+of\s+([A-Za-z]+\s+\d{1,2},\s*\d{4})',
                page_source,
                re.IGNORECASE
            )
            if m:
                date_str = f'As of {m.group(1)}'
                logger.info(f'Date extracted via regex: {date_str}')

        result['date_str'] = date_str

        # ── Collect table outer HTML for logging / debugging ──────────────────
        tables = driver.find_elements(By.CSS_SELECTOR, 'figure table, table')
        result['tables_html'] = [t.get_attribute('outerHTML') for t in tables]
        logger.info(f'Found {len(result["tables_html"])} tables on page')

    except Exception as e:
        logger.exception(f'Scraping failed: {e}')
        raise
    finally:
        driver.quit()

    return result


# ── Date check helpers ─────────────────────────────────────────────────────────

def _date_str_to_period(date_str):
    """
    Convert 'As of September 30, 2025' → '2025-Q3'
    Returns None if parsing fails.
    """
    month_to_quarter = {
        1: 'Q1', 2: 'Q1', 3: 'Q1',
        4: 'Q2', 5: 'Q2', 6: 'Q2',
        7: 'Q3', 8: 'Q3', 9: 'Q3',
        10: 'Q4', 11: 'Q4', 12: 'Q4',
    }
    from datetime import datetime
    patterns = [
        r'As\s+of\s+([A-Za-z]+)\s+\d{1,2},\s*(\d{4})',
        r'([A-Za-z]+)\s+\d{1,2},\s*(\d{4})',
    ]
    for pat in patterns:
        m = re.search(pat, date_str, re.IGNORECASE)
        if m:
            month_name, year = m.group(1), m.group(2)
            try:
                dt = datetime.strptime(month_name, '%B')
                q = month_to_quarter[dt.month]
                return f'{year}-{q}'
            except Exception:
                continue
    return None


def load_state():
    """Load last-seen period from the state JSON file."""
    os.makedirs(config.MASTER_DIR, exist_ok=True)
    if os.path.exists(config.STATE_FILE):
        with open(config.STATE_FILE, 'r') as f:
            return json.load(f)
    return {}


def save_state(state):
    """Persist state to the JSON file."""
    os.makedirs(config.MASTER_DIR, exist_ok=True)
    with open(config.STATE_FILE, 'w') as f:
        json.dump(state, f, indent=2)


def check_new_data(date_str):
    """
    Compare the website date against the last-seen period.

    Returns (is_new: bool, period: str)
    """
    period = _date_str_to_period(date_str)
    if not period:
        logger.warning(f'Could not parse period from: {date_str!r}')
        return True, period   # proceed if we can't tell

    state = load_state()
    last_period = state.get('last_period')
    logger.info(f'Website period: {period} | Last seen: {last_period}')

    if period == last_period:
        logger.info('No new data — period unchanged.')
        return False, period

    return True, period


# ── Public entry point ─────────────────────────────────────────────────────────

def download():
    """
    Full scrape workflow.

    Returns
    -------
    dict: {
        'date_str' : str,
        'period'   : str,       e.g. '2025-Q3'
        'html'     : str,       full page source
        'tables_html': list[str]
        'is_new'   : bool
    }
    Raises RuntimeError if the scrape fails.
    """
    os.makedirs(config.DOWNLOAD_DIR, exist_ok=True)

    scraped = scrape_page()

    date_str = scraped.get('date_str')
    if not date_str:
        raise RuntimeError('Could not find the "As of …" date on the page.')

    period = _date_str_to_period(date_str)

    if config.BYPASS_DATE_CHECK:
        logger.info('BYPASS_DATE_CHECK=True — skipping freshness check')
        is_new = True
    else:
        is_new, period = check_new_data(date_str)

    scraped['period'] = period
    scraped['is_new'] = is_new

    return scraped
