# Zippto Night Delivery Dashboard

An interactive Streamlit dashboard and Python analysis checking if Zippto's late-night delivery (12 AM–4 AM) makes a profit or loss across 4 cities.

## Key Results
* **Overall Loss:** Night orders lose **₹21.52/order** because fixed night store costs outweigh variable profit.
* **By City:** Bengaluru (−₹1.77) and Mumbai (−₹9.41) are close to break-even, while Hyderabad (−₹52.14) and Gurugram (−₹50.65) lose money.
* **Free Delivery Test:** The initial order boost faded to **0%** by Week 16 while cutting profit per order by almost **40%**.

## Files Included
* `01_audit.py` & `01b_check.py` — Checks the raw data and finds 5 data issues (time zones, city names, duplicates, test orders, refunds).
* `02_clean.py` — Fixes those 5 data issues.
* `03_analysis.py` — Calculates profit/loss and free-delivery test results.
* `04_prep_dashboard.py` — Creates the small dashboard data file (`data/orders_dashboard.csv.gz`).
* `app.py` — The interactive Streamlit dashboard.
* `requirements.txt` — List of Python packages needed for the app.
* `zippto_night_owl_v1.1.zip` — Original challenge dataset zip file.
