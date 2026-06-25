import os
import re
import shutil
import logging
import datetime
import json
import zipfile

import xlwt
import pandas as pd

import config
from scraper import save_state

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
#  Helpers
# ══════════════════════════════════════════════════════════════════════════════

def _timestamp_str():
    return datetime.datetime.utcnow().strftime('%Y%m%d_%H%M%S')


def _make_run_dirs():
    """Create output/YYYYMMDD_HHMMSS/ and return (run_dir, latest_dir)."""
    ts = _timestamp_str()
    run_dir    = os.path.join(config.OUTPUT_DIR, ts)
    latest_dir = os.path.join(config.OUTPUT_DIR, 'latest')
    os.makedirs(run_dir,    exist_ok=True)
    os.makedirs(latest_dir, exist_ok=True)
    return run_dir, latest_dir, ts


# ══════════════════════════════════════════════════════════════════════════════
#  DATA .xls writer
# ══════════════════════════════════════════════════════════════════════════════

def _write_data_xls(period: str, row: dict, run_dir: str, ts: str) -> str:
    """
    Write DATA .xls file.

    Layout:
        Row 0: ['', CODE1, CODE2, ...]         ← series codes (header 1)
        Row 1: ['', DESC1, DESC2, ...]          ← descriptions (header 2)
        Row N: [PERIOD, val1, val2, ...]        ← data rows (all periods from master + new)

    Returns path to the written file.
    """
    wb  = xlwt.Workbook(encoding='utf-8')
    ws  = wb.add_sheet('DATA')

    codes = config.SERIES_CODES
    descs = config.SERIES_DESCRIPTIONS

    # Header row 0: codes
    ws.write(0, 0, '')
    for col_idx, code in enumerate(codes, start=1):
        ws.write(0, col_idx, code)

    # Header row 1: descriptions
    ws.write(1, 0, '')
    for col_idx, desc in enumerate(descs, start=1):
        ws.write(1, col_idx, desc)

    # ── Load master to get all historical rows ────────────────────────────────
    master_rows = _load_master_rows()

    # Add / update new period
    master_rows[period] = row

    # Write data rows (sorted by period string, e.g. 2023-Q3 < 2025-Q3)
    all_periods = sorted(master_rows.keys())
    for row_idx, p in enumerate(all_periods, start=2):
        ws.write(row_idx, 0, p)
        r = master_rows[p]
        for col_idx, code in enumerate(codes, start=1):
            val = r.get(code)
            if val is not None:
                ws.write(row_idx, col_idx, val)

    filename = f'{config.DATASET_CODE}_DATA_{ts}.xls'
    path = os.path.join(run_dir, filename)
    wb.save(path)
    logger.info(f'DATA file written -> {path}')
    return path


# ==============================================================================
#  META .xls writer
# ==============================================================================

# META column order (matches sample META file)
_META_COLUMNS = [
    'CODE', 'CODE_MNEMONIC', 'DESCRIPTION', 'FREQUENCY', 'MULTIPLIER',
    'RELEASE_DATE', 'RELEASE_TYPE', 'VALUE_TYPE', 'UNIT', 'UNIT_MULT',
    'ADJUSTMENT', 'STATUS', 'IS_KEY_SERIES', 'SOURCE_URL',
    'SOURCE', 'PROVIDER', 'SOURCE_FULL_NAME', 'COUNTRY', 'DATASET',
]


def _build_meta_rows(next_release_date: str = '') -> list:
    """Build one metadata row per series."""
    rows = []
    for code, desc, *_ in config.SERIES_DEFINITIONS:
        # Derive mnemonic by stripping the trailing '.Q.1@COPER' suffix
        mnemonic = re.sub(r'\.Q\.\d+@\w+$', '', code)

        row = {
            'CODE'            : code,
            'CODE_MNEMONIC'   : mnemonic,
            'DESCRIPTION'     : desc,
            'FREQUENCY'       : config.METADATA_DEFAULTS['FREQUENCY'],
            'MULTIPLIER'      : config.METADATA_DEFAULTS['MULTIPLIER'],
            'RELEASE_DATE'    : next_release_date,
            'RELEASE_TYPE'    : 'END_OF_PERIOD',
            'VALUE_TYPE'      : 'LEVEL',
            'UNIT'            : config.METADATA_DEFAULTS['UNIT'],
            'UNIT_MULT'       : config.METADATA_DEFAULTS['UNIT'],
            'ADJUSTMENT'      : 'NSA',
            'STATUS'          : config.METADATA_DEFAULTS['STATUS'],
            'IS_KEY_SERIES'   : False,
            'SOURCE_URL'      : config.SOURCE_URL,
            'SOURCE'          : config.METADATA_DEFAULTS['SOURCE'],
            'PROVIDER'        : config.METADATA_DEFAULTS['PROVIDER'],
            'SOURCE_FULL_NAME': config.SOURCE_FULL_NAME,
            'COUNTRY'         : config.METADATA_DEFAULTS['COUNTRY'],
            'DATASET'         : config.DATASET_CODE.replace('_', ''),
        }
        rows.append(row)
    return rows


