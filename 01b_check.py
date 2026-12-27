import json, pandas as pd

print("=== cost_sheet.json ===")
with open("data/cost_sheet.json") as f:
    print(json.dumps(json.load(f), indent=2))

print("\n=== stores.csv (night_enabled by city) ===")
stores = pd.read_csv("data/stores.csv")
print(stores.groupby(["city", "night_enabled"]).size())

orders = pd.read_csv("data/orders.csv", low_memory=False)
print("\n=== source_system vs ends with Z ===")
ends_z = orders["created_at"].astype(str).str.endswith("Z")
print(pd.crosstab(orders["source_system"], ends_z, margins=True))

print("\n=== is_test counts ===")
print(orders["is_test"].value_counts(dropna=False))

print("\n=== Duplicate check by (order_id, status) ===")
print("Exact full-row dupes:", orders.duplicated().sum())
print("Dupes on (order_id, status):", orders.duplicated(subset=["order_id", "status"]).sum())
print("Dupes on order_id alone:", orders.duplicated(subset=["order_id"]).sum())

print("\n=== Sample REFUNDED rows ===")
ref = orders[orders["status"] == "REFUNDED"].head(5)
print(ref[["order_id", "status", "gmv", "discount", "delivery_fee", "created_at", "is_test"]].to_string())
print("\nMatching DELIVERED rows for those same order_ids:")
print(orders[orders["order_id"].isin(ref["order_id"])][["order_id", "status", "gmv", "discount", "delivery_fee", "created_at"]].to_string())