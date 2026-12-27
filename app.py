import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

st.set_page_config(page_title="Zippto Night Owl Dashboard", layout="wide")

@st.cache_data
def load_data():
    return pd.read_csv("data/orders_dashboard.csv.gz")

df = load_data()

st.title("Zippto Night Owl: Unit Economics & Experiment Dashboard")
st.caption("Cleaned, delivered orders since launch (Weeks 9–16: 28 Sep – 22 Nov 2026, IST)")

# --- SIDEBAR FILTERS ---
st.sidebar.header("Filters")
cities = sorted(df["city"].unique())
sel_cities = st.sidebar.multiselect("City", cities, default=cities)

bands = [
    "00:00-04:00 (Night)",
    "04:00-10:00 (Morning)",
    "10:00-16:00 (Midday)",
    "16:00-20:00 (Evening)",
    "20:00-24:00 (Late Eve)",
]
sel_bands = st.sidebar.multiselect("Hour Band", bands, default=bands)

weeks = sorted(df["week_num"].unique())
sel_weeks = st.sidebar.multiselect("Week (Since Launch)", weeks, default=weeks)

groups = sorted(df["experiment_group"].dropna().unique())
sel_groups = st.sidebar.multiselect("Experiment Group", groups, default=groups)

f = df[
    df["city"].isin(sel_cities)
    & df["hour_band"].isin(sel_bands)
    & df["week_num"].isin(sel_weeks)
    & df["experiment_group"].isin(sel_groups)
].copy()

if f.empty:
    st.warning("No orders match your current filter selection.")
    st.stop()

# Fixed night store cost calculation (4 night stores per city, 7 nights per week, ₹2,300/store-night)
# Allocated proportionally if filtered to a single experiment group
group_share = (
    (0.502333 if "free_delivery" in sel_groups else 0.0)
    + (0.497667 if "control" in sel_groups else 0.0)
)
night_included = "00:00-04:00 (Night)" in sel_bands
fixed_night_cost = (
    len(sel_cities) * 4 * len(sel_weeks) * 7 * 2300.0 * group_share
    if night_included
    else 0.0
)

# --- TOP KPI ROW (6 REQUIRED METRICS) ---
total_orders = len(f)
total_gmv = f["gmv"].sum()
net_gmv = f["net_gmv"].sum()
aov = f["gmv"].mean()
cm_per_order = (f["var_margin"].sum() - fixed_night_cost) / total_orders
cust_counts = f.groupby("customer_id").size()
repeat_rate = (cust_counts >= 2).mean() * 100
on_time_pct = f["on_time"].mean() * 100

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Orders", f"{total_orders:,}")
c2.metric("Net GMV", f"₹{net_gmv/1e6:.2f}M")
c3.metric("AOV (GMV)", f"₹{aov:.2f}")
c4.metric("Margin / Order", f"₹{cm_per_order:.2f}")
c5.metric("Repeat Rate (2+)", f"{repeat_rate:.1f}%")
c6.metric("On-Time %", f"{on_time_pct:.1f}%")

st.divider()

# --- TABS ---
tab1, tab2, tab3 = st.tabs([
    "Unit Economics & City Drill-Down",
    "Hour Band & Weekly Trends",
    "Free Delivery Experiment & Novelty"
])

