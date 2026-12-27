import sys; sys.stdout.reconfigure(encoding="utf-8")
import json, math
import pandas as pd
import numpy as np

# Load cleaned data & reference tables
df = pd.read_csv("data/orders_clean.csv", parse_dates=["created_at_ist"])
rider_cost = pd.read_csv("data/cost_rider_by_hour.csv")
stores = pd.read_csv("data/stores.csv")
exp = pd.read_csv("data/experiment_assignment.csv")
with open("data/cost_sheet.json") as f:
    costs = json.load(f)

GM_RATE = costs["gross_margin_on_goods"]          # 0.22
PKG_COST = costs["packaging_cost_per_order"]      # 7.0
STORE_NIGHT_COST = costs["night_store_cost_per_store_per_night_inr"]  # 2300.0

# Merge rider cost & experiment group
df = df.merge(rider_cost, on="hour", how="left")
df = df.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")

# Unit economics per order (before fixed night store cost)
df["net_revenue"] = GM_RATE * (df["gmv"] - df["discount"]) + df["delivery_fee"]
df["var_margin"] = df["net_revenue"] - df["rider_cost_per_order"] - PKG_COST
df["net_gmv"] = df["gmv"] - df["refund_gmv"]

# Filter: Since launch (Week 9-16: 2026-09-28 to 2026-11-22 = 56 nights)
sl = df[df["since_launch"]].copy()
n_nights = (sl["created_at_ist"].dt.date.max() - pd.Timestamp("2026-09-28").date()).days + 1
night_stores = stores[stores["night_enabled"]]
n_night_stores_total = len(night_stores)
total_night_store_cost = n_night_stores_total * n_nights * STORE_NIGHT_COST

# Helper: two-sample Welch z/t p-value & 95% CI (no scipy needed)
def two_sample_test(a, b):
    na, nb = len(a), len(b)
    ma, mb = np.mean(a), np.mean(b)
    va, vb = np.var(a, ddof=1), np.var(b, ddof=1)
    diff = ma - mb
    se = math.sqrt(va / na + vb / nb)
    z = diff / se if se > 0 else 0.0
    p = math.erfc(abs(z) / math.sqrt(2))
    ci_low, ci_high = diff - 1.96 * se, diff + 1.96 * se
    lift = (diff / mb * 100) if mb != 0 else 0.0
    return ma, mb, diff, lift, ci_low, ci_high, p

print("==========================================")
print("         THE 12 BUSINESS QUESTIONS        ")
print("==========================================")

# Q1
print(f"Q1. Delivered orders (all 16 weeks): {len(df):,}")

# Q2
q2 = sl.groupby("city")["net_gmv"].sum().sort_values(ascending=False)
print("\nQ2. Net GMV by city since launch (ranked):")
for i, (city, val) in enumerate(q2.items(), 1):
    print(f"    {i}. {city}: ₹{val:,.2f}")

# Q3
night_sl = sl[sl["is_night"]]
day_sl = sl[~sl["is_night"]]
q3 = len(night_sl) / len(sl) * 100
print(f"\nQ3. Night order share since launch: {q3:.2f}% ({len(night_sl):,} / {len(sl):,})")

# Q4
print(f"\nQ4. AOV (GMV) since launch:")
print(f"    Night: ₹{night_sl['gmv'].mean():.2f}")
print(f"    Day:   ₹{day_sl['gmv'].mean():.2f}")

# Q5
print(f"\nQ5. On-time % since launch:")
print(f"    Night: {night_sl['on_time'].mean()*100:.2f}%")
print(f"    Day:   {day_sl['on_time'].mean()*100:.2f}%")

# Q6
cm_day = day_sl["var_margin"].mean()
cm_night = (night_sl["var_margin"].sum() - total_night_store_cost) / len(night_sl)
print(f"\nQ6. Contribution margin per order since launch ({n_nights} nights, {n_night_stores_total} night stores):")
print(f"    Night: ₹{cm_night:.2f}  (Variable margin/order: ₹{night_sl['var_margin'].mean():.2f}, Fixed store cost/order: -₹{total_night_store_cost/len(night_sl):.2f})")
print(f"    Day:   ₹{cm_day:.2f}")

# Q7 & M2: Unit economics by city (Night vs Day)
print("\nQ7 & M2. Contribution margin per order by City (Since launch):")
city_rows = []
for city in sorted(sl["city"].unique()):
    c_night = night_sl[night_sl["city"] == city]
    c_day = day_sl[day_sl["city"] == city]
    c_stores = len(night_stores[night_stores["city"] == city])
    c_store_cost = c_stores * n_nights * STORE_NIGHT_COST
    c_cm_night = (c_night["var_margin"].sum() - c_store_cost) / len(c_night)
    c_cm_day = c_day["var_margin"].mean()
    city_rows.append((city, len(c_night), c_cm_night, c_cm_day))
city_rows.sort(key=lambda x: x[2])
for city, cnt, cmn, cmd in city_rows:
    print(f"    {city:10s} | Night orders: {cnt:6,} | Night CM/order: ₹{cmn:7.2f} | Day CM/order: ₹{cmd:6.2f}")
print(f"--> Q7 Most negative city: {city_rows[0][0]} (₹{city_rows[0][2]:.2f}/order)")

# Q8
cust_night_cnt = night_sl.groupby("customer_id").size()
q8 = (cust_night_cnt >= 2).mean() * 100
print(f"\nQ8. Night repeat rate (2+ night orders): {q8:.2f}% ({(cust_night_cnt>=2).sum():,} / {len(cust_night_cnt):,} customers)")

