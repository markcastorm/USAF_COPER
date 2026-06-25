import re
import logging
import pandas as pd
from bs4 import BeautifulSoup

import config

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
#  Helper utilities
# ══════════════════════════════════════════════════════════════════════════════

def _normalise(text):
    """Strip trailing asterisks, extra whitespace, and normalise to lowercase."""
    if not text:
        return ''
    return re.sub(r'\s+', ' ', text.strip().rstrip('*').strip()).lower()


def _canonicalise_asset_class(raw):
    """Map a raw asset-class label to the canonical name via config.ASSET_CLASS_ALIASES."""
    key = _normalise(raw)
    # Direct lookup
    if key in config.ASSET_CLASS_ALIASES:
        return config.ASSET_CLASS_ALIASES[key]
    # Partial / substring lookup
    for alias, canonical in config.ASSET_CLASS_ALIASES.items():
        if alias in key or key in alias:
            return canonical
    return None   # unrecognised


def _parse_pct(value):
    """
    Parse a percentage string like '51.0%', '51%', '0%' → float (e.g. 51.0).
    Returns None if unparseable.
    """
    if value is None:
        return None
    cleaned = str(value).strip().replace('%', '').replace(',', '').strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def _parse_market_value(value):
    """
    Parse market value strings like '$41,703', '41703', '41,703' → float (millions).
    Returns None if unparseable.
    """
    if value is None:
        return None
    cleaned = re.sub(r'[\$,\s]', '', str(value)).strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


# ══════════════════════════════════════════════════════════════════════════════
#  Dynamic table finder
# ══════════════════════════════════════════════════════════════════════════════

def _find_tables(soup):
    """
    Locate the two key tables in the page soup using semantic/contextual clues
    rather than hardcoded selectors. Returns a dict:
        {
            'asset_alloc' : BeautifulSoup <table> element or None,
            'market_value': BeautifulSoup <table> element or None,
        }
    The approach:
    1. Find every <table> on the page.
    2. Score each table based on:
       - header text containing known keywords
       - caption or preceding heading text
    """
    results = {'asset_alloc': None, 'market_value': None}

    all_tables = soup.find_all('table')
    logger.info(f'Total <table> elements found: {len(all_tables)}')

    asset_alloc_keywords   = {'policy benchmark', 'long-term target', 'permissible range', 'asset class'}
    market_value_keywords  = {'market value', '% of total fund', 'portfolio', 'year-to-date'}

    for table in all_tables:
        # Collect all header/caption text from this table
        headers_text = set()
        for th in table.find_all(['th', 'td']):
            headers_text.add(_normalise(th.get_text()))

        # Also check the figure caption and preceding heading
        context_text = set()
        fig = table.find_parent('figure')
        if fig:
            cap = fig.find('figcaption')
            if cap:
                context_text.add(_normalise(cap.get_text()))
        # Look at the preceding sibling headings (h2, h3, h4)
        for sib in table.find_all_previous(['h1', 'h2', 'h3', 'h4', 'p'], limit=5):
            context_text.add(_normalise(sib.get_text()))

        all_text = headers_text | context_text

        # Score
        aa_score = sum(1 for kw in asset_alloc_keywords  if any(kw in t for t in all_text))
        mv_score = sum(1 for kw in market_value_keywords if any(kw in t for t in all_text))

        logger.debug(f'Table scores — asset_alloc: {aa_score}, market_value: {mv_score} | '
                     f'headers: {list(headers_text)[:4]}')

        if aa_score >= 2 and results['asset_alloc'] is None:
            results['asset_alloc'] = table
            logger.info('[OK] Asset Allocation table identified')

        if mv_score >= 2 and results['market_value'] is None:
            results['market_value'] = table
            logger.info('[OK] Market Value table identified')

    return results


# ══════════════════════════════════════════════════════════════════════════════
#  Table parsers
# ══════════════════════════════════════════════════════════════════════════════

