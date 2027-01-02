import streamlit as st
import pandas as pd
from supabase import create_client
from datetime import date, timedelta

st.set_page_config(page_title="Zomato Fleet", page_icon="🛵", layout="wide")
supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
ADMIN_PIN = str(st.secrets.get("ADMIN_PIN", "9999"))

if "role" not in st.session_state:
    st.session_state.role = None
    st.session_state.uid = None
    st.session_state.uname = None

st.title("🛵 Zomato Fleet & Payout Manager")

if st.session_state.role is None:
    mode = st.radio("Login As", ["Rider", "Owner (Admin)"], horizontal=True)
    if mode == "Owner (Admin)":
        pin = st.text_input("Owner PIN", type="password")
        if st.button("Login"):
            if pin == ADMIN_PIN:
                st.session_state.role = "admin"
                st.rerun()
            else:
                st.error("Wrong PIN")
    else:
        rid = st.text_input("Enter FE ID (e.g., R01 or FE123)").strip().upper()
        rpin = st.text_input("4-Digit PIN", type="password").strip()
        if st.button("View My Data"):
            res = supabase.table("riders").select("*").eq("rider_id", rid).eq("pin", rpin).execute()
            if res.data:
                st.session_state.role = "rider"
                st.session_state.uid = res.data[0]["rider_id"]
                st.session_state.uname = res.data[0]["name"]
                st.rerun()
            else:
                st.error("Invalid FE ID or PIN")
    st.stop()

if st.sidebar.button("Logout"):
    st.session_state.role = None
    st.rerun()

riders = pd.DataFrame(supabase.table("riders").select("*").order("rider_id").execute().data or [])
logs = pd.DataFrame(supabase.table("daily_logs").select("*").order("log_date", desc=True).execute().data or [])
advs = pd.DataFrame(supabase.table("advances").select("*").order("adv_date", desc=True).execute().data or [])

if not riders.empty and "main_rate" not in riders.columns:
    riders["main_rate"] = 45.0

if st.session_state.role == "rider":
    uid = st.session_state.uid
    st.header(f"👋 {st.session_state.uname} (FE ID: {uid})")
    ml = logs[logs["rider_id"] == uid].copy() if not logs.empty else pd.DataFrame()
    ma = advs[advs["rider_id"] == uid].copy() if not advs.empty else pd.DataFrame()
    if not ml.empty:
        for col in ["total_orders", "denied_orders"]:
            if col not in ml.columns:
                ml[col] = 0
        ml["Day Earning (₹)"] = (ml["single_orders"] * ml["r_single_rate"]) + (ml["batch_orders"] * ml["r_batch_rate"])
        tot_o = int(ml["total_orders"].where(ml["total_orders"] > 0, ml["single_orders"] + ml["batch_orders"]).sum())
        tot_h = round(float(ml["login_hours"].sum()), 2)
        tot_den = int(ml["denied_orders"].fillna(0).sum())
        gross = float(ml["Day Earning (₹)"].sum())
    else:
        tot_o, tot_h, tot_den, gross = 0, 0.0, 0, 0.0
    ded = float(ma["amount"].sum()) if not ma.empty else 0.0
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Orders", tot_o)
    c2.metric("Login Hrs", f"{tot_h:.2f}h")
    c3.metric("Denied Orders", tot_den)
    c4.metric("Advances", f"₹{ded:,.0f}")
    c5.metric("Net Earning", f"₹{gross - ded:,.0f}")
    if not ml.empty:
        ml["Total"] = ml["total_orders"].where(ml["total_orders"] > 0, ml["single_orders"] + ml["batch_orders"])
        show = ml[["log_date", "login_hours", "Total", "single_orders", "batch_orders", "denied_orders", "r_single_rate", "r_batch_rate", "Day Earning (₹)"]].rename(columns={
            "log_date": "Date", "login_hours": "Login Hrs", "single_orders": "Main Orders", "batch_orders": "Batch Orders",
            "denied_orders": "Denied", "r_single_rate": "Main Rate", "r_batch_rate": "Batch Rate"
        })
        st.dataframe(show, use_container_width=True, hide_index=True)
    if not ma.empty:
        st.subheader("Advances & Deductions")
        st.dataframe(ma[["adv_date", "amount", "note"]], use_container_width=True, hide_index=True)

