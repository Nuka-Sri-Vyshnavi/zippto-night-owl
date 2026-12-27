import os, zipfile, urllib.request
import pandas as pd

URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
ZIP_PATH = "zippto_night_owl_v1.1.zip"
EXTRACT_DIR = "data"

if not os.path.exists(ZIP_PATH):
    print("Downloading dataset...")
    urllib.request.urlretrieve(URL, ZIP_PATH)

if not os.path.exists(EXTRACT_DIR):
    with zipfile.ZipFile(ZIP_PATH, "r") as z:
        z.extractall(EXTRACT_DIR)

print("\n=== FILES ===")
files = []
for root, _, fnames in os.walk(EXTRACT_DIR):
    for f in sorted(fnames):
        path = os.path.join(root, f)
        files.append(path)
        print(f" - {path} ({os.path.getsize(path):,} bytes)")

# Print markdown / text docs
for p in files:
    if p.endswith((".md", ".txt")):
        print(f"\n=== {p} ===")
        with open(p, "r", encoding="utf-8", errors="ignore") as fh:
            print(fh.read())

# Inspect CSV / Parquet / Excel files
for p in files:
    if p.endswith(".csv"):
        df = pd.read_csv(p, low_memory=False)
    elif p.endswith(".parquet"):
        df = pd.read_parquet(p)
    elif p.endswith((".xlsx", ".xls")):
        xl = pd.ExcelFile(p)
        print(f"\n=== EXCEL: {p} | Sheets: {xl.sheet_names} ===")
        for s in xl.sheet_names:
            sdf = xl.parse(s)
            print(f"\n--- Sheet: {s} | shape={sdf.shape} ---")
            print(sdf.head(10).to_string())
        continue
    else:
        continue

    print(f"\n=== TABLE: {p} | shape={df.shape} ===")
    print("Columns & dtypes:\n", df.dtypes.to_string())
    print("\nNull counts:\n", df.isna().sum()[df.isna().sum() > 0].to_string())
    print("\nExact duplicate rows:", df.duplicated().sum())
    print("\nSample 3 rows:\n", df.head(3).to_string())

    # Quick probes for M1 planted issues
    for col in df.columns:
        cl = col.lower()
        if any(k in cl for k in ["city", "status", "group", "variant", "type", "channel"]):
            print(f"\nValue counts [{col}]:\n", df[col].value_counts(dropna=False).head(20).to_string())
        if any(k in cl for k in ["time", "date", "ts", "created", "placed"]):
            print(f"\nSample timestamps [{col}]:", df[col].dropna().astype(str).head(8).tolist())
        if any(k in cl for k in ["gmv", "amount", "price", "rev", "refund", "total"]):
            if pd.api.types.is_numeric_dtype(df[col]):
                neg = (df[col] < 0).sum()
                print(f"Numeric [{col}]: min={df[col].min()}, max={df[col].max()}, negatives={neg}")
        if "id" in cl and df[col].nunique() < len(df):
            if cl in ("order_id", "customer_id", "user_id", "store_id"):
                print(f"Unique [{col}]: {df[col].nunique()} / {len(df)} rows")