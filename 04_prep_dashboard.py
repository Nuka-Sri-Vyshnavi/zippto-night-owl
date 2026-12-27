import sys; sys.stdout.reconfigure(encoding="utf-8")
import math
import pandas as pd
import numpy as np

df = pd.read_csv("data/orders_clean.csv", parse_dates=["created_at_ist"])
rider_cost = pd.read_csv("data/cost_rider_by_hour.csv")
exp = pd.read_csv("data/experiment_assignment.csv")

df = df.merge(rider_cost, on="hour", how="left")
df = df.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
df["net_revenue"] = 0.22 * (df["gmv"] - df["discount"]) + df["delivery_fee"]
df["var_margin"] = df["net_revenue"] - df["rider_cost_per_order"] - 7.0
df["net_gmv"] = df["gmv"] - df["refund_gmv"]

def hour_band(h):
    if 0 <= h < 4: return "00:00-04:00 (Night)"
    if 4 <= h < 10: return "04:00-10:00 (Morning)"
    if 10 <= h < 16: return "10:00-16:00 (Midday)"
    if 16 <= h < 20: return "16:00-20:00 (Evening)"
    return "20:00-24:00 (Late Eve)"

df["hour_band"] = df["hour"].apply(hour_band)

# Save compact since-launch dataset for Streamlit (~5 MB)
cols = [
    "order_id", "customer_id", "store_id", "city", "week_num", "hour", "hour_band",
    "is_night", "experiment_group", "gmv", "refund_gmv", "net_gmv",
    "discount", "delivery_fee", "net_revenue", "rider_cost_per_order",
    "var_margin", "on_time"
]
df[df["since_launch"]][cols].to_csv("data/orders_dashboard.csv.gz", index=False, compression="gzip")
print("Saved -> data/orders_dashboard.csv.gz")

# Bonus: Do night users order more during the day too? (Diff-in-Diff)
night_users = set(df[df["since_launch"] & df["is_night"]]["customer_id"].unique())
day_all = df[~df["is_night"]]
pre = day_all[~day_all["since_launch"]].groupby("customer_id").size()
post = day_all[day_all["since_launch"]].groupby("customer_id").size()

cust = pd.DataFrame({"customer_id": exp["customer_id"]})
cust["is_night_user"] = cust["customer_id"].isin(night_users)
cust["pre_day"] = cust["customer_id"].map(pre).fillna(0)
cust["post_day"] = cust["customer_id"].map(post).fillna(0)
cust["change"] = cust["post_day"] - cust["pre_day"]

nu = cust[cust["is_night_user"]]
non_nu = cust[~cust["is_night_user"]]
diff = nu["change"].mean() - non_nu["change"].mean()
se = math.sqrt(nu["change"].var(ddof=1)/len(nu) + non_nu["change"].var(ddof=1)/len(non_nu))
p = math.erfc(abs(diff / se) / math.sqrt(2))
print("\n=== BONUS: DO NIGHT USERS ORDER MORE DURING THE DAY? ===")
print(f"Night users ({len(nu):,}):     Pre={nu['pre_day'].mean():.2f} -> Post={nu['post_day'].mean():.2f} (Change: {nu['change'].mean():+.2f})")
print(f"Non-night users ({len(non_nu):,}): Pre={non_nu['pre_day'].mean():.2f} -> Post={non_nu['post_day'].mean():.2f} (Change: {non_nu['change'].mean():+.2f})")
print(f"Diff-in-Diff lift: {diff:+.2f} day orders/user (95% CI: [{diff-1.96*se:+.2f}, {diff+1.96*se:+.2f}], p={p:.2e})")