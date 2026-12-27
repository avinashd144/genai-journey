"""Download data from NHTSA's public APIs."""
import time

import requests

COMPLAINTS_URL = 'https://api.nhtsa.gov/complaints/complaintsByVehicle'


def fetch_complaints(make: str, model: str, year: int) -> list[dict]:
    """Return NHTSA complaints for one vehicle, retrying on rate limits and server errors."""
    params = {'make': make, 'model': model, 'modelYear': year}
    for attempt in range(3):
        res = requests.get(COMPLAINTS_URL, params=params, timeout=30)
        if res.status_code == 200:
            return res.json()['results']
        if res.status_code == 429 or 500 <= res.status_code <= 599:
            time.sleep(2 ** attempt)
        else:
            print('Error:', res.status_code)
            return []
    print('Gave up after 3 attempts:', res.status_code)
    return []