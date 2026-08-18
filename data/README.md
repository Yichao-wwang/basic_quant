# Data folder README

Place your datasets here following the naming convention below.

daily.parquet
  - path: data/daily.parquet
  - columns: date (YYYY-MM-DD), ticker, close (adjusted), volume, market_cap, industry

minute folder
  - path: data/minute/
  - file per date: YYYY-MM-DD.parquet or YYYY-MM-DD.csv
  - columns: datetime (YYYY-MM-DD HH:MM:SS), ticker, price (adjusted), volume

Notes:
- For large datasets, do NOT commit raw data to git. Use external storage (S3/OSS/COS) and mount or download to data/ prior to running.
- If you only have full-day minute files, the pipeline will read and select the first N minutes per ticker per day (configurable).
