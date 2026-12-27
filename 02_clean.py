import pandas as pd
import numpy as np

print("Loading raw orders...")
raw = pd.read_csv("data/orders.csv", low_memory=False)
n_raw = len(raw)

# 1. Count raw UTC rows (Q11)
is_utc = raw["created_at"].astype(str).str.endswith("Z")
n_utc_raw = int(is_utc.sum())

# 2. Standardize city spellings
city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
raw_city_clean = raw["city"].astype(str).str.strip().str.lower().map(city_map)
n_city_fixed = int((raw["city"] != raw_city_clean).sum())
raw["city"] = raw_city_clean

# 3. Convert timestamps to IST (naive datetime representing IST)
ts_utc = pd.to_datetime(raw.loc[is_utc, "created_at"], utc=True)
ts_utc_to_ist = ts_utc.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
ts_ist = pd.to_datetime(raw.loc[~is_utc, "created_at"])

raw["created_at_ist"] = pd.NaT
raw.loc[is_utc, "created_at_ist"] = ts_utc_to_ist
raw.loc[~is_utc, "created_at_ist"] = ts_ist

# 4. Remove duplicate order_id rows (Q10)
n_before_dedup = len(raw)
df = raw.drop_duplicates(subset=["order_id"], keep="first").copy()
n_dupes_removed = n_before_dedup - len(df)

# 5. Remove test orders
n_before_test = len(df)
df = df[~df["is_test"]].copy()
n_test_removed = n_before_test - len(df)

# 6. Separate REFUNDED, CANCELLED, and DELIVERED rows
refunds = df[df["status"] == "REFUNDED"].copy()
cancelled = df[df["status"] == "CANCELLED"].copy()
delivered = df[df["status"] == "DELIVERED"].copy()

# Link refunds back to their original order_id (strip '-R')
refunds["orig_order_id"] = refunds["order_id"].str.replace("-R$", "", regex=True)
refunds["refund_gmv"] = refunds["gmv"].abs()
refund_agg = refunds.groupby("orig_order_id", as_index=False)["refund_gmv"].sum()

delivered = delivered.merge(
    refund_agg, left_on="order_id", right_on="orig_order_id", how="left"
)
delivered["refund_gmv"] = delivered["refund_gmv"].fillna(0.0)
delivered.drop(columns=["orig_order_id"], inplace=True)

# 7. Add time & SLA helper columns
launch_dt = pd.Timestamp("2026-09-28 00:00:00")
start_dt = pd.Timestamp("2026-08-03 00:00:00")

delivered["order_date"] = delivered["created_at_ist"].dt.date
delivered["hour"] = delivered["created_at_ist"].dt.hour
delivered["is_night"] = delivered["hour"].between(0, 3)  # 00:00 to 03:59:59 IST
delivered["period"] = np.where(delivered["is_night"], "Night", "Day")
delivered["since_launch"] = delivered["created_at_ist"] >= launch_dt
delivered["week_num"] = ((delivered["created_at_ist"] - start_dt).dt.days // 7) + 1
delivered["on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]

# 8. Save cleaned dataset
delivered.to_csv("data/orders_clean.csv", index=False)

print("\n=== M1 DATA QUALITY LOG ===")
print(f"Raw rows:                  {n_raw:,}")
print(f"Raw UTC rows (Q11):        {n_utc_raw:,}")
print(f"City spellings fixed:      {n_city_fixed:,}")
print(f"Duplicate rows removed:    {n_dupes_removed:,}  (Q10)")
print(f"Test orders removed:       {n_test_removed:,}")
print(f"Cancelled orders excluded: {len(cancelled):,}")
print(f"Refund rows linked:        {len(refunds):,}")
print(f"Final clean DELIVERED:     {len(delivered):,}  (Q1)")
print(f"\nDate range (IST): {delivered['created_at_ist'].min()}  to  {delivered['created_at_ist'].max()}")
print(f"Weeks present:    {sorted(delivered['week_num'].unique().tolist())}")
print("Saved -> data/orders_clean.csv")