# Optional: use REAL data instead of step 1.
# Folders:  real/ffiec/03312025/  (unzipped Call Report .txt files, one folder per quarter)
#           real/sod/*.csv        (FDIC Summary of Deposits, June 2024, 2025, 2026)
#           real/EFFR.csv and real/DGS3MO.csv  (from FRED)
import glob, os
import pandas as pd

CODES = {"RIADHK04": "ytd_expense", "RCONHK17": "avg_balance",
         "RCONHK12": "maturing_3m", "RCONJ474": "total_large"}
filings, links = [], []

for folder in sorted(glob.glob("real/ffiec/*")):
    date = os.path.basename(folder)                  # MMDDYYYY
    data = {}
    for file in glob.glob(folder + "/*.txt"):
        t = pd.read_csv(file, sep="\t", dtype=str)
        if "IDRSSD" not in t.columns:
            continue
        t = t.dropna(subset=["IDRSSD"]).set_index("IDRSSD")
        if "FDIC Certificate Number" in t.columns:   # the bank list (POR) file
            links.append(pd.DataFrame({"rssd_id": t.index,
                                       "cert": t["FDIC Certificate Number"].str.strip().values}))
        for code, name in CODES.items():
            if code in t.columns:
                data[name] = pd.to_numeric(t[code], errors="coerce")
    q = pd.DataFrame(data).dropna(subset=["ytd_expense", "avg_balance"])
    q["year"], q["quarter"] = int(date[4:]), int(date[:2]) // 3
    filings.append(q.rename_axis("rssd_id").reset_index())

cols = ["rssd_id", "year", "quarter"] + list(CODES.values())
pd.concat(filings)[cols].to_csv("filings.csv", index=False)

sod = pd.concat([pd.read_csv(f, dtype=str) for f in glob.glob("real/sod/*.csv")])
link = pd.concat(links).drop_duplicates("cert", keep="last")
sod = sod.merge(link, left_on="CERT", right_on="cert")
sod["deposits"] = pd.to_numeric(sod["DEPSUMBR"].str.replace(",", ""))
sod = sod.rename(columns={"YEAR": "year", "STCNTYBR": "county"})
# county totals need ALL banks, so keep every bank in the file
sod[["rssd_id", "year", "county", "deposits"]].to_csv("branches.csv", index=False)

def quarterly(name, new_name):
    r = pd.read_csv(f"real/{name}.csv", index_col=0, parse_dates=True, na_values=".")
    daily = r[name].asfreq("D").ffill()              # fill weekends and holidays
    return daily.groupby([daily.index.year, daily.index.quarter]).mean().rename(new_name)

rates = pd.concat([quarterly("EFFR", "effr"), quarterly("DGS3MO", "tbill_3m")], axis=1)
rates.rename_axis(["year", "quarter"]).reset_index().to_csv("rates.csv", index=False)
print("Real data ready. Now run steps 2 and 3.")