def _write_meta_xls(run_dir: str, ts: str, next_release_date: str = '') -> str:
    """Write META .xls file. Returns path."""
    wb = xlwt.Workbook(encoding='utf-8')
    ws = wb.add_sheet('META')

    # Header
    for col_idx, col in enumerate(_META_COLUMNS):
        ws.write(0, col_idx, col)

    # Data rows
    meta_rows = _build_meta_rows(next_release_date)
    for row_idx, meta in enumerate(meta_rows, start=1):
        for col_idx, col in enumerate(_META_COLUMNS):
            ws.write(row_idx, col_idx, meta.get(col, ''))

    filename = f'{config.DATASET_CODE}_META_{ts}.xls'
    path = os.path.join(run_dir, filename)
    wb.save(path)
    logger.info(f'META file written -> {path}')
    return path


# ==============================================================================
#  ZIP archive
# ==============================================================================

def _write_zip(data_path: str, meta_path: str, run_dir: str, ts: str) -> str:
    """Bundle DATA + META into a ZIP. Returns path."""
    import zipfile
    zip_name = f'{config.DATASET_CODE}_{ts}.ZIP'
    zip_path = os.path.join(run_dir, zip_name)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.write(data_path, os.path.basename(data_path))
        zf.write(meta_path, os.path.basename(meta_path))
    logger.info(f'ZIP written -> {zip_path}')
    return zip_path


# ==============================================================================
#  Master CSV management
# ==============================================================================

def _load_master_rows() -> dict:
    """
    Read Master CSV -> dict { period_str: {code: value, ...} }
    Row 0 = codes (used as column headers)
    Row 1 = descriptions (skipped)
    Row 2+ = data
    Returns empty dict if master doesn't exist yet.
    """
    if not os.path.exists(config.MASTER_CSV):
        return {}

    try:
        import csv
        result = {}
        codes = config.SERIES_CODES
        with open(config.MASTER_CSV, 'r', encoding='utf-8', newline='') as f:
            reader = csv.reader(f)
            try:
                header_codes = next(reader)
            except StopIteration:
                return {}
            try:
                next(reader) # skip descriptions
            except StopIteration:
                pass
            
            for row in reader:
                if not row:
                    continue
                period = row[0].strip()
                if not period:
                    continue
                row_dict = {}
                for idx, val in enumerate(row[1:]):
                    if idx < len(codes):
                        code = codes[idx]
                        val_str = val.strip()
                        if val_str == '':
                            row_dict[code] = None
                        else:
                            try:
                                num = float(val_str.replace(',', ''))
                                if num.is_integer():
                                    row_dict[code] = int(num)
                                else:
                                    row_dict[code] = num
                            except ValueError:
                                row_dict[code] = val_str
                result[period] = row_dict
        return result
    except Exception as e:
        logger.warning(f'Could not load master CSV: {e}')
        return {}


def _update_master(period: str, row: dict):
    """
    Append a new row to the master CSV without interfering with or rewriting
    any existing rows. This prevents any data contamination or formatting alterations.
    """
    os.makedirs(config.MASTER_DIR, exist_ok=True)
    
    existing_lines = []
    existing_periods = []
    
    if os.path.exists(config.MASTER_CSV):
        try:
            with open(config.MASTER_CSV, 'r', encoding='utf-8', newline='') as f:
                existing_lines = f.readlines()
            
            import csv
            for line in existing_lines[2:]:
                if not line.strip():
                    continue
                row_parsed = list(csv.reader([line.strip()]))[0]
                if row_parsed:
                    existing_periods.append(row_parsed[0])
        except Exception as e:
            logger.warning(f'Could not read existing master CSV for append check: {e}')
            
    # Duplicate guard
    if period in existing_periods:
        logger.info(f'Period {period} already in master CSV — skipping append.')
        return
        
    # Format the new row
    codes = config.SERIES_CODES
    new_values = [period]
    for idx, code in enumerate(codes):
        val = row.get(code)
        if val is None:
            new_values.append('')
            continue
            
        try:
            num = float(str(val).replace(',', '').strip())
        except ValueError:
            new_values.append(str(val))
            continue
            
        if num.is_integer():
            num = int(num)
            
        if idx < 7: # Market Value columns (columns 1 to 7)
            if num >= 1000:
                formatted = '"{:,}"'.format(num)
            else:
                formatted = str(num)
        else: # columns 8 to 28
            formatted = str(num)
            
        new_values.append(formatted)
        
    new_line = ','.join(new_values) + '\n'
    
    if existing_lines:
        if not existing_lines[-1].endswith('\n'):
            existing_lines[-1] += '\n'
        existing_lines.append(new_line)
    else:
        # First time writing the file — write the headers
        descs = config.SERIES_DESCRIPTIONS
        header1 = ',' + ','.join(codes) + '\n'
        header2 = ',' + ','.join(f'"{d}"' for d in descs) + '\n'
        existing_lines = [header1, header2, new_line]
        
    with open(config.MASTER_CSV, 'w', encoding='utf-8', newline='') as f:
        f.writelines(existing_lines)
        
    logger.info(f'Master CSV updated -> {config.MASTER_CSV}')


def _write_master_xlsx_copy(run_dir: str, ts: str) -> str:
    """Write a timestamped .xlsx copy of the master CSV using parsed rows."""
    if not os.path.exists(config.MASTER_CSV):
        return None

    try:
        master_rows = _load_master_rows()
        if not master_rows:
            return None
            
        sorted_periods = sorted(master_rows.keys())
        data_list = []
        for period in sorted_periods:
            r = master_rows[period]
            row_dict = {'': period}
            for code in config.SERIES_CODES:
                row_dict[code] = r.get(code)
            data_list.append(row_dict)
            
        df = pd.DataFrame(data_list)
        df.set_index('', inplace=True)
        
        xlsx_name = f'{config.DATASET_CODE}_DATA_{ts}_master.xlsx'
        xlsx_path = os.path.join(run_dir, xlsx_name)
        df.to_excel(xlsx_path, index=True)
        logger.info(f'Master XLSX copy -> {xlsx_path}')
        return xlsx_path
    except Exception as e:
        logger.warning(f'Could not write master XLSX: {e}')
        return None


# ==============================================================================
#  Latest folder sync
# ==============================================================================

def _sync_latest(run_dir: str, latest_dir: str):
    """Copy all files from run_dir -> latest/ (replace previous latest)."""
    # Clear latest
    for f in os.listdir(latest_dir):
        fp = os.path.join(latest_dir, f)
        if os.path.isfile(fp):
            os.remove(fp)
    # Copy new files
    for f in os.listdir(run_dir):
        src = os.path.join(run_dir, f)
        if os.path.isfile(src):
            shutil.copy2(src, latest_dir)
    logger.info(f'Latest folder synced -> {latest_dir}')


# ==============================================================================
#  Public entry point
# ==============================================================================

def generate_files(period: str, row: dict, date_str: str = '') -> dict:
    """
    Full file generation workflow:
      1. Update master CSV
      2. Write DATA .xls
      3. Write META .xls
      4. Write ZIP
      5. Write master XLSX copy
      6. Sync to latest/
      7. Persist state (last seen period)

    Returns dict of all output paths.
    """
    import re

    run_dir, latest_dir, ts = _make_run_dirs()
    logger.info(f'Output run dir: {run_dir}')

    # 1. Master CSV update
    _update_master(period, row)

    # 2. DATA .xls
    data_path = _write_data_xls(period, row, run_dir, ts)

    # 3. META .xls
    meta_path = _write_meta_xls(run_dir, ts)

    # 4. ZIP
    zip_path = _write_zip(data_path, meta_path, run_dir, ts)

    # 5. Master XLSX copy
    xlsx_path = _write_master_xlsx_copy(run_dir, ts)

    # 6. Sync latest
    _sync_latest(run_dir, latest_dir)

    # 7. Persist state
    save_state({'last_period': period, 'last_date_str': date_str, 'last_run_ts': ts})

    output = {
        'run_dir'  : run_dir,
        'data_xls' : data_path,
        'meta_xls' : meta_path,
        'zip'      : zip_path,
        'xlsx_copy': xlsx_path,
        'latest'   : latest_dir,
    }
    logger.info('File generation complete.')
    logger.info(f'  DATA  -> {data_path}')
    logger.info(f'  META  -> {meta_path}')
    logger.info(f'  ZIP   -> {zip_path}')
    return output
