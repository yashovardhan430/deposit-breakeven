# When does cutting a deposit rate cost the bank money?

## The idea
A bank pays interest on large deposits. Paying a bit less saves money.
But some customers leave, and borrowing to replace their money costs more.
**Question: how many can leave before the saving is gone?**

## The answer (example)
| Item | Value |
|---|---|
| Deposits renewing | $2 billion |
| Rate cut | 0.15% (15 basis points) |
| Replacement costs more than the old rate by | 0.60% |
| Break-even runoff | 0.15 / (0.15 + 0.60) = **20%** |

| Money that leaves | Result per year |
|---|---|
| 10% | save $1.5 million |
| 20% | save nothing |
| 25% | lose $0.75 million |

**Decision:** test the lower rate on some customers, compare with others, and stop if runoff may reach 20%.

## Run it
    pip install -r requirements.txt
    python 1_make_data.py
    sqlite3 bank.db < 2_query.sql
    python 3_analysis.py
    python 4_make_powerbi.py

Then double-click `dashboard.html`.

## Files
| File | Job | Tool |
|---|---|---|
| 1_make_data.py | makes sample data | Python |
| 2_query.sql | cleans and joins data | SQL |
| 3_analysis.py | finds reasons and break-even | Pandas, NumPy |
| dashboard.html | interactive screen | HTML, CSS, JS |
| 4_make_powerbi.py | builds the Power BI project | Python |
| load_real_data.py | reads real downloads (optional) | Pandas |

## Power BI (ready-made, 4 pages)
1. Install Power BI Desktop (free, Windows only) from the Microsoft Store.
2. Open `powerbi/DepositBreakEven.pbip`.
3. If it will not open: File > Options > Preview features, tick the Power BI Project,
   TMDL and enhanced report format (PBIR) options if listed, then restart.
4. Click **Refresh now** on the yellow bar (or **Refresh** on Home). Charts stay empty until you do.
5. To keep one single file: File > Save as > `.pbix`.

Pages: Overview, Why cost changed, Compare banks, Break-even.

After changing the data, run `python 4_make_powerbi.py` again.

## Real data links
- Call Reports: https://cdr.ffiec.gov/Public/PWS/DownloadBulkData.aspx
- Branch deposits: https://banks.data.fdic.gov/bankfind-suite/SOD/customDownload
- Fed funds rate: https://fred.stlouisfed.org/series/EFFR
- 3-month Treasury: https://fred.stlouisfed.org/series/DGS3MO

Put them in the folders listed at the top of `load_real_data.py`, then run it instead of step 1.

## Limits (say these in your presentation)
- The included data is invented. Do not present it as real bank results.
- Page 1 shows large time deposit cost only, not total funding cost or interest margin.
- Public data cannot show which customers left.
- Deposits over $250,000 are not always uninsured or business money.
- Mergers are not removed, and there is no regression model, to keep the code easy.
- Check the Call Report codes against the form for each quarter.
- load_real_data.py has not been tested on real downloads.