def _parse_html_table(table_el):
    """
    Parse a BeautifulSoup <table> element into a list of dicts:
        [ {'col_header': value, ...}, ... ]
    Handles both <th> and <td> header rows.
    """
    rows = table_el.find_all('tr')
    if not rows:
        return []

    # Detect header row (first row with <th> elements)
    header_row = rows[0]
    headers = [cell.get_text(separator=' ').strip() for cell in header_row.find_all(['th', 'td'])]

    records = []
    for row in rows[1:]:
        cells = row.find_all(['th', 'td'])
        if not cells:
            continue
        record = {}
        for i, cell in enumerate(cells):
            key = headers[i] if i < len(headers) else f'col_{i}'
            record[key] = cell.get_text(separator=' ').strip()
        records.append(record)

    return records, headers


def _extract_asset_alloc_table(table_el):
    """
    Parse the Asset Allocation table.
    Identifies the 'Policy Benchmark Weight' and 'Long-Term Target Allocation' columns
    dynamically by matching column headers.

    Returns dict:
        {
            'Policy Benchmark Weight':       {'Global Equity': 51.0, ...},
            'Long-Term Target Allocation':   {'Global Equity': 51.0, ...},
        }
    """
    try:
        records, headers = _parse_html_table(table_el)
    except Exception as e:
        logger.error(f'Failed to parse asset alloc table: {e}')
        return {}

    logger.debug(f'Asset Alloc headers: {headers}')

    # Identify relevant columns dynamically
    pbw_col  = None   # Policy Benchmark Weight
    ltta_col = None   # Long-Term Target Allocation
    row_col  = None   # Asset Class column

    pbw_keywords  = {'policy benchmark', 'benchmark weight', 'short-term', 'policy'}
    ltta_keywords = {'long-term target', 'long term target', 'target allocation'}
    row_keywords  = {'asset class', 'portfolio', 'category'}

    for h in headers:
        h_norm = _normalise(h)
        if any(kw in h_norm for kw in pbw_keywords) and pbw_col is None:
            pbw_col = h
        elif any(kw in h_norm for kw in ltta_keywords) and ltta_col is None:
            ltta_col = h
        elif any(kw in h_norm for kw in row_keywords) and row_col is None:
            row_col = h

    # First column is the row label if not detected
    if row_col is None and headers:
        row_col = headers[0]

    logger.info(f'Asset Alloc cols — row: {row_col!r}, pbw: {pbw_col!r}, ltta: {ltta_col!r}')

    result = {'Policy Benchmark Weight': {}, 'Long-Term Target Allocation': {}}

    for rec in records:
        raw_label = rec.get(row_col, '')
        canonical = _canonicalise_asset_class(raw_label)
        if not canonical:
            logger.debug(f'Skipping unrecognised asset class: {raw_label!r}')
            continue

        if pbw_col and pbw_col in rec:
            result['Policy Benchmark Weight'][canonical] = _parse_pct(rec[pbw_col])

        if ltta_col and ltta_col in rec:
            result['Long-Term Target Allocation'][canonical] = _parse_pct(rec[ltta_col])

    return result


