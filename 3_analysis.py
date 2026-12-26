# Step 3: why did cost change, and how much runoff can we afford?
import numpy as np
import pandas as pd

df = pd.read_csv("result.csv").sort_values(["rssd_id", "year", "quarter"])

# --- Part A: split the change into balance effect and rate effect ---
df["period_no"] = df.year * 4 + df.quarter
prev = df.groupby("rssd_id")[["avg_balance", "cost", "period_no"]].shift(1)
ok = df.period_no - prev.period_no == 1        # only compare back-to-back quarters

bal_change = df.avg_balance - prev.avg_balance
rate_change = df.cost - prev.cost
# these three explain the change in YEARLY-RATE expense, in $ thousands
df["balance_effect"] = (bal_change * prev.cost).where(ok)
df["rate_effect"] = (rate_change * prev.avg_balance).where(ok)
df["both_effect"] = (bal_change * rate_change).where(ok)
df.to_csv("powerbi_data.csv", index=False)

# --- Part B: break-even calculator ---
balance = 2_000_000_000     # $2 billion
cut = 0.0015                # we cut the rate by 15 basis points
premium = 0.0060            # replacement money costs 60 bp more than the OLD offer

runoff = np.array([0.10, 0.20, 0.25])
saving = balance * (1 - runoff) * cut
extra_cost = balance * runoff * premium
net = saving - extra_cost
break_even = cut / (cut + premium)

for r, n in zip(runoff, net):
    print(f"Runoff {r:.0%}: net saving ${n:,.0f}")
print(f"Break-even runoff: {break_even:.0%}")

# --- Part C: send data to the web dashboard ---
keep = ["year", "quarter", "rssd_id", "cost", "effr", "repricing_share", "peer_rank"]
with open("data.js", "w") as f:
    f.write("const DATA = " + df[keep].to_json(orient="records") + ";")
