# CLAUDE.md - USAF_COPER Pipeline Technical Blueprint

This document provides a comprehensive, highly detailed blueprint of the USAF_COPER data pipeline. It describes the architecture, file structure, configuration mappings, functions, execution flow, data formats, and debugging procedures. This blueprint is designed to be complete and self-contained, serving as a reference that eliminates the need to inspect the source code files.

---

## 1. System Architecture & Design Philosophy

The USAF_COPER pipeline retrieves quarterly asset allocation and performance statistics from Colorado PERA (https://www.copera.org/asset-allocation) and appends this information to a persistent history database.

The pipeline is built on four core architectural principles:

1. **Stealth Retrieval:** Selenium Stealth and Chrome DevTools Protocol (CDP) commands bypass anti-scraping and cloud-security systems. Human-like behaviors (varying delays, incremental page scrolling) are used to prevent IP blocking.
2. **Dynamic Location (Non-Brittle Extraction):** The extractor uses keyword-based scoring and semantic heuristics to identify HTML tables and column headers. It does not rely on absolute XPaths, CSS paths, or static index positions.
3. **Historical Data Preservation (Non-Contaminating Master CSV):** Existing entries in the Master CSV are treated as read-only. The pipeline checks the CSV, formats only the new row using exact quote/comma rules, and appends it to the file without parsing, altering, or re-saving historical lines.
4. **Isolated Environments:** All paths are defined dynamically relative to the execution root, ensuring full compatibility on Windows development machines and Linux Docker environments.

---

## 2. Directory and File Structure

The project directory (`D:\Projects\SIMBA-RUNBOOKS\USAF_COPER`) contains the following assets:

* **`main.py`**: Command-line entry point.
* **`orchestrator.py`**: Main controller running the steps sequentially.
* **`config.py`**: Configuration registry, containing series definitions, paths, URL targets, and normalizations.
* **`scraper.py`**: Selenium browser automation and date freshness verification.
* **`extractor.py`**: BeautifulSoup parsing, table identification, and raw data extraction.
* **`file_generator.py`**: Writers for Master CSV appends, DATA/META XLS files, ZIP compression, and XLSX master copies.
* **`Master_Data/`**: Database directory.
  - `Master_USAF_COPER_DATA.csv`: The master historical data sheet.
  - `last_seen_date.json`: JSON file storing the last successfully processed period.
* **`output/`**: Execution outputs.
  - `YYYYMMDD_HHMMSS/`: Run directories containing timestamped XLS, ZIP, and XLSX copies.
  - `latest/`: Folder holding files from the most recent successful run.
* **`downloads/`**: Empty scratch folder for browser session file downloads.

---

## 3. Configuration Registry (`config.py`)

All configuration parameters and data structures are declared in `config.py`.

### 3.1 Constants and Global Settings

* `BASE_DIR`: Absolute path of the execution directory.
* `DOWNLOAD_DIR`: Absolute path to the temporary downloads directory.
* `OUTPUT_DIR`: Absolute path to the run output directory.
* `MASTER_DIR`: Absolute path to the Master_Data directory.
* `MASTER_CSV`: Absolute path to `Master_USAF_COPER_DATA.csv`.
* `STATE_FILE`: Absolute path to `last_seen_date.json`.
* `BASE_URL`: `'https://www.copera.org/asset-allocation'` (target webpage).
* `HEADLESS_MODE`: `True` (runs Chrome in background).
* `WAIT_TIMEOUT`: `60` (maximum time to wait for page components).
* `BYPASS_DATE_CHECK`: `False` (controls whether to bypass the quarter date check).
* `DATASET_CODE`: `'USAF_COPER'`
* `DATASET_PREFIX`: `'COPER'`
* `FREQUENCY`: `'Quarterly'`
* `MULTIPLIER`: `'Millions'`
* `COUNTRY`: `'USA'`
* `SOURCE`: `'COPER'`
* `PROVIDER`: `'AfricaAI'`
* `SOURCE_FULL_NAME`: `'Colorado PERA - Colorado Public Employees Retirement Association'`
* `SOURCE_URL`: Same as `BASE_URL`.

### 3.2 Metadata Defaults Dictionary

* `METADATA_DEFAULTS`: Dict specifying default metadata properties:
  - `FREQUENCY`: `'Q'`
  - `MULTIPLIER`: `'Millions'`
  - `COUNTRY`: `'USA'`
  - `SOURCE`: `'COPER'`
  - `PROVIDER`: `'AfricaAI'`
  - `STATUS`: `'Active'`
  - `UNIT`: `'USD'`

### 3.3 Asset Class Aliases Dictionary

The `ASSET_CLASS_ALIASES` dictionary maps scraped row labels (including footnotes, asterisk annotations, and capitalization differences) to normalized names:

* `'global equity'`, `'equities'`, `'equity'` -> `'Global Equity'`
* `'fixed income'`, `'bonds'`, `'bond'` -> `'Fixed Income'`
* `'private equity'`, `'privateequity'` -> `'Private Equity'`
* `'real estate'`, `'realestate'` -> `'Real Estate'`
* `'alternatives'`, `'alternative'` -> `'Alternatives'`
* `'cash'` -> `'Cash'`
* `'total fund'`, `'total'` -> `'Total Fund'`

### 3.4 Series Definitions List

`SERIES_DEFINITIONS` contains 28 tuples, one for each column mapped in the dataset. Order is absolute and matches the CSV/XLS layout.
Each tuple follows the schema: `(SERIES_CODE, Series Description, Source Table Type, Source Column Name, Source Row Name)`

#### Group 1: Market Value Levels (Unit: Millions)

1. `COPER.EQUITIES.LEVEL.NONE.Q.1@COPER` -> `market_value`, `Market Value (in Millions)`, `Global Equity`
2. `COPER.BONDS.LEVEL.NONE.Q.1@COPER` -> `market_value`, `Market Value (in Millions)`, `Fixed Income`
3. `COPER.PRIVATEEQUITY.LEVEL.NONE.Q.1@COPER` -> `market_value`, `Market Value (in Millions)`, `Private Equity`
4. `COPER.REALESTATE.LEVEL.NONE.Q.1@COPER` -> `market_value`, `Market Value (in Millions)`, `Real Estate`
5. `COPER.ALTERNATIVES.LEVEL.SPECIFIED.Q.1@COPER` -> `market_value`, `Market Value (in Millions)`, `Alternatives`
6. `COPER.CASH.LEVEL.NONE.Q.1@COPER` -> `market_value`, `Market Value (in Millions)`, `Cash`
7. `COPER.TOTAL.LEVEL.NONE.Q.1@COPER` -> `market_value`, `Market Value (in Millions)`, `Total Fund`

#### Group 2: Actual Allocations (%)

8. `COPER.EQUITIES.ACTUALALLOCATION.NONE.Q.1@COPER` -> `market_value`, `% of Total Fund`, `Global Equity`
9. `COPER.BONDS.ACTUALALLOCATION.NONE.Q.1@COPER` -> `market_value`, `% of Total Fund`, `Fixed Income`
10. `COPER.PRIVATEEQUITY.ACTUALALLOCATION.NONE.Q.1@COPER` -> `market_value`, `% of Total Fund`, `Private Equity`
11. `COPER.REALESTATE.ACTUALALLOCATION.NONE.Q.1@COPER` -> `market_value`, `% of Total Fund`, `Real Estate`
12. `COPER.ALTERNATIVES.ACTUALALLOCATION.SPECIFIED.Q.1@COPER` -> `market_value`, `% of Total Fund`, `Alternatives`
13. `COPER.CASH.ACTUALALLOCATION.NONE.Q.1@COPER` -> `market_value`, `% of Total Fund`, `Cash`
14. `COPER.TOTAL.ACTUALALLOCATION.NONE.Q.1@COPER` -> `market_value`, `% of Total Fund`, `Total Fund`

#### Group 3: Long-Term Target Allocations (%)

15. `COPER.EQUITIES.TARGETALLOCATION.NONE.Q.1@COPER` -> `asset_alloc`, `Long-Term Target Allocation`, `Global Equity`
16. `COPER.BONDS.TARGETALLOCATION.NONE.Q.1@COPER` -> `asset_alloc`, `Long-Term Target Allocation`, `Fixed Income`
17. `COPER.PRIVATEEQUITY.TARGETALLOCATION.NONE.Q.1@COPER` -> `asset_alloc`, `Long-Term Target Allocation`, `Private Equity`
18. `COPER.REALESTATE.TARGETALLOCATION.NONE.Q.1@COPER` -> `asset_alloc`, `Long-Term Target Allocation`, `Real Estate`
19. `COPER.ALTERNATIVES.TARGETALLOCATION.SPECIFIED.Q.1@COPER` -> `asset_alloc`, `Long-Term Target Allocation`, `Alternatives`
20. `COPER.CASH.TARGETALLOCATION.NONE.Q.1@COPER` -> `asset_alloc`, `Long-Term Target Allocation`, `Cash`
21. `COPER.TOTAL.TARGETALLOCATION.NONE.Q.1@COPER` -> `asset_alloc`, `Long-Term Target Allocation`, `Total Fund`

#### Group 4: Short-Term Target Allocations / Policy Benchmark Weights (%)

22. `COPER.EQUITIES.TARGETALLOCATION.SHORTTERM.Q.1@COPER` -> `asset_alloc`, `Policy Benchmark Weight`, `Global Equity`
23. `COPER.BONDS.TARGETALLOCATION.SHORTTERM.Q.1@COPER` -> `asset_alloc`, `Policy Benchmark Weight`, `Fixed Income`
24. `COPER.PRIVATEEQUITY.TARGETALLOCATION.SHORTTERM.Q.1@COPER` -> `asset_alloc`, `Policy Benchmark Weight`, `Private Equity`
25. `COPER.REALESTATE.TARGETALLOCATION.SHORTTERM.Q.1@COPER` -> `asset_alloc`, `Policy Benchmark Weight`, `Real Estate`
26. `COPER.ALTERNATIVES.TARGETALLOCATION.SHORTTERM.Q.1@COPER` -> `asset_alloc`, `Policy Benchmark Weight`, `Alternatives`
27. `COPER.CASH.TARGETALLOCATION.SHORTTERM.Q.1@COPER` -> `asset_alloc`, `Policy Benchmark Weight`, `Cash`
28. `COPER.TOTAL.TARGETALLOCATION.SHORTTERM.Q.1@COPER` -> `asset_alloc`, `Policy Benchmark Weight`, `Total Fund`

### 3.5 Auto-Derived Lists

* `SERIES_CODES`: Extracts element `0` from all items in `SERIES_DEFINITIONS`.
* `SERIES_DESCRIPTIONS`: Extracts element `1` from all items in `SERIES_DEFINITIONS`.

---

## 4. Detailed Module Analysis

### 4.1 Script Runner (`main.py`)

A wrapper script that sets up command-line calls:

* Imports `sys` and `main` from `orchestrator`.
* Executes `sys.exit(main())` when invoked.

---

### 4.2 Pipeline Scraper (`scraper.py`)

This module initializes the web automation session, fetches raw HTML from the target web page, parses dates, and manages state verification.

#### Functions in `scraper.py`:

* **`get_chrome_version()`**

  - **Purpose:** Automatically detects Chrome's installed major version.
  - **Logic:** For Windows, checks `Software\Google\Chrome\BLBeacon` via the `winreg` registry module. For Linux, runs shell processes searching for `--version` flags on `google-chrome-stable` or `chromium`.
  - **Returns:** String containing Chrome's major version number, or `None` if not found.
* **`_human_delay(lo=0.8, hi=2.5)`**

  - **Purpose:** Suspends execution for random durations to simulate human reading.
  - **Arguments:** Float boundaries `lo` and `hi`.
  - **Returns:** None.
* **`_build_driver(download_dir=None)`**

  - **Purpose:** Sets up a stealthy Selenium webdriver.
  - **Logic:** Configures `Options` for Chrome. Enables headless mode using `--headless=new` and disables automation detection flags (`excludeSwitches` with `enable-automation`, `useAutomationExtension=False`). Integrates `selenium_stealth` configurations (vendor, platform, fix_hairline). Disables the `navigator.webdriver` property via a Chrome DevTools Protocol script command.
  - **Arguments:** Optional `download_dir` string path.
  - **Returns:** Initialized `webdriver.Chrome` driver instance.
* **`scrape_page()`**

  - **Purpose:** Automates navigation and extracts raw page content.
  - **Logic:** Initiates the webdriver, navigates to the target URL, and scrolls down dynamically to trigger asynchronous element rendering. It uses regex patterns and heading tags to locate the page's "As of [Date]" string, collects outer HTML for all tables, and extracts the full page source.
  - **Returns:** Dictionary:
    - `'date_str'`: Extracted "As of [Date]" header text, or `None` if not found.
    - `'html'`: String of the complete HTML source document.
    - `'tables_html'`: List of strings containing outer HTML of all tables on the page.
* **`_date_str_to_period(date_str)`**

  - **Purpose:** Converts the scraped date header into a standard YYYY-Q# period format.
  - **Logic:** Uses regex to extract the month and year from strings like `As of September 30, 2025`. Maps months to standard calendar quarters (e.g., September maps to Q3).
  - **Returns:** String formatted as `YYYY-Q#` (e.g. `'2025-Q3'`), or `None` if unparseable.
* **`load_state()`**

  - **Purpose:** Reads the last successfully processed period.
  - **Logic:** Checks for the presence of the state JSON file. If found, reads and decodes the dictionary.
  - **Returns:** Decoded state dictionary, or `{}` if the file does not exist.
* **`save_state(state)`**

  - **Purpose:** Writes the current run details to the state file.
  - **Logic:** Writes the input dictionary as formatted JSON to `last_seen_date.json`.
  - **Arguments:** State dictionary containing key run details (`last_period`, `last_date_str`, `last_run_ts`).
  - **Returns:** None.
* **`check_new_data(date_str)`**

  - **Purpose:** Determines if the website data is newer than the last processed data.
  - **Logic:** Converts `date_str` to its period format and compares it to `last_period` from the state file.
  - **Returns:** Tuple: `(is_new: bool, period: str)`
* **`download()`**

  - **Purpose:** Public scraper entry point.
  - **Logic:** Triggers `scrape_page`, converts the extracted date header to a quarter period, and runs freshness checks (skipping them if `BYPASS_DATE_CHECK` is enabled).
  - **Returns:** Dict containing the keys: `'date_str'`, `'period'`, `'html'`, `'tables_html'`, and `'is_new'`.

---

### 4.3 Data Extractor (`extractor.py`)

This module handles table parsing, keyword-based scoring, cell normalization, and mapping rows into the flat dataset structure.

#### Functions in `extractor.py`:

* **`_normalise(text)`**

  - **Purpose:** Cleans strings for matching.
  - **Logic:** Converts text to lowercase, strips footnote markers (trailing asterisks), and collapses multiple spaces.
  - **Returns:** Cleaned lowercase string.
* **`_canonicalise_asset_class(raw)`**

  - **Purpose:** Maps scraped asset row labels to config names.
  - **Logic:** Looks up the normalized string in the `ASSET_CLASS_ALIASES` dictionary. If not found directly, checks if any key alias appears as a substring within the raw label.
  - **Returns:** Mapped canonical asset class string, or `None` if unmatched.
* **`_parse_pct(value)`**

  - **Purpose:** Converts percentage strings into float values.
  - **Logic:** Strips percentage signs, commas, and whitespace, then casts to a float.
  - **Returns:** Float value (e.g. `51.0` for `'51%'`), or `None` if unparseable.
* **`_parse_market_value(value)`**

  - **Purpose:** Parses market values into float millions.
  - **Logic:** Removes dollar signs, commas, and spaces, then casts to a float.
  - **Returns:** Float value (e.g. `41703.0` for `'$41,703'`), or `None` if unparseable.
* **`_find_tables(soup)`**

  - **Purpose:** Locates target tables on the webpage using keyword scoring.
  - **Logic:** Scans all `<table>` elements in the parsed HTML document. It scores each table based on keywords in headings, headers, and captions. The table with the highest score matching `asset_alloc_keywords` is mapped as `'asset_alloc'`, and the table matching `market_value_keywords` is mapped as `'market_value'`.
  - **Returns:** Dictionary mapping table types (`'asset_alloc'`, `'market_value'`) to their corresponding BeautifulSoup table elements.
* **`_parse_html_table(table_el)`**

  - **Purpose:** Parses a BeautifulSoup table element into list structures.
  - **Logic:** Uses the first `<tr>` row to identify column headers. Iterates through subsequent `<tr>` rows, creating cell-value maps matching the header column index.
  - **Returns:** Tuple: `(records: list[dict], headers: list[str])` where records maps headers to values.
* **`_extract_asset_alloc_table(table_el)`**

  - **Purpose:** Extracts data from the Asset Allocation table.
  - **Logic:** Parses the HTML table, then identifies target columns by scanning header strings for keywords. Maps asset classes to canonical names and extracts percentage values.
  - **Returns:** Mapped data dict:
    ```python
    {
      'Policy Benchmark Weight': { 'Global Equity': 51.0, ... },
      'Long-Term Target Allocation': { 'Global Equity': 51.0, ... }
    }
    ```
* **`_extract_market_value_table(table_el)`**

  - **Purpose:** Extracts data from the Market Value table.
  - **Logic:** Similar to table identification above; locates columns matching `market value` or `% of total fund` labels, normalizes row names, and parses values.
  - **Returns:** Mapped data dict:
    ```python
    {
      'Market Value (in Millions)': { 'Global Equity': 41703.0, ... },
      '% of Total Fund': { 'Global Equity': 56.7, ... }
    }
    ```
* **`extract(scraped)`**

  - **Purpose:** Public extraction entry point.
  - **Logic:** Uses BeautifulSoup to parse the scraped HTML. It runs `_find_tables`, parses the located tables, and returns the structured data.
  - **Returns:** Dict containing the keys: `'period'`, `'date_str'`, `'asset_alloc'`, and `'market_value'`.
* **`build_row(extracted)`**

  - **Purpose:** Flattens parsed data into a single row mapped by series codes.
  - **Logic:** Iterates through `config.SERIES_DEFINITIONS`. For each series, retrieves the value from the matching table type, column, and row label.
  - **Returns:** Dict mapping series codes to extracted values (floats or `None`).

---

### 4.4 File Generator (`file_generator.py`)

This module updates the master CSV file, writes dataset files, handles formatting, and compiles ZIP archives.

#### Functions in `file_generator.py`:

* **`_timestamp_str()`**

  - **Purpose:** Generates a timestamp string.
  - **Returns:** String formatted as `YYYYMMDD_HHMMSS`.
* **`_make_run_dirs()`**

  - **Purpose:** Creates run output directories.
  - **Logic:** Generates a run folder under `output/` with a timestamp name, and ensures the `output/latest/` directory exists.
  - **Returns:** Tuple: `(run_dir: str, latest_dir: str, timestamp: str)`
* **`_write_data_xls(period, row, run_dir, ts)`**

  - **Purpose:** Generates the DATA `.xls` spreadsheet.
  - **Logic:** Creates a worksheet using `xlwt`. Writes series codes in row 0, descriptions in row 1, and historical data rows (loaded from the Master CSV and sorted by period) starting at row 2.
  - **Returns:** Absolute path to the generated `.xls` file.
* **`_build_meta_rows(next_release_date='')`**

  - **Purpose:** Generates metadata records for series definitions.
  - **Logic:** Loops through the configuration variables and default metadata dictionaries to build a metadata record for each series.
  - **Returns:** List of dictionaries containing metadata properties.
* **`_write_meta_xls(run_dir, ts, next_release_date='')`**

  - **Purpose:** Generates the META `.xls` spreadsheet.
  - **Logic:** Writes the metadata records to a worksheet using the order specified in `_META_COLUMNS`.
  - **Returns:** Absolute path to the generated metadata `.xls` file.
* **`_write_zip(data_path, meta_path, run_dir, ts)`**

  - **Purpose:** Packages DATA and META files into a single ZIP archive.
  - **Logic:** Creates a zip file using Python's `zipfile` module and adds both spreadsheet files using their filenames.
  - **Returns:** Absolute path to the generated ZIP file.
* **`_load_master_rows()`**

  - **Purpose:** Parses the Master CSV into a nested dictionary.
  - **Logic:** Opens `Master_USAF_COPER_DATA.csv` using Python's `csv.reader`. Skips the description row, parses data rows, cleans comma characters from numeric fields, and casts values to `int` or `float`.
  - **Returns:** Dict: `dict { period_str: {code: value, ...} }` or `{}` if the file does not exist.
* **`_update_master(period, row)`**

  - **Purpose:** Appends a new data row to the Master CSV without altering existing rows.
  - **Logic:**
    - Reads the entire contents of the CSV file as raw lines using `readlines()`.
    - Extracts periods from the raw data lines to check for duplicates. If the target period already exists, it skips the update.
    - If the period is new, it formats the new data row values:
      - For columns 1-7 (Market Value level columns): Values $\ge 1000$ are formatted with commas and wrapped in double quotes (e.g. `'"30,547"'`). Values $< 1000$ are written as standard numbers.
      - For columns 8-28 (Allocations): Values are formatted as standard numbers. Values with no fractional part are formatted as integers.
      - Empty fields are written as empty strings.
    - Joins the formatted values with commas and appends the new line to the list of raw lines.
    - Writes the updated list of lines back to the Master CSV. This ensures existing lines are preserved exactly as they are in the file.
  - **Returns:** None.
* **`_write_master_xlsx_copy(run_dir, ts)`**

  - **Purpose:** Generates a spreadsheet copy of the Master CSV.
  - **Logic:** Loads the data using `_load_master_rows()`, constructs a sorted pandas DataFrame, sets the index to the period column, and exports it to Excel using `to_excel()`.
  - **Returns:** Absolute path to the generated `.xlsx` copy.
* **`_sync_latest(run_dir, latest_dir)`**

  - **Purpose:** Updates the `latest/` directory.
  - **Logic:** Wipes the contents of the `output/latest/` folder and copies all files generated in the current run directory into it.
  - **Returns:** None.
* **`generate_files(period, row, date_str='')`**

  - **Purpose:** Main coordinator for output file generation.
  - **Logic:** Runs the file generation workflow: updates the Master CSV, writes DATA and META XLS sheets, packages the ZIP archive, exports the master XLSX copy, updates the `latest/` folder, and updates the state file.
  - **Returns:** Dict containing output paths for all generated assets.

---

### 4.5 Orchestrator Controller (`orchestrator.py`)

This module manages the execution flow of the pipeline.

#### Functions in `orchestrator.py`:

* **`main()`**
  - **Purpose:** Orchestrates the pipeline execution.
  - **Logic:**
    1. Sets up system logging.
    2. Runs the scraper to download page contents.
    3. Exits with code 0 if the data is not new.
    4. Extracts data from the HTML tables and maps it to a flat row.
    5. Checks if the mapped row contains any data. If all fields are null, terminates with code 1.
    6. Generates the output files.
    7. Returns 0 on success, or 1 if an exception is caught.

---

## 5. Pipeline Execution Flow

```mermaid
graph TD
    A[main.py Entry] --> B[orchestrator.py main]
    B --> C[scraper.py download]
    C --> D[Initialize Stealth Selenium WebDriver]
    D --> E[Navigate & Scroll URL]
    E --> F["Extract 'As of [Date]' & Raw HTML"]
    F --> G[Convert Date to Period YYYY-Q#]
    G --> H["Compare with last_seen_date.json"]
    
    H -->|Period Matches & Date Check Enabled| I["Log 'No new data' & Exit Cleanly"]
    H -->|New Period or Date Check Bypassed| J[extractor.py extract]
    
    J --> K[Parse HTML with BeautifulSoup]
    K --> L[Locate Tables via Keyword Scoring]
    L --> M[Parse Table Cells & Normalise Asset Labels]
    M --> N["extractor.py build_row: Map to Mnemonic Series Codes"]
    
    N --> X{"Sanity Check: Mapped Values > 0?"}
    X -->|No| Y["Log Error & Abort - Return 1"]
    X -->|Yes| O[file_generator.py generate_files]
    
    O --> P[Read Master CSV Raw Lines]
    P --> Q[Format & Append New Row at End of Master CSV]
    Q --> R[Write Master XLSX Copy]
    R --> S[Write DATA & META XLS Files]
    S --> T[Compress spreadsheets into ZIP Archive]
    T --> U[Wipe and Sync output/latest/ Directory]
    U --> V[Write state to last_seen_date.json]
    V --> W[Return 0 - Success]
```

---

## 6. Verification and Troubleshooting

### 6.1 Simulating a Fresh Run

To test the pipeline when no new quarter has been published on the website:

1. Locate the file [Master_USAF_COPER_DATA.csv](file:///D:/Projects/SIMBA-RUNBOOKS/USAF_COPER/Master_Data/Master_USAF_COPER_DATA.csv).
2. Delete the last row (e.g., the row starting with `2025-Q3`). Make sure there are no trailing empty lines left in the file.
3. Delete the file `Master_Data/last_seen_date.json` or edit it to set the `last_period` to an older quarter (e.g., `2025-Q2`).
4. Run the pipeline command:
   ```bash
   python main.py
   ```
5. Confirm that the pipeline completes successfully, recreates the output files, and appends the missing row back to the Master CSV.

### 6.2 Bypassing Date Validation

If you want to run the pipeline and update outputs without modifying the database files:

1. Open [config.py](file:///D:/Projects/SIMBA-RUNBOOKS/USAF_COPER/config.py).
2. Set `BYPASS_DATE_CHECK = True`.
3. Run the pipeline. The script will run the extraction and generate output files even if the website period matches `last_seen_date.json`.

### 6.3 Handling Logging Failures

If you encounter console display exceptions in Windows environments, verify that the logging configuration does not output non-ASCII Unicode characters (e.g., `✓` or `→`). The orchestrator has been updated to use ASCII characters (`[OK]` and `->`) to prevent console encoding crashes.
