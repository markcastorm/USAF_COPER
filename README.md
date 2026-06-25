# USAF_COPER SIMBA Runbook Pipeline

This project implements the SIMBA pipeline for scraping, extracting, and processing quarterly asset allocation and performance data from Colorado PERA (COPER) at https://www.copera.org/asset-allocation.

The pipeline runs automatically, checking if new data is available compared to the last processed period, extracting data from dynamic HTML tables without relying on hardcoded coordinates, and updating a Master CSV file without altering historical values.

## Table of Contents
1. Prerequisites
2. Setup and Installation
3. Configuration Settings
4. Pipeline Directory Structure
5. How to Run the Pipeline
6. Outputs and Assets
7. Error Handling and Logging
8. Debugging and Development

---

## 1. Prerequisites

To run this pipeline, you need the following installed on your system:
* Python 3.8 or higher
* Google Chrome Browser
* Google Chrome WebDriver (compatible with your installed version of Chrome)

Required Python packages:
* beautifulsoup4
* selenium
* selenium-stealth
* pandas
* xlwt
* openpyxl

---

## 2. Setup and Installation

Follow these steps to set up the environment:

1. Clone or download the repository to your local project directory.
2. Navigate to the project directory.
3. Install the dependencies using pip:
   ```bash
   pip install beautifulsoup4 selenium selenium-stealth pandas xlwt openpyxl
   ```
4. Verify Chrome is installed and its version matches the Chrome WebDriver in your system path.

---

## 3. Configuration Settings

All pipeline configurations are maintained inside config.py. The following key settings can be updated:

* HEADLESS_MODE: Set to True (default) to run the Chrome browser in the background without opening a window.
* WAIT_TIMEOUT: Specifies the maximum wait time (in seconds) for elements to load on the website.
* BYPASS_DATE_CHECK: Set to True if you want to skip the quarter-freshness check and force scrape the website regardless of whether the data is new.
* SERIES_DEFINITIONS: A strict list mapping the Series Code, description, source table type, source column name, and asset class row label on the website.

---

## 4. Pipeline Directory Structure

The workspace contains the following files:

* config.py: Holds constant variables, browser settings, and absolute order of series definitions.
* scraper.py: Initiates selenium, bypasses bot detection using stealth and CDP overrides, scrolls pages, and scrapes date headings and HTML table content.
* extractor.py: Locates tables on the page, extracts raw text, normalizes classes, maps columns, and formats cell data.
* file_generator.py: Appends new rows to Master_USAF_COPER_DATA.csv using a non-interfering text writer, writes DATA .xls and META .xls files, and packs them into a ZIP archive.
* orchestrator.py: Chains scraper, extractor, and file generator runs together, implementing entry controls and status logs.
* main.py: Serves as the script entry point for command-line execution.
* Master_Data/: Holds the Master CSV database (Master_USAF_COPER_DATA.csv) and state file (last_seen_date.json).
* output/: Holds folders of generated ZIP, XLS, and Master XLSX files categorized by timestamp runs, along with a latest/ directory.

---

## 5. How to Run the Pipeline

To run the pipeline execution, execute main.py using python:
```bash
python main.py
```

### Flow description:
1. The script initializes Chrome and loads https://www.copera.org/asset-allocation.
2. It parses the "As of [Date]" text from the page.
3. It converts the date to a period string (e.g., 2025-Q3).
4. If last_seen_date.json has the same period (and BYPASS_DATE_CHECK is False), it exits cleanly.
5. If new, it extracts both Asset Allocation and Market Value tables, builds output files, appends a single row to the Master CSV, updates the state file, and exits.

---

## 6. Outputs and Assets

When a new run compiles successfully, the pipeline generates the following assets:

* Master CSV Update: A new row is appended to Master_Data/Master_USAF_COPER_DATA.csv.
* Output Run Directory: Located at output/YYYYMMDD_HHMMSS/ containing:
  - USAF_COPER_DATA_YYYYMMDD_HHMMSS.xls: Extracted data for all periods.
  - USAF_COPER_META_YYYYMMDD_HHMMSS.xls: Generated series metadata sheet.
  - USAF_COPER_YYYYMMDD_HHMMSS.ZIP: Combined archive of DATA and META files.
  - USAF_COPER_DATA_YYYYMMDD_HHMMSS_master.xlsx: Master excel sheet copy.
* Latest Directory Sync: The output/latest/ directory is wiped and replaced with copies of the latest run output files.

---

## 7. Error Handling and Logging

All pipeline operations write progress records to the stdout stream using standard logging. 
If the process fails, the orchestrator logs the exception and returns exit code 1.

Key validation controls:
* If the scraper cannot locate the "As of" header on the page, a RuntimeError is raised.
* If table scoring yields no matching tables, a ValueError is raised.
* If the extracted flat row contains zero non-null values, the pipeline terminates.

---

## 8. Debugging and Development

To test the pipeline flow locally:
1. Delete Master_Data/last_seen_date.json (or edit it to an older period).
2. Remove the last data row from Master_Data/Master_USAF_COPER_DATA.csv.
3. Execute the pipeline (python main.py).
4. Inspect the terminal output for success statements. Verify the generated directories under output/ and verify that the appended master row aligns exactly with your dataset requirements.
