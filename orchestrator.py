import sys
import logging

import config
import scraper
import extractor
import file_generator

logger = logging.getLogger(__name__)


def main():
    """Run the full USAF_COPER pipeline. Returns 0 on success, 1 on failure."""
    logging.basicConfig(
        stream=sys.stdout,
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
    )

    try:
        logger.info('=== USAF_COPER pipeline started ===')

        # ── Step 1: Scrape ────────────────────────────────────────────────────
        logger.info('Step 1: Scraping https://www.copera.org/asset-allocation ...')
        scraped = scraper.download()

        date_str = scraped.get('date_str', '')
        period   = scraped.get('period')
        is_new   = scraped.get('is_new', True)

        logger.info(f'  Date on site : {date_str}')
        logger.info(f'  Period       : {period}')
        logger.info(f'  Is new data  : {is_new}')

        if not is_new:
            logger.info('No new data available. Pipeline exiting cleanly.')
            return 0

        # ── Step 2: Extract ───────────────────────────────────────────────────
        logger.info('Step 2: Extracting tables ...')
        extracted = extractor.extract(scraped)

        # Build the flat code→value row
        row = extractor.build_row(extracted)

        # Quick sanity check
        non_null = sum(1 for v in row.values() if v is not None)
        logger.info(f'  Mapped {non_null}/{len(row)} series values')

        if non_null == 0:
            logger.error('Extraction yielded zero mapped values — aborting.')
            return 1

        # ── Step 3: Generate files ────────────────────────────────────────────
        logger.info('Step 3: Generating output files ...')
        outputs = file_generator.generate_files(period, row, date_str)

        logger.info('=== USAF_COPER pipeline completed successfully ===')
        logger.info(f'  DATA  -> {outputs["data_xls"]}')
        logger.info(f'  META  -> {outputs["meta_xls"]}')
        logger.info(f'  ZIP   -> {outputs["zip"]}')
        logger.info(f'  XLSX  -> {outputs["xlsx_copy"]}')
        logger.info(f'  Latest-> {outputs["latest"]}')

        return 0

    except Exception as e:
        logger.exception(f'Pipeline failed: {e}')
        return 1