# Q9
ref_night = night_sl["refund_gmv"].sum() / night_sl["gmv"].sum() * 100
ref_day = day_sl["refund_gmv"].sum() / day_sl["gmv"].sum() * 100
print(f"\nQ9. Refund rate (refunded GMV % of GMV) since launch:")
print(f"    Night: {ref_night:.2f}%")
print(f"    Day:   {ref_day:.2f}%")

print("\nQ10. Duplicate order rows removed: 3,702 (from 02_clean.py)")
print("Q11. Raw rows with UTC timestamps: 102,224 (from 02_clean.py)")

# Q12 & M4: Experiment Readout
print("\n==========================================")
print("      Q12 & M4: EXPERIMENT READOUT        ")
print("==========================================")
n_treat = (exp["experiment_group"] == "free_delivery").sum()
n_ctrl = (exp["experiment_group"] == "control").sum()
n_tot = len(exp)
# SRM check (50/50 split)
z_srm = (n_treat - n_tot / 2) / math.sqrt(n_tot * 0.25)
p_srm = math.erfc(abs(z_srm) / math.sqrt(2))
print(f"Randomization (SRM): free_delivery={n_treat:,} ({n_treat/n_tot*100:.2f}%), control={n_ctrl:,} ({n_ctrl/n_tot*100:.2f}%), p={p_srm:.4f}")

# User-level night metrics (all 42,000 assigned users)
user_night = night_sl.groupby("customer_id").agg(
    night_orders=("order_id", "count"),
    night_gmv=("gmv", "sum"),
    night_var_margin=("var_margin", "sum")
).reset_index()
u = exp.merge(user_night, on="customer_id", how="left").fillna(0)
u["converted"] = (u["night_orders"] > 0).astype(int)

t_u = u[u["experiment_group"] == "free_delivery"]
c_u = u[u["experiment_group"] == "control"]

for label, col in [
    ("Conversion (any night order)", "converted"),
    ("Frequency (night orders/user) [Q12]", "night_orders"),
    ("Variable Margin / assigned user (₹)", "night_var_margin"),
]:
    mt, mc, diff, lift, lo, hi, p = two_sample_test(t_u[col].values, c_u[col].values)
    print(f"{label:36s} | Free: {mt:.4f} | Ctrl: {mc:.4f} | Lift: {lift:+.2f}% | 95% CI: [{lo:+.4f}, {hi:+.4f}] | p={p:.2e}")

# Order-level AOV & Variable Margin
t_o = night_sl[night_sl["experiment_group"] == "free_delivery"]
c_o = night_sl[night_sl["experiment_group"] == "control"]
for label, col in [
    ("Night AOV (₹/order)", "gmv"),
    ("Night Var Margin (₹/order)", "var_margin"),
]:
    mt, mc, diff, lift, lo, hi, p = two_sample_test(t_o[col].values, c_o[col].values)
    print(f"{label:36s} | Free: {mt:.2f} | Ctrl: {mc:.2f} | Lift: {lift:+.2f}% | 95% CI: [{lo:+.2f}, {hi:+.2f}] | p={p:.2e}")

# Weekly Novelty Effect (Weeks 9-16)
print("\nWeekly Novelty Check (Night orders per assigned user):")
wk = night_sl.groupby(["week_num", "experiment_group"]).size().unstack(fill_value=0)
wk["free_per_user"] = wk["free_delivery"] / n_treat
wk["ctrl_per_user"] = wk["control"] / n_ctrl
wk["lift_pct"] = (wk["free_per_user"] - wk["ctrl_per_user"]) / wk["ctrl_per_user"] * 100
for w, r in wk.iterrows():
    print(f"    Week {w:2d} | Free: {r['free_per_user']:.4f} | Ctrl: {r['ctrl_per_user']:.4f} | Lift: {r['lift_pct']:+.2f}%")

# M2: Hour band unit economics
print("\n==========================================")
print("   M2: UNIT ECONOMICS BY HOUR BAND        ")
print("==========================================")
def hour_band(h):
    if 0 <= h < 4: return "00:00-04:00 (Night)"
    if 4 <= h < 10: return "04:00-10:00 (Morning)"
    if 10 <= h < 16: return "10:00-16:00 (Midday)"
    if 16 <= h < 20: return "16:00-20:00 (Evening)"
    return "20:00-24:00 (Late Eve)"
sl["hour_band"] = sl["hour"].apply(hour_band)
for hb, g in sl.groupby("hour_band"):
    fixed = total_night_store_cost if "Night" in hb else 0.0
    cm = (g["var_margin"].sum() - fixed) / len(g)
    print(f"    {hb:22s} | Orders: {len(g):7,} | AOV: ₹{g['gmv'].mean():6.2f} | CM/order: ₹{cm:7.2f}")

# BONUS: Do night users order more during the day too? (Diff-in-Diff)
print("\n==========================================")
print("   BONUS: DO NIGHT USERS ORDER MORE DAY?  ")
print("==========================================")
night_users = set(night_sl["customer_id"].unique())
day_all = df[~df["is_night"]].copy()
day_all["is_night_user"] = day_all["customer_id"].isin(night_users)
pre = day_all[~day_all["since_launch"]].groupby("customer_id").size()
post = day_all[day_all["since_launch"]].groupby("customer_id").size()

cust = pd.DataFrame({"customer_id": exp["customer_id"]})
cust["is_night_user"] = cust["customer_id"].isin(night_users)
cust["pre_day"]