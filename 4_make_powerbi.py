# Step 4: build the Power BI project from powerbi_data.csv
import json, os, shutil
import pandas as pd

OUT, NAME = "powerbi", "DepositBreakEven"
report = f"{OUT}/{NAME}.Report"
model = f"{OUT}/{NAME}.SemanticModel"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
shutil.rmtree(OUT, ignore_errors=True)

def save(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content if isinstance(content, str) else json.dumps(content, indent=2))

# ---------- 1. DATA ----------
df = pd.read_csv("powerbi_data.csv")
df.insert(0, "period", df.year.astype(str) + " Q" + df.quarter.astype(str))
cols = ["period", "rssd_id", "cost", "effr", "repricing_share", "avg_balance",
        "concentration", "peer_rank", "balance_effect", "rate_effect", "both_effect"]
df = df[cols]

def table(name, columns, query, measures=(), kind="calculated"):
    """columns = list of (name, type); measures = list of (name, formula, format)"""
    text = f"table '{name}'\n\n"
    for m, dax, fmt in measures:
        text += f"\tmeasure '{m}' = {dax}\n\t\tformatString: {fmt}\n\n"
    for c, t in columns:
        source_column = f"[{c}]" if kind == "calculated" else c
        inferred = "\t\tisNameInferred\n" if kind == "calculated" else ""
        text += (f"\tcolumn '{c}'\n\t\tdataType: {t}\n\t\tsummarizeBy: none\n"
                 f"{inferred}\t\tsourceColumn: {source_column}\n\n")
    text += f"\tpartition '{name}' = {kind}\n\t\tmode: import\n\t\tsource =\n"
    text += "".join(f"\t\t\t\t{line}\n" for line in query.splitlines())
    save(f"{model}/definition/tables/{name}.tmdl", text)

types = {c: "double" for c in cols}
types["period"], types["rssd_id"] = "string", "int64"
m_types = {"string": "type text", "int64": "Int64.Type", "double": "type number"}
type_list = ", ".join(f'{{"{c}", {m_types[types[c]]}}}' for c in cols)

if len(df) <= 2000:                      # small data: a DAX table inside the project
    def value(v, t):
        if pd.isna(v):
            return "BLANK()"
        if t == "string":
            return f'"{v}"'
        return str(int(v)) if t == "int64" else f"{v:.12f}"
    dax_types = {"string": "STRING", "int64": "INTEGER", "double": "DOUBLE"}
    header = ",\n".join(f'"{c}", {dax_types[types[c]]}' for c in cols)
    rows = ",\n".join("{" + ", ".join(value(v, types[c]) for c, v in zip(cols, r)) + "}"
                      for r in df.astype(object).values.tolist())
    query, kind = f"DATATABLE(\n{header},\n{{\n{rows}\n}}\n)", "calculated"
else:                                    # big data: read the CSV file with Power Query
    df.to_csv("powerbi_big.csv", index=False)
    path = os.path.abspath("powerbi_big.csv")
    m_types = {"string": "type text", "int64": "Int64.Type", "double": "type number"}
    type_list = ", ".join(f'{{"{c}", {m_types[types[c]]}}}' for c in cols)
    query = (f'let\nSource = Csv.Document(File.Contents("{path}"), [Delimiter=",", Encoding=65001]),\n'
             'Data = Table.PromoteHeaders(Source),\n'
             f'Typed = Table.TransformColumnTypes(Data, {{{type_list}}}, "en-US")\nin\nTyped')
    kind = "m"

table("Bank", [(c, types[c]) for c in cols], query, [
    ("Average Cost", "AVERAGE(Bank[cost])", "0.00%"),
    ("Fed Funds Rate", "AVERAGE(Bank[effr])", "0.00%"),
    ("Repricing Share", "AVERAGE(Bank[repricing_share])", "0.0%"),
    ("Market Concentration", "AVERAGE(Bank[concentration])", "0.000"),
    ("Peer Rank", "AVERAGE(Bank[peer_rank])", "0%"),
    ("Banks", "DISTINCTCOUNT(Bank[rssd_id])", "0"),
    ("Balance Effect", "SUM(Bank[balance_effect])", "#,0"),
    ("Rate Effect", "SUM(Bank[rate_effect])", "#,0"),
    ("Both Effect", "SUM(Bank[both_effect])", "#,0"),
], kind)