def _extract_market_value_table(table_el):
    """
    Parse the Market Value (Quarterly Performance) table.
    Identifies 'Market Value (in Millions)' and '% of Total Fund' columns dynamically.

    Returns dict:
        {
            'Market Value (in Millions)': {'Global Equity': 41703.0, ...},
            '% of Total Fund':           {'Global Equity': 56.7, ...},
        }
    """
    try:
        records, headers = _parse_html_table(table_el)
    except Exception as e:
        logger.error(f'Failed to parse market value table: {e}')
        return {}

    logger.debug(f'Market Value headers: {headers}')

    mv_col   = None   # Market Value column
    pct_col  = None   # % of Total Fund column
    row_col  = None   # Portfolio / row label column

    mv_keywords  = {'market value', 'market val', 'value (in', 'millions'}
    pct_keywords = {'% of total', 'percent of total', 'total fund %', '% total'}
    row_keywords = {'portfolio', 'asset class', 'category'}

    for h in headers:
        h_norm = _normalise(h)
        if any(kw in h_norm for kw in mv_keywords) and mv_col is None:
            mv_col = h
        elif any(kw in h_norm for kw in pct_keywords) and pct_col is None:
            pct_col = h
        elif any(kw in h_norm for kw in row_keywords) and row_col is None:
            row_col = h

    if row_col is None and headers:
        row_col = headers[0]

    logger.info(f'Market Value cols — row: {row_col!r}, mv: {mv_col!r}, pct: {pct_col!r}')

    result = {'Market Value (in Millions)': {}, '% of Total Fund': {}}

    for rec in records:
        raw_label = rec.get(row_col, '')
        canonical = _canonicalise_asset_class(raw_label)
        if not canonical:
            logger.debug(f'Skipping unrecognised: {raw_label!r}')
            continue

        if mv_col and mv_col in rec:
            result['Market Value (in Millions)'][canonical] = _parse_market_value(rec[mv_col])

        if pct_col and pct_col in rec:
            result['% of Total Fund'][canonical] = _parse_pct(rec[pct_col])

    return result


# ══════════════════════════════════════════════════════════════════════════════
#  Main extraction entry point
# ══════════════════════════════════════════════════════════════════════════════

def extract(scraped: dict) -> dict:
    """
    Parse the scraped page data into a structured result dict.

    Parameters
    ----------
    scraped : dict returned by scraper.download()
        Keys: 'html', 'period', 'date_str', ...

    Returns
    -------
    dict:
        {
            'period'       : '2025-Q3',
            'date_str'     : 'As of September 30, 2025',
            'asset_alloc'  : { 'Policy Benchmark Weight': {...}, 'Long-Term Target Allocation': {...} },
            'market_value' : { 'Market Value (in Millions)': {...}, '% of Total Fund': {...} },
        }
    """
    html    = scraped.get('html', '')
    period  = scraped.get('period')
    date_str = scraped.get('date_str', '')

    logger.info(f'Extracting data for period: {period}')

    soup = BeautifulSoup(html, 'html.parser')
    tables = _find_tables(soup)

    result = {
        'period'       : period,
        'date_str'     : date_str,
        'asset_alloc'  : {},
        'market_value' : {},
    }

    if tables['asset_alloc']:
        result['asset_alloc'] = _extract_asset_alloc_table(tables['asset_alloc'])
        logger.info(f'Asset Alloc data extracted: {len(result["asset_alloc"])} columns')
    else:
        logger.warning('Asset Allocation table NOT found on page!')

    if tables['market_value']:
        result['market_value'] = _extract_market_value_table(tables['market_value'])
        logger.info(f'Market Value data extracted: {len(result["market_value"])} columns')
    else:
        logger.warning('Market Value table NOT found on page!')

    # Validate — at minimum we need some data
    total_points = sum(
        len(v) for d in [result['asset_alloc'], result['market_value']] for v in d.values()
    )
    if total_points == 0:
        raise ValueError('Extraction yielded zero data points — check page structure.')

    logger.info(f'Total data points extracted: {total_points}')
    return result


def build_row(extracted: dict) -> dict:
    """
    Map extracted data → a flat dict keyed by SERIES CODES in the canonical order
    defined in config.SERIES_DEFINITIONS.

    Returns
    -------
    dict: { 'COPER.EQUITIES.LEVEL.NONE.Q.1@COPER': 41703.0, ... }
    """
    aa  = extracted.get('asset_alloc',  {})
    mv  = extracted.get('market_value', {})

    row = {}
    for code, desc, src_table, src_col, src_row in config.SERIES_DEFINITIONS:
        if src_table == 'market_value':
            col_data = mv.get(src_col, {})
        else:
            col_data = aa.get(src_col, {})

        value = col_data.get(src_row)
        row[code] = value

    return row
