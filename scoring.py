"""Batch scoring and spike detection for NHTSA complaints.

Loads the TF-IDF model saved in lecture 2.12, predicts a component system for
every complaint in the clean layer, counts complaints per system per week and
flags spikes. Results go to data/curated/ as Parquet files, which the
dashboard reads, and as tables in a SQLite database, for SQL queries.
"""
import logging
import sqlite3
from pathlib import Path

import joblib
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
CLEAN_DIR = BASE_DIR / 'data' / 'clean' / 'complaints'
MODEL_FILE = BASE_DIR / 'data' / 'models' / 'tfidf_complaints.joblib'
CURATED_DIR = BASE_DIR / 'data' / 'curated'
DB_FILE = CURATED_DIR / 'predictions.db'

logger = logging.getLogger(__name__)


def score_complaints() -> pd.DataFrame:
    """Predict a system, with a confidence, for every complaint."""
    columns = ['ODINO', 'LDATE', 'MAKETXT', 'MODELTXT', 'COMPDESC', 'CDESCR']
    raw = pd.read_parquet(CLEAN_DIR, columns=columns)
    raw['system'] = raw['COMPDESC'].str.split(':').str[0].str.strip()
    complaints = raw.groupby('ODINO').agg(
        received=('LDATE', 'first'),
        make=('MAKETXT', 'first'),
        model_name=('MODELTXT', 'first'),
        systems=('system', lambda s: ', '.join(sorted(set(s)))),
        text=('CDESCR', 'first'),
    ).dropna(subset=['text']).reset_index()

    model = joblib.load(MODEL_FILE)
    probabilities = model.predict_proba(complaints['text'])
    complaints['predicted'] = model.classes_[probabilities.argmax(axis=1)]
    complaints['confidence'] = probabilities.max(axis=1)
    logger.info('Scored %d complaints', len(complaints))
    return complaints


def weekly_spikes(predictions: pd.DataFrame, ratio: float = 2.0,
                  minimum: int = 30) -> pd.DataFrame:
    """Count complaints per predicted system per week and flag spikes.

    A week runs Monday to Sunday. Part weeks at either end are dropped,
    because a short week looks like a sudden fall. A spike is a week with
    at least `ratio` times the previous week's complaints and at least
    `minimum` complaints.
    """
    received = predictions['received'].dt.normalize()
    first_week = pd.offsets.Week(weekday=0).rollforward(received.min())
    last_sunday = pd.offsets.Week(weekday=6).rollback(received.max())
    last_week = last_sunday - pd.Timedelta(days=6)

    week = received.dt.to_period('W-SUN').dt.start_time.rename('week')
    keep = week.between(first_week, last_week)
    counts = (predictions[keep].groupby([week[keep], 'predicted']).size()
              .unstack(fill_value=0))
    weekly = counts.stack().rename('complaints').reset_index()
    weekly = weekly.sort_values(['predicted', 'week'], ignore_index=True)

    weekly['last_week'] = weekly.groupby('predicted')['complaints'].shift(1)
    weekly['growth'] = weekly['complaints'] / weekly['last_week']
    weekly['spike'] = ((weekly['growth'] >= ratio)
                       & (weekly['complaints'] >= minimum))
    logger.info('%d spikes in %d weeks', weekly['spike'].sum(),
                weekly['week'].nunique())
    return weekly


def save_predictions(predictions: pd.DataFrame) -> Path:
    """Replace the saved predictions, so a re-run gives the same result."""
    CURATED_DIR.mkdir(parents=True, exist_ok=True)
    path = CURATED_DIR / 'predictions.parquet'
    predictions.to_parquet(path, index=False)
    with sqlite3.connect(DB_FILE) as con:
        predictions.to_sql('predictions', con, if_exists='replace',
                           index=False)
    return path


def save_weekly(weekly: pd.DataFrame) -> Path:
    """Replace the saved weekly counts, so a re-run gives the same result."""
    CURATED_DIR.mkdir(parents=True, exist_ok=True)
    path = CURATED_DIR / 'weekly_counts.parquet'
    weekly.to_parquet(path, index=False)
    with sqlite3.connect(DB_FILE) as con:
        weekly.to_sql('weekly_counts', con, if_exists='replace', index=False)
    return path


if __name__ == '__main__':
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    predictions = score_complaints()
    weekly = weekly_spikes(predictions)
    save_predictions(predictions)
    save_weekly(weekly)
    print(f"{len(predictions)} complaints scored, "
          f"{int(weekly['spike'].sum())} spikes")