elif st.session_state.role == "admin":
    t1, t2, t3, t4, t5 = st.tabs(["📊 Summary & Profit", "📤 Daily Entry", "💸 Advances", "🛠️ Fix / Delete", "👥 Riders & Rates"])

    with t1:
        if not logs.empty:
            filt = st.radio("Filter Period", ["All Time", "Today", "Last 7 Days"], horizontal=True)
            f_logs = logs.copy()
            f_advs = advs.copy()
            today_str = str(date.today())
            week_str = str(date.today() - timedelta(days=7))
            if filt == "Today":
                f_logs = f_logs[f_logs["log_date"] == today_str]
                if not f_advs.empty:
                    f_advs = f_advs[f_advs["adv_date"] == today_str]
            elif filt == "Last 7 Days":
                f_logs = f_logs[f_logs["log_date"] >= week_str]
                if not f_advs.empty:
                    f_advs = f_advs[f_advs["adv_date"] >= week_str]

            if not f_logs.empty:
                for col in ["total_orders", "denied_orders"]:
                    if col not in f_logs.columns:
                        f_logs[col] = 0
                f_logs["Total_Ord"] = f_logs["total_orders"].where(f_logs["total_orders"] > 0, f_logs["single_orders"] + f_logs["batch_orders"])
                f_logs["Zomato_Rev"] = f_logs["Total_Ord"] * (f_logs["z_single_rate"].fillna(60.0) + f_logs["daily_bonus"].fillna(0))
                f_logs["Rider_Pay"] = (f_logs["single_orders"] * f_logs["r_single_rate"]) + (f_logs["batch_orders"] * f_logs["r_batch_rate"])
                f_logs["My_Profit"] = f_logs["Zomato_Rev"] - f_logs["Rider_Pay"]

                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Total Orders (All)", int(f_logs["Total_Ord"].sum()))
                c2.metric("Main Orders", int(f_logs["single_orders"].sum()))
                c3.metric("Batch Orders", int(f_logs["batch_orders"].sum()))
                c4.metric("Denied Orders", int(f_logs["denied_orders"].fillna(0).sum()))

                p1, p2, p3 = st.columns(3)
                p1.metric("Zomato Total Payout", f"₹{float(f_logs['Zomato_Rev'].sum()):,.0f}")
                p2.metric("Total Rider Salary", f"₹{float(f_logs['Rider_Pay'].sum()):,.0f}")
                p3.metric("Your Net Profit", f"₹{float(f_logs['My_Profit'].sum()):,.0f}")

                st.subheader("Everyone's Orders & Profit Breakdown")
                s = f_logs.groupby("rider_id").agg(
                    Hrs=("login_hours", "sum"),
                    Total=("Total_Ord", "sum"),
                    Main=("single_orders", "sum"),
                    Batch=("batch_orders", "sum"),
                    Denied=("denied_orders", "sum"),
                    Zomato=("Zomato_Rev", "sum"),
                    Rider_Pay=("Rider_Pay", "sum"),
                    Profit=("My_Profit", "sum")
                ).reset_index()
                s = pd.merge(riders[["rider_id", "name", "main_rate"]].rename(columns={"rider_id": "FE_ID", "name": "Name", "main_rate": "Rate"}), s, left_on="FE_ID", right_on="rider_id", how="left").drop(columns=["rider_id"]).fillna(0)
                if not f_advs.empty:
                    ad = f_advs.groupby("rider_id")["amount"].sum().reset_index().rename(columns={"rider_id": "FE_ID", "amount": "Advances"})
                    s = pd.merge(s, ad, on="FE_ID", how="left").fillna(0)
                else:
                    s["Advances"] = 0.0
                s["Net_Payable"] = s["Rider_Pay"] - s["Advances"]
                st.dataframe(s, use_container_width=True, hide_index=True)
            else:
                st.info("No entries for this period.")
        else:
            st.info("Add today's entries in the 'Daily Entry' tab.")

    with t2:
        st.subheader("Enter Rider Daily Work & Your Zomato Incentive")
        d_in = st.date_input("Date", value=date.today())
        mr = st.selectbox("Select Rider (FE ID - Name)", riders["rider_id"] + " - " + riders["name"])
        sel_id = mr.split(" - ")[0]
        rider_row = riders[riders["rider_id"] == sel_id].iloc[0]
        default_main_rate = float(rider_row.get("main_rate", 45.0) or 45.0)

        with st.form("man"):
            z1, z2 = st.columns(2)
            z_base = z1.number_input("Zomato Base Pay / Order (₹)", min_value=0.0, max_value=500.0, value=60.0, step=1.0)
            z_inc = z2.number_input("Today's Zomato Incentive / Order (₹ e.g. 0, 5, 15)", min_value=0.0, max_value=500.0, value=0.0, step=1.0)

            c1, c2, c3 = st.columns(3)
            mh = c1.number_input("Login Hours (e.g. 10.67)", min_value=0.0, max_value=24.0, value=10.0, step=0.01, format="%.2f")
            mtot = c2.number_input("Total Orders", min_value=0, max_value=200, value=20, step=1)
            mden = c3.number_input("Denied Orders", min_value=0, max_value=100, value=0, step=1)

            c4, c5, c6, c7 = st.columns(4)
            ms = c4.number_input("Main Orders", min_value=0, max_value=200, value=15, step=1)
            mb = c5.number_input("Batch Orders", min_value=0, max_value=200, value=5, step=1)
            rs = c6.number_input("Rider Main Rate (₹)", min_value=0.0, max_value=500.0, value=default_main_rate, step=1.0)
            rb = c7.number_input("Batch Rate (₹ Default 25)", min_value=0.0, max_value=500.0, value=25.0, step=1.0)

            final_tot = mtot if mtot > 0 else (ms + mb)
            zomato_day = final_tot * (z_base + z_inc)
            rider_day = (ms * rs) + (mb * rb)
            profit_day = zomato_day - rider_day

            st.info(f"Zomato Pays You: **₹{zomato_day:,.2f}** | Rider Earns: **₹{rider_day:,.2f}** | Your Profit: **₹{profit_day:,.2f}**")

            if st.form_submit_button("Save Daily Entry"):
                supabase.table("daily_logs").insert({
                    "log_date": str(d_in),
                    "rider_id": sel_id,
                    "login_hours": mh,
                    "total_orders": final_tot,
                    "single_orders": ms,
                    "batch_orders": mb,
