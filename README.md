# GenAI journey: NHTSA vehicle complaints

My hands-on path from Python basics to GenAI engineering, using public data from the US National Highway Traffic Safety Administration (NHTSA). A personal practice project.

## What's here so far
- **Python and pandas (lectures 1.1–1.9):** the NHTSA complaints API with retries; cleaning the 2020–2024 complaints file into Parquet (85,685 rows for model years 2019–2021).
- **Exploration and charts (1.10):** one row per complaint with groupby (58,702 complaints), the most-named components, and a monthly chart showing the February 2022 Tesla Model 3 spike ("phantom braking").
- **SQL (1.11–1.13):** SQLite queries, joining NHTSA recalls without double counting, and window functions (ROW_NUMBER, LAG) that flag month-over-month jumps per component.

## How to run
1. Create a virtual environment and run `pip install -r requirements.txt`.
2. Download COMPLAINTS_RECEIVED_2020-2024.zip from NHTSA's complaints flat files into `data/raw/`. Data isn't stored in this repository.
3. Run the notebooks in order.

## Data
Public NHTSA complaints and recalls: https://catalog.data.gov/dataset/nhtsas-office-of-defects-investigation-odi-complaints
Complaints are reports from owners, not confirmed defects.