# ---------- 2. SLIDER TABLES for the break-even page ----------
def numbers(name, column, start, count, step, measures=()):
    end = start + (count - 1) * step
    q = f'SELECTCOLUMNS(GENERATESERIES({start}, {end}, {step}), "{column}", [Value])'
    table(name, [(column, "int64")], q, measures)

PICK = ("VAR B = SELECTEDVALUE('Balance'[Billion], 2) * 1000000000 "
        "VAR C = SELECTEDVALUE('Cut'[Cut bp], 15) / 10000 "
        "VAR P = SELECTEDVALUE('Premium'[Premium bp], 60) / 10000 ")
numbers("Balance", "Billion", 1, 5, 1)
numbers("Cut", "Cut bp", 5, 10, 5)
numbers("Premium", "Premium bp", 0, 21, 10)
numbers("Runoff", "Runoff %", 0, 51, 1, [
    ("Net Saving", PICK + "VAR R = SELECTEDVALUE('Runoff'[Runoff %], 10) / 100 "
                          "RETURN B * ((1 - R) * C - R * P)", "$#,0"),
    ("Break Even Runoff", PICK + "RETURN DIVIDE(C, C + P)", "0.0%"),
])
numbers("Curve", "Curve Runoff %", 0, 51, 1, [
    ("Saving at Runoff", PICK + "VAR R = SELECTEDVALUE('Curve'[Curve Runoff %]) / 100 "
                                "RETURN B * ((1 - R) * C - R * P)", "$#,0"),
])

save(f"{model}/definition.pbism", {"$schema": SCHEMA + "item/semanticModel/definitionProperties/1.0.0/schema.json",
                                   "version": "4.0", "settings": {}})
save(f"{model}/definition/database.tmdl", "database\n\tcompatibilityLevel: 1567\n")
save(f"{model}/definition/model.tmdl",
     "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\n"
     + "".join(f"ref table {t}\n" for t in ["Bank", "Balance", "Cut", "Premium", "Runoff", "Curve"]))

# ---------- 3. REPORT PAGES ----------
def col(t, c):
    return {"field": {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}},
            "queryRef": f"{t}.{c}"}

def mea(t, m):
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": t}}, "Property": m}},
            "queryRef": f"{t}.{m}"}

def lit(v):
    return {"expr": {"Literal": {"Value": v}}}

def visual(kind, x, y, w, h, roles, title, objects=None):
    v = {"visualType": kind,
         "query": {"queryState": {r: {"projections": f} for r, f in roles.items()}},
         "visualContainerObjects": {"title": [{"properties": {"show": lit("true"), "text": lit(f"'{title}'")}}]}}
    if objects:
        v["objects"] = objects
    return (x, y, w, h, v)

def card(x, y, w, t, m, title):
    return visual("card", x, y, w, 120, {"Values": [mea(t, m)]}, title)

def slicer(x, y, w, t, c, title):
    one = {"data": [{"properties": {"mode": lit("'Dropdown'")}}],
           "selection": [{"properties": {"singleSelect": lit("true")}}]}
    return visual("slicer", x, y, w, 90, {"Values": [col(t, c)]}, title, one)

