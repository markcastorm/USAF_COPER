import os

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR     = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIR = os.path.join(BASE_DIR, 'downloads')
OUTPUT_DIR   = os.path.join(BASE_DIR, 'output')
MASTER_DIR   = os.path.join(BASE_DIR, 'Master_Data')
MASTER_CSV   = os.path.join(MASTER_DIR, 'Master_USAF_COPER_DATA.csv')
STATE_FILE   = os.path.join(MASTER_DIR, 'last_seen_date.json')

# ── Source ─────────────────────────────────────────────────────────────────────
BASE_URL = 'https://www.copera.org/asset-allocation'

# ── Browser ────────────────────────────────────────────────────────────────────
HEADLESS_MODE = True   # always True — Docker has no display
WAIT_TIMEOUT  = 60

# ── Pipeline control ───────────────────────────────────────────────────────────
# Set to True to skip the "is this a new quarter?" check and always process
BYPASS_DATE_CHECK = False

# ── Dataset identity ───────────────────────────────────────────────────────────
DATASET_CODE     = 'USAF_COPER'
DATASET_PREFIX   = 'COPER'
FREQUENCY        = 'Quarterly'
MULTIPLIER       = 'Millions'
COUNTRY          = 'USA'
SOURCE           = 'COPER'
PROVIDER         = 'AfricaAI'
SOURCE_FULL_NAME = 'Colorado PERA - Colorado Public Employees Retirement Association'
SOURCE_URL       = BASE_URL


# ══════════════════════════════════════════════════════════════════════════════
#  SERIES DEFINITIONS  — absolute order, never changes
#
#  Each entry:
#    (CODE, description, source_table, source_column, source_row)
#
#  source_table  : 'market_value'   → "Market Value" / Quarterly Performance table
#                  'asset_alloc'    → "Asset Allocation" policy table
#  source_column : the column name in that table we extract from
#  source_row    : the row (asset class) label on the website
# ══════════════════════════════════════════════════════════════════════════════

SERIES_DEFINITIONS = [
    # ── Market Value columns ────────────────────────────────────────────────
    # Market Value (in Millions)
    ('COPER.EQUITIES.LEVEL.NONE.Q.1@COPER',
     'COPER, Equities, Level, None',
     'market_value', 'Market Value (in Millions)', 'Global Equity'),

    ('COPER.BONDS.LEVEL.NONE.Q.1@COPER',
     'COPER, Bonds, Level, None',
     'market_value', 'Market Value (in Millions)', 'Fixed Income'),

    ('COPER.PRIVATEEQUITY.LEVEL.NONE.Q.1@COPER',
     'COPER, Private Equity, Level, None',
     'market_value', 'Market Value (in Millions)', 'Private Equity'),

    ('COPER.REALESTATE.LEVEL.NONE.Q.1@COPER',
     'COPER, Real Estate, Level, None',
     'market_value', 'Market Value (in Millions)', 'Real Estate'),

    ('COPER.ALTERNATIVES.LEVEL.SPECIFIED.Q.1@COPER',
     'COPER, Alternatives, Level, Specified',
     'market_value', 'Market Value (in Millions)', 'Alternatives'),

    ('COPER.CASH.LEVEL.NONE.Q.1@COPER',
     'COPER, Cash, Level, None',
     'market_value', 'Market Value (in Millions)', 'Cash'),

    ('COPER.TOTAL.LEVEL.NONE.Q.1@COPER',
     'COPER, Total, Level, None',
     'market_value', 'Market Value (in Millions)', 'Total Fund'),

    # % of Total Fund (Actual Allocation)
    ('COPER.EQUITIES.ACTUALALLOCATION.NONE.Q.1@COPER',
     'COPER, Equities, Actual Allocation, None',
     'market_value', '% of Total Fund', 'Global Equity'),

    ('COPER.BONDS.ACTUALALLOCATION.NONE.Q.1@COPER',
     'COPER, Bonds, Actual Allocation, None',
     'market_value', '% of Total Fund', 'Fixed Income'),

    ('COPER.PRIVATEEQUITY.ACTUALALLOCATION.NONE.Q.1@COPER',
     'COPER, Private Equity, Actual Allocation, None',
     'market_value', '% of Total Fund', 'Private Equity'),

    ('COPER.REALESTATE.ACTUALALLOCATION.NONE.Q.1@COPER',
     'COPER, Real Estate, Actual Allocation, None',
     'market_value', '% of Total Fund', 'Real Estate'),

    ('COPER.ALTERNATIVES.ACTUALALLOCATION.SPECIFIED.Q.1@COPER',
     'COPER, Alternatives, Actual Allocation, Specified',
     'market_value', '% of Total Fund', 'Alternatives'),

    ('COPER.CASH.ACTUALALLOCATION.NONE.Q.1@COPER',
     'COPER, Cash, Actual Allocation, None',
     'market_value', '% of Total Fund', 'Cash'),

    ('COPER.TOTAL.ACTUALALLOCATION.NONE.Q.1@COPER',
     'COPER, Total, Actual Allocation, None',
     'market_value', '% of Total Fund', 'Total Fund'),

    # ── Asset Allocation columns ────────────────────────────────────────────
    # Long-Term Target Allocation
    ('COPER.EQUITIES.TARGETALLOCATION.NONE.Q.1@COPER',
     'COPER, Equities, Target Allocation, None',
     'asset_alloc', 'Long-Term Target Allocation', 'Global Equity'),

    ('COPER.BONDS.TARGETALLOCATION.NONE.Q.1@COPER',
     'COPER, Bonds, Target Allocation, None',
     'asset_alloc', 'Long-Term Target Allocation', 'Fixed Income'),

    ('COPER.PRIVATEEQUITY.TARGETALLOCATION.NONE.Q.1@COPER',
     'COPER, Private Equity, Target Allocation, None',
     'asset_alloc', 'Long-Term Target Allocation', 'Private Equity'),

    ('COPER.REALESTATE.TARGETALLOCATION.NONE.Q.1@COPER',
     'COPER, Real Estate, Target Allocation, None',
     'asset_alloc', 'Long-Term Target Allocation', 'Real Estate'),

    ('COPER.ALTERNATIVES.TARGETALLOCATION.SPECIFIED.Q.1@COPER',
     'COPER, Alternatives, Target Allocation, Specified',
     'asset_alloc', 'Long-Term Target Allocation', 'Alternatives'),

    ('COPER.CASH.TARGETALLOCATION.NONE.Q.1@COPER',
     'COPER, Cash, Target Allocation, None',
     'asset_alloc', 'Long-Term Target Allocation', 'Cash'),

    ('COPER.TOTAL.TARGETALLOCATION.NONE.Q.1@COPER',
     'COPER, Total, Target Allocation, None',
     'asset_alloc', 'Long-Term Target Allocation', 'Total Fund'),

    # Policy Benchmark Weight (Short-Term Target)
    ('COPER.EQUITIES.TARGETALLOCATION.SHORTTERM.Q.1@COPER',
     'COPER, Equities, Target Allocation, Short Term',
     'asset_alloc', 'Policy Benchmark Weight', 'Global Equity'),

    ('COPER.BONDS.TARGETALLOCATION.SHORTTERM.Q.1@COPER',
     'COPER, Bonds, Target Allocation, Short Term',
     'asset_alloc', 'Policy Benchmark Weight', 'Fixed Income'),

    ('COPER.PRIVATEEQUITY.TARGETALLOCATION.SHORTTERM.Q.1@COPER',
     'COPER, Private Equity, Target Allocation, Short Term',
     'asset_alloc', 'Policy Benchmark Weight', 'Private Equity'),

    ('COPER.REALESTATE.TARGETALLOCATION.SHORTTERM.Q.1@COPER',
     'COPER, Real Estate, Target Allocation, Short Term',
     'asset_alloc', 'Policy Benchmark Weight', 'Real Estate'),

    ('COPER.ALTERNATIVES.TARGETALLOCATION.SHORTTERM.Q.1@COPER',
     'COPER, Alternatives, Target Allocation, Short Term',
     'asset_alloc', 'Policy Benchmark Weight', 'Alternatives'),

    ('COPER.CASH.TARGETALLOCATION.SHORTTERM.Q.1@COPER',
     'COPER, Cash, Target Allocation, Short Term',
     'asset_alloc', 'Policy Benchmark Weight', 'Cash'),

    ('COPER.TOTAL.TARGETALLOCATION.SHORTTERM.Q.1@COPER',
     'COPER, Total, Target Allocation, Short Term',
     'asset_alloc', 'Policy Benchmark Weight', 'Total Fund'),
]

# ── Derived lookup structures (auto-built, do not edit) ────────────────────────
SERIES_CODES        = [s[0] for s in SERIES_DEFINITIONS]
SERIES_DESCRIPTIONS = [s[1] for s in SERIES_DEFINITIONS]


# ── Asset-class normalisation map ──────────────────────────────────────────────
# Maps various spellings/variants found on the website to canonical row keys.
# This makes extraction resilient to minor wording changes.
ASSET_CLASS_ALIASES = {
    # Global Equity
    'global equity':   'Global Equity',
    'equities':        'Global Equity',
    'equity':          'Global Equity',
    # Fixed Income / Bonds
    'fixed income':    'Fixed Income',
    'bonds':           'Fixed Income',
    'bond':            'Fixed Income',
    # Private Equity
    'private equity':  'Private Equity',
    'privateequity':   'Private Equity',
    # Real Estate
    'real estate':     'Real Estate',
    'realestate':      'Real Estate',
    # Alternatives
    'alternatives':    'Alternatives',
    'alternative':     'Alternatives',
    # Cash
    'cash':            'Cash',
    # Total
    'total fund':      'Total Fund',
    'total':           'Total Fund',
}

# Canonical asset-class order (used to preserve DATA column order)
ASSET_CLASSES = [
    'Global Equity',
    'Fixed Income',
    'Private Equity',
    'Real Estate',
    'Alternatives',
    'Cash',
    'Total Fund',
]


# ── Metadata defaults ──────────────────────────────────────────────────────────
METADATA_DEFAULTS = {
    'FREQUENCY':      'Q',
    'MULTIPLIER':     'Millions',
    'COUNTRY':        'USA',
    'SOURCE':         'COPER',
    'PROVIDER':       'AfricaAI',
    'STATUS':         'Active',
    'UNIT':           'USD',
}