with tab1:
    st.subheader("Contribution Margin per Order by City")
    city_stats = []
    for city in sel_cities:
        cf = f[f["city"] == city]
        if cf.empty:
            continue
        c_fixed = (4 * len(sel_weeks) * 7 * 2300.0 * group_share) if night_included else 0.0
        city_stats.append({
            "City": city,
            "Orders": len(cf),
            "Net GMV (₹)": cf["net_gmv"].sum(),
            "AOV (₹)": cf["gmv"].mean(),
            "Var Margin/Order (₹)": cf["var_margin"].mean(),
            "CM/Order (₹)": (cf["var_margin"].sum() - c_fixed) / len(cf),
            "On-Time %": cf["on_time"].mean() * 100,
        })
    city_df = pd.DataFrame(city_stats).sort_values("CM/Order (₹)")

    col_a, col_b = st.columns([1.2, 1])
    with col_a:
        fig_city = px.bar(
            city_df, x="City", y="CM/Order (₹)", color="CM/Order (₹)",
            color_continuous_scale="RdYlGn", text_auto=".2f",
            title="Contribution Margin per Order by City (Filtered)"
        )
        st.plotly_chart(fig_city, use_container_width=True)
    with col_b:
        st.dataframe(city_df.style.format({
            "Orders": "{:,}", "Net GMV (₹)": "₹{:,.0f}", "AOV (₹)": "₹{:.2f}",
            "Var Margin/Order (₹)": "₹{:.2f}", "CM/Order (₹)": "₹{:.2f}", "On-Time %": "{:.1f}%"
        }), use_container_width=True, hide_index=True)

    # Drill-down: City -> Store
    st.subheader("Store-Level Drill-Down")
    drill_city = st.selectbox("Select a city to inspect individual stores:", sel_cities)
    sf = f[f["city"] == drill_city]
    store_df = sf.groupby("store_id").agg(
        Orders=("order_id", "count"),
        AOV=("gmv", "mean"),
        Var_Margin_Per_Order=("var_margin", "mean"),
        On_Time_Pct=("on_time", lambda s: s.mean() * 100),
    ).reset_index().sort_values("Orders", ascending=False)
    st.dataframe(store_df.style.format({
        "Orders": "{:,}", "AOV": "₹{:.2f}",
        "Var_Margin_Per_Order": "₹{:.2f}", "On_Time_Pct": "{:.1f}%"
    }), use_container_width=True, hide_index=True)

with tab2:
    st.subheader("Unit Economics by Hour Band")
    hb_rows = []
    for b in sel_bands:
        bf = f[f["hour_band"] == b]
        if bf.empty:
            continue
        b_fixed = fixed_night_cost if "Night" in b else 0.0
        hb_rows.append({
            "Hour Band": b,
            "Orders": len(bf),
            "AOV (₹)": bf["gmv"].mean(),
            "CM/Order (₹)": (bf["var_margin"].sum() - b_fixed) / len(bf),
            "On-Time %": bf["on_time"].mean() * 100,
        })
    hb_df = pd.DataFrame(hb_rows)
    fig_hb = px.bar(
        hb_df, x="Hour Band", y="CM/Order (₹)", color="CM/Order (₹)",
        color_continuous_scale="RdYlGn", text_auto=".2f",
        title="Contribution Margin per Order by Hour Band"
    )
    st.plotly_chart(fig_hb, use_container_width=True)

    wk_orders = f.groupby(["week_num", "is_night"]).size().reset_index(name="Orders")
    wk_orders["Period"] = np.where(wk_orders["is_night"], "Night", "Day")
    fig_wk = px.line(
        wk_orders, x="week_num", y="Orders", color="Period", markers=True,
        title="Weekly Order Volume (Weeks 9–16)"
    )
    st.plotly_chart(fig_wk, use_container_width=True)

with tab3:
    st.subheader("Free Delivery vs. Control — Weekly Novelty Effect (Night Orders)")
    night_f = df[df["is_night"] & df["city"].isin(sel_cities) & df["week_num"].isin(sel_weeks)]
    wk_exp = night_f.groupby(["week_num", "experiment_group"]).size().unstack(fill_value=0)
    if "free_delivery" in wk_exp.columns and "control" in wk_exp.columns:
        wk_exp["Free Delivery / User"] = wk_exp["free_delivery"] / 21098
        wk_exp["Control / User"] = wk_exp["control"] / 20902
        wk_exp["Lift %"] = (
            (wk_exp["Free Delivery / User"] - wk_exp["Control / User"])
            / wk_exp["Control / User"] * 100
        )
        wk_plot = wk_exp.reset_index()
        fig_nov = px.line(
            wk_plot, x="week_num", y="Lift %", markers=True,
            title="Weekly Night Order Lift % (Free Delivery vs Control) — Fades from +36.6% to 0%"
        )
        fig_nov.add_hline(y=0, line_dash="dash", line_color="gray")
        st.plotly_chart(fig_nov, use_container_width=True)
        st.dataframe(wk_plot[["week_num", "free_delivery", "control", "Lift %"]].style.format({
            "free_delivery": "{:,}", "control": "{:,}", "Lift %": "{:+.2f}%"
        }), use_container_width=True, hide_index=True)
    else:
        st.info("Select both experiment groups to view the Free Delivery vs. Control lift.")