period = col("Bank", "period")
pages = {
    "Overview": [
        card(20, 20, 400, "Bank", "Average Cost", "Average deposit cost"),
        card(440, 20, 400, "Bank", "Repricing Share", "Repricing within 3 months"),
        card(860, 20, 400, "Bank", "Banks", "Banks"),
        visual("lineChart", 20, 160, 620, 540, {"Category": [period],
               "Y": [mea("Bank", "Average Cost"), mea("Bank", "Fed Funds Rate")]}, "Deposit cost and Fed funds rate"),
        visual("clusteredColumnChart", 660, 160, 600, 540, {"Category": [period],
               "Y": [mea("Bank", "Repricing Share")]}, "Share repricing soon"),
    ],
    "Why cost changed": [
        visual("clusteredColumnChart", 20, 20, 1240, 400, {"Category": [period],
               "Y": [mea("Bank", "Balance Effect"), mea("Bank", "Rate Effect"), mea("Bank", "Both Effect")]},
               "Change in yearly-rate expense ($ thousands)"),
        visual("tableEx", 20, 440, 1240, 260, {"Values": [period, mea("Bank", "Balance Effect"),
               mea("Bank", "Rate Effect"), mea("Bank", "Both Effect")]}, "Numbers"),
    ],
    "Compare banks": [
        slicer(20, 20, 300, "Bank", "period", "Choose a quarter"),
        visual("scatterChart", 20, 130, 620, 570, {"Category": [col("Bank", "rssd_id")],
               "X": [mea("Bank", "Market Concentration")], "Y": [mea("Bank", "Average Cost")]},
               "Cost against market concentration"),
        visual("tableEx", 660, 130, 600, 570, {"Values": [col("Bank", "rssd_id"), mea("Bank", "Average Cost"),
               mea("Bank", "Repricing Share"), mea("Bank", "Peer Rank")]}, "Bank list (higher rank = higher cost)"),
    ],
    "Break-even": [
        slicer(20, 20, 295, "Balance", "Billion", "Deposits ($ billion)"),
        slicer(335, 20, 295, "Cut", "Cut bp", "Rate cut (bp)"),
        slicer(650, 20, 295, "Premium", "Premium bp", "Replacement premium (bp)"),
        slicer(965, 20, 295, "Runoff", "Runoff %", "Runoff (%)"),
        card(20, 130, 610, "Runoff", "Net Saving", "Net saving per year"),
        card(650, 130, 610, "Runoff", "Break Even Runoff", "Break-even runoff"),
        visual("lineChart", 20, 270, 1240, 430, {"Category": [col("Curve", "Curve Runoff %")],
               "Y": [mea("Curve", "Saving at Runoff")]}, "Net saving at each runoff % (below zero = loss)"),
    ],
}

page_ids = []
for i, (title, visuals) in enumerate(pages.items(), 1):
    pid = f"page{i}"
    page_ids.append(pid)
    save(f"{report}/definition/pages/{pid}/page.json",
         {"$schema": SCHEMA + "item/report/definition/page/1.3.0/schema.json", "name": pid,
          "displayName": title, "displayOption": "FitToPage", "height": 720, "width": 1280})
    for j, (x, y, w, h, v) in enumerate(visuals, 1):
        vid = f"{pid}v{j}"
        save(f"{report}/definition/pages/{pid}/visuals/{vid}/visual.json",
             {"$schema": SCHEMA + "item/report/definition/visualContainer/2.0.0/schema.json", "name": vid,
              "position": {"x": x, "y": y, "z": j, "width": w, "height": h, "tabOrder": j}, "visual": v})

d = f"{report}/definition"
save(f"{d}/pages/pages.json", {"$schema": SCHEMA + "item/report/definition/pagesMetadata/1.0.0/schema.json",
                              "pageOrder": page_ids, "activePageName": page_ids[0]})
save(f"{d}/version.json", {"$schema": SCHEMA + "item/report/definition/versionMetadata/1.0.0/schema.json",
                          "version": "2.0.0"})
save(f"{d}/report.json", {"$schema": SCHEMA + "item/report/definition/report/1.3.0/schema.json",
                         "themeCollection": {}, "layoutOptimization": "None"})
save(f"{report}/definition.pbir", {"$schema": SCHEMA + "item/report/definitionProperties/2.0.0/schema.json",
     "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
save(f"{OUT}/{NAME}.pbip", {"$schema": SCHEMA + "pbip/pbipProperties/1.0.0/schema.json",
     "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}]})
print(f"Power BI project ready: open {OUT}/{NAME}.pbip")
