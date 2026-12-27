# Zippto Night Owl
Are late-night (12 AM to 4 AM) orders making or losing money?

**Live dashboard:** https://zippto-night-owl-sumalatha.streamlit.app

![Dashboard](dashboard.png)

## Key results (since 28 Sep 2026)
- Contribution margin per order: night -₹21.52, day ₹97.17
- Night orders: 16.89% of all orders
- Average order value: night ₹475.08, day ₹575.30
- Most negative city at night: Hyderabad (-₹52.14 per order)
- Night repeat rate: 85.72%
- Free delivery: night orders per user +14.85%, but margin per user fell from ₹40.30 to ₹27.82 (before store cost)

Refunds are not deducted in the margin, following the cost sheet formula.

## Data cleaning
- Removed 3,702 duplicate order rows
- Converted 102,224 UTC timestamps to IST
- Removed test orders and fixed city spellings
- Linked refunds to their original orders

## Files
- analysis.ipynb: cleaning and 12 answers with outputs
- clean_data.py, analysis.py: same work as scripts
- dashboard.py: Streamlit dashboard
- dashboard_data.csv.gz, experiment_users.csv: dashboard data
- 1797833337810-zippto_night_owl_v1.1.zip: dataset from India AI Open

## Run
Extract the dataset zip into a folder named
1797833337810-zippto_night_owl_v1.1, then:

    pip install -r requirements.txt scipy
    python clean_data.py
    python analysis.py
    streamlit run dashboard.py
