"""Download data from NHTSA's public APIs."""
import logging
import time

import requests

logger = logging.getLogger(__name__)

COMPLAINTS_URL = 'https://api.nhtsa.gov/complaints/complaintsByVehicle'


def fetch_complaints(make: str, model: str, year: int) -> list[dict]:
    """Return NHTSA complaints for one vehicle, retrying on rate limits and server errors."""
    params = {'make': make, 'model': model, 'modelYear': year}
    for attempt in range(3):
        res = requests.get(COMPLAINTS_URL, params=params, timeout=30)
        if res.status_code == 200:
            results = res.json()['results']
            logger.info('%s %s %s: %d complaints', make, model, year, len(results))
            return results
        if res.status_code == 429 or 500 <= res.status_code <= 599:
            logger.warning('%s %s %s: HTTP %d on attempt %d of 3, waiting %d s',
                           make, model, year, res.status_code, attempt + 1, 2 ** attempt)
            time.sleep(2 ** attempt)
        else:
            logger.error('%s %s %s: HTTP %d, giving up', make, model, year, res.status_code)
            return []
    logger.error('%s %s %s: gave up after 3 attempts (HTTP %d)', make, model, year, res.status_code)
    return []