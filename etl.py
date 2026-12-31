"""ETL for NHTSA complaints: download, clean and store as Parquet by year."""
import csv
import logging
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd
import requests

logger = logging.getLogger('etl')

URL = 'https://static.nhtsa.gov/odi/ffdd/cmpl/COMPLAINTS_RECEIVED_2020-2024.zip'
BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / 'data' / 'raw'
CLEAN_DIR = BASE_DIR / 'data' / 'clean' / 'complaints'
KNOWN_SYSTEMS_FILE = BASE_DIR / 'reference' / 'component_systems.txt'

COLUMNS = [
    'CMPLID', 'ODINO', 'MFR_NAME', 'MAKETXT', 'MODELTXT', 'YEARTXT', 'CRASH',
    'FAILDATE', 'FIRE', 'INJURED', 'DEATHS', 'COMPDESC', 'CITY', 'STATE', 'VIN',
    'DATEA', 'LDATE', 'MILES', 'OCCURENCES', 'CDESCR', 'CMPL_TYPE',
    'POLICE_RPT_YN', 'PURCH_DT', 'ORIG_OWNER_YN', 'ANTI_BRAKES_YN',
    'CRUISE_CONT_YN', 'NUM_CYLS', 'DRIVE_TRAIN', 'FUEL_SYS', 'FUEL_TYPE',
    'TRANS_TYPE', 'VEH_SPEED', 'DOT', 'TIRE_SIZE', 'LOC_OF_TIRE',
    'TIRE_FAIL_TYPE', 'ORIG_EQUIP_YN', 'MANUF_DT', 'SEAT_TYPE',
    'RESTRAINT_TYPE', 'DEALER_NAME', 'DEALER_TEL', 'DEALER_CITY',
    'DEALER_STATE', 'DEALER_ZIP', 'PROD_TYPE', 'REPAIRED_YN', 'MEDICAL_ATTN',
    'VEHICLES_TOWED_YN', 'STATE_OF_INCIDENT', 'VEHICLE_OPERATOR',
]

KEEP = ['CMPLID', 'ODINO', 'MAKETXT', 'MODELTXT', 'YEARTXT', 'CRASH', 'FIRE',
        'INJURED', 'DEATHS', 'FAILDATE', 'LDATE', 'MILES', 'COMPDESC',
        'CDESCR', 'PROD_TYPE']


def clean_complaints(raw):
    """Clean NHTSA complaint rows for vehicles from model years 2019-2021."""
    df = raw[raw['PROD_TYPE'] == 'V']                          # vehicles only
    df = df[df['YEARTXT'].isin(['2019', '2020', '2021'])]      # model years 2019-2021

    for col in ['FAILDATE', 'LDATE']:                          # YYYYMMDD text -> dates
        df[col] = pd.to_datetime(df[col], format='%Y%m%d', errors='coerce')
    for col in ['MILES', 'INJURED', 'DEATHS', 'YEARTXT']:      # text -> numbers
        df[col] = pd.to_numeric(df[col], errors='coerce')
    # Keep MILES = 0: zero may be a valid reported value;
    # do not treat it as missing without evidence from the data dictionary.
    df.loc[df['MILES'] > 500000, 'MILES'] = float('nan')   # a car built in 2019–2021 can't have covered 500,000 miles by 2024.
    
    for col in ['CRASH', 'FIRE']:                              # 'Y'/'N' -> True/False
        df[col] = df[col].map({'Y': True, 'N': False})
    for col in ['MAKETXT', 'MODELTXT', 'COMPDESC']:            # tidy text
        df[col] = df[col].str.strip().str.upper()

    df = df.drop_duplicates()                                  # exact copies
    df = df[~(df['FAILDATE'] > df['LDATE'])]                   # incident can't come after receipt
    # Remove incidents occurring more than one year before the vehicle's model year.
    df = df[~(df['FAILDATE'].dt.year < df['YEARTXT'] - 1)]
    
    return df


def extract(run_date: date) -> Path:
    """Download the complaints zip into data/raw/<run_date>/, unzip it, and return the .txt path."""
    folder = RAW_DIR / run_date.isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    zip_path = folder / 'COMPLAINTS_RECEIVED_2020-2024.zip'
    txt_path = folder / 'COMPLAINTS_RECEIVED_2020-2024.txt'

    if zip_path.exists():
        logger.info('Already downloaded: %s', zip_path)
    else:
        logger.info('Downloading %s', URL)
        with requests.get(URL, stream=True, timeout=60) as res:
            res.raise_for_status()                       # stop loudly on 404 or 500
            part = zip_path.with_suffix('.part')
            with open(part, 'wb') as f:
                for chunk in res.iter_content(chunk_size=1024 * 1024):
                    f.write(chunk)
            part.rename(zip_path)                        # only a complete download gets the real name
        logger.info('Saved %s (%.1f MB)', zip_path, zip_path.stat().st_size / 1e6)

    if not txt_path.exists():
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(folder)
        logger.info('Unzipped into %s', folder)
    return txt_path


def transform(txt_path: Path) -> pd.DataFrame:
    """Read the raw tab-separated file and apply the cleaning rules from lecture 1.9."""
    raw = pd.read_csv(
        txt_path, sep='\t', header=None, names=COLUMNS, usecols=KEEP,
        dtype=str, quoting=csv.QUOTE_NONE, encoding='utf-8', on_bad_lines='warn',
    )
    clean = clean_complaints(raw)
    logger.info('Read %d raw rows, kept %d clean rows', len(raw), len(clean))
    return clean


def validate(clean: pd.DataFrame) -> None:
    """Stop the pipeline if the clean rows break any rule."""
    known = set(KNOWN_SYSTEMS_FILE.read_text(encoding='utf-8').splitlines())
    systems = set(clean['COMPDESC'].str.split(':').str[0].str.strip())
    unknown = sorted(systems - known)
    if unknown:
        logger.error('Unknown component systems: %s', unknown)
    checks = {
        'row count is 80,000 to 90,000': 80_000 <= len(clean) <= 90_000,
        'every ODINO is filled in': clean['ODINO'].fillna('').str.strip().ne('').all(),
        'every LDATE is in 2020-2024': clean['LDATE'].between('2020-01-01', '2024-12-31').all(),
        'ODINO + COMPDESC is unique': not clean.duplicated(['ODINO', 'COMPDESC']).any(),
        'every component system is known': not unknown,
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise ValueError(f'Data checks failed: {failed}')
    logger.info('All %d data checks passed', len(checks))


def load(clean: pd.DataFrame) -> None:
    """Save clean rows as Parquet, one folder per year the complaint was received."""
    out = clean.assign(year=clean['LDATE'].dt.year)
    out.to_parquet(CLEAN_DIR, partition_cols=['year'], index=False,
                   existing_data_behavior='delete_matching')
    logger.info('Wrote %d rows to %s', len(out), CLEAN_DIR)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO,
                        format='%(asctime)s %(levelname)s %(name)s: %(message)s')

    txt = extract(date.today())
    clean = transform(txt)
    validate(clean)
    load(clean)
    print(len(pd.read_parquet(CLEAN_DIR)))