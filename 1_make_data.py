# Step 1: make SAMPLE data (invented numbers, only for practice)
import numpy as np
import pandas as pd

rng = np.random.default_rng(1)          # same numbers every run
filings, branches, rates = [], [], []

for bank in range(101, 121):            # 20 sample banks
    size = rng.uniform(100_000, 2_000_000)   # in $ thousands
    ytd = 0
    for year in [2025, 2026]:
        for q in [1, 2, 3, 4]:
            if year == 2026 and q == 4:
                continue                # data stops at Q3 2026
            if q == 1:
                ytd = 0                 # year-to-date restarts
            avg = size * rng.uniform(0.95, 1.05)
            rate = rng.uniform(0.035, 0.045)
            ytd += avg * rate / 4
            total = avg * rng.uniform(0.98, 1.02)
            filings.append([bank, year, q, round(ytd), round(avg),
                            round(total * rng.uniform(0.2, 0.5)), round(total)])
    for year in [2024, 2025, 2026]:
        for county in rng.choice(8, 3, replace=False):
            branches.append([bank, year, county, round(rng.uniform(50_000, 500_000))])

for year in [2025, 2026]:
    for q in [1, 2, 3, 4]:
        if not (year == 2026 and q == 4):
            rates.append([year, q, round(rng.uniform(3.6, 4.4), 2), round(rng.uniform(3.6, 4.4), 2)])

pd.DataFrame(filings, columns=["rssd_id", "year", "quarter", "ytd_expense", "avg_balance",
                               "maturing_3m", "total_large"]).to_csv("filings.csv", index=False)
pd.DataFrame(branches, columns=["rssd_id", "year", "county", "deposits"]).to_csv("branches.csv", index=False)
pd.DataFrame(rates, columns=["year", "quarter", "effr", "tbill_3m"]).to_csv("rates.csv", index=False)
print("Sample data created")
