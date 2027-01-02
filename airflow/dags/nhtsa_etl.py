"""Daily NHTSA complaints pipeline: extract, validate, load, score and flag spikes."""
import sys
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.sdk import dag, task

sys.path.insert(0, '/opt/airflow/project')  # the project folder docker-compose mounts


@dag(
    schedule='@daily',
    start_date=pendulum.datetime(2026, 12, 1, tz='UTC'),
    catchup=False,
    max_active_runs=1,
    default_args={'retries': 2, 'retry_delay': timedelta(seconds=30)},
    tags=['nhtsa'],
)
def nhtsa_etl():

    @task
    def extract(logical_date=None) -> str:
        from datetime import date
        from airflow.sdk.exceptions import AirflowFailException
        import etl
        run_date = logical_date.date() if logical_date else date.today()
        if run_date < date.today() and not (etl.RAW_DIR / run_date.isoformat()).exists():
            raise AirflowFailException(f'No raw copy saved for {run_date}')
        return str(etl.extract(run_date))

    @task
    def transform_and_validate(txt_path: str) -> str:
        import etl
        clean = etl.transform(Path(txt_path))
        etl.validate(clean)
        day = Path(txt_path).parent.name  # the raw folder's date, e.g. 2026-12-31
        staging = etl.BASE_DIR / 'data' / 'staging' / f'clean_{day}.parquet'
        staging.parent.mkdir(parents=True, exist_ok=True)
        clean.to_parquet(staging, index=False)
        return str(staging)

    @task
    def load(staging_path: str) -> None:
        import pandas as pd
        import etl
        etl.load(pd.read_parquet(staging_path))

    @task
    def score() -> str:
        import scoring
        predictions = scoring.score_complaints()
        return str(scoring.save_predictions(predictions))

    @task
    def flag_spikes(predictions_path: str) -> None:
        import pandas as pd
        import scoring
        weekly = scoring.weekly_spikes(pd.read_parquet(predictions_path))
        scoring.save_weekly(weekly)

    loaded = load(transform_and_validate(extract()))
    scored = score()
    loaded >> scored
    flag_spikes(scored)


nhtsa_etl()