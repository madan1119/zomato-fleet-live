import streamlit as st
import pandas as pd
from supabase import create_client
from datetime import date, timedelta

st.set_page_config(page_title="Zomato Fleet", page_icon="🛵", layout="wide")
supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
ADMIN_PIN = str(st.secrets.get("ADMIN_PIN", "9999"))

if "role" not in st.session_state:
    st.session_state.update({"role": None, "uid": None, "uname": None})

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
        rid = st.text_input("Enter FE ID (e.g., R01)").strip().upper()
        rpin = st.text_input("4-Digit PIN", type="password").strip()
        if st.button("View My Data"):
            res = supabase.table("riders").select("*").eq("rider_id", rid).eq("pin", rpin).execute()
            if res.data:
                st.session_state.update({"role": "rider", "uid": res.data[0]["rider_id"], "uname": res.data[0]["name"]})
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
            if col not in ml.columns: ml[col] = 0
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
        st.dataframe(ml[["log_date", "login_hours", "Total", "single_orders", "batch_orders", "denied_orders", "r_single_rate", "r_batch_rate", "Day Earning (₹)"]].rename(columns={"log_date": "Date", "login_hours": "Hrs", "single_orders": "Main", "batch_orders": "Batch", "denied_orders": "Denied", "r_single_rate": "MainRate", "r_batch_rate": "BatchRate"}), use_container_width=True, hide_index=True)
    if not ma.empty:
        st.subheader("Advances & Deductions")
        st.dataframe(ma[["adv_date", "amount", "note"]], use_container_width=True, hide_index=True)

elif st.session_state.role == "admin":
    t1, t2, t3, t4, t5 = st.tabs(["📊 Summary & Profit", "📤 Daily Entry", "💸 Advances", "🛠️ Fix / Delete", "👥 Riders & Rates"])
    with t1:
        if not logs.empty:
            filt = st.radio("Filter", ["All Time", "Today", "Last 7 Days"], horizontal=True)
            fl = logs[logs["log_date"] == str(date.today())].copy() if filt == "Today" else (logs[logs["log_date"] >= str(date.today() - timedelta(days=7))].copy() if filt == "Last 7 Days" else logs.copy())
            fa = advs[advs["adv_date"] == str(date.today())].copy() if (filt == "Today" and not advs.empty) else (advs[advs["adv_date"] >= str(date.today() - timedelta(days=7))].copy() if (filt == "Last 7 Days" and not advs.empty) else advs.copy())
            if not fl.empty:
                for col in ["total_orders", "denied_orders"]:
                    if col not in fl.columns: fl[col] = 0
                fl["Total_Ord"] = fl["total_orders"].where(fl["total_orders"] > 0, fl["single_orders"] + fl["batch_orders"])
                fl["Zomato_Rev"] = fl["Total_Ord"] * (fl["z_single_rate"].fillna(60.0) + fl["daily_bonus"].fillna(0))
                fl["Rider_Pay"] = (fl["single_orders"] * fl["r_single_rate"]) + (fl["batch_orders"] * fl["r_batch_rate"])
                fl["My_Profit"] = fl["Zomato_Rev"] - fl["Rider_Pay"]
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Total Orders", int(fl["Total_Ord"].sum()))
                c2.metric("Main Orders", int(fl["single_orders"].sum()))
                c3.metric("Batch Orders", int(fl["batch_orders"].sum()))
                c4.metric("Denied Orders", int(fl["denied_orders"].fillna(0).sum()))
                p1, p2, p3 = st.columns(3)
                p1.metric("Zomato Payout (₹60+Inc)", f"₹{float(fl['Zomato_Rev'].sum()):,.0f}")
                p2.metric("Rider Salary", f"₹{float(fl['Rider_Pay'].sum()):,.0f}")
                p3.metric("Your Net Profit", f"₹{float(fl['My_Profit'].sum()):,.0f}")
                s = fl.groupby("rider_id").agg(Hrs=("login_hours", "sum"), Total=("Total_Ord", "sum"), Main=("single_orders", "sum"), Batch=("batch_orders", "sum"), Denied=("denied_orders", "sum"), Zomato=("Zomato_Rev", "sum"), Rider_Pay=("Rider_Pay", "sum"), Profit=("My_Profit", "sum")).reset_index()
                s = pd.merge(riders[["rider_id", "name", "main_rate"]].rename(columns={"rider_id": "FE_ID", "name": "Name", "main_rate": "Rate"}), s, left_on="FE_ID", right_on="rider_id", how="left").drop(columns=["rider_id"]).fillna(0)
                if not fa.empty:
                    s = pd.merge(s, fa.groupby("rider_id")["amount"].sum().reset_index().rename(columns={"rider_id": "FE_ID", "amount": "Advances"}), on="FE_ID", how="left").fillna(0)
                else:
                    s["Advances"] = 0.0
                s["Net_Payable"] = s["Rider_Pay"] - s["Advances"]
                st.dataframe(s, use_container_width=True, hide_index=True)
            else:
                st.info("No entries for this filter.")
        else:
            st.info("Add entries in Daily Entry tab.")
    with t2:
        d_in = st.date_input("Date", value=date.today())
        mr = st.selectbox("Select Rider (FE ID - Name)", riders["rider_id"] + " - " + riders["name"])
        sel_id = mr.split(" - ")[0]
        def_rate = float(riders[riders["rider_id"] == sel_id].iloc[0].get("main_rate", 45.0) or 45.0)
        with st.form("man"):
            z1, z2 = st.columns(2)
            zb = z1.number_input("Zomato Pay / Order (₹)", 0.0, 500.0, 60.0, 1.0)
            zi = z2.number_input("Incentive / Order (₹ e.g. 0, 5, 15)", 0.0, 500.0, 0.0, 1.0)
            c1, c2, c3 = st.columns(3)
            mh = c1.number_input("Login Hrs (e.g. 10.67)", 0.0, 24.0, 10.0, 0.01, format="%.2f")
            mtot = c2.number_input("Total Orders", 0, 200, 20, 1)
            mden = c3.number_input("Denied Orders", 0, 100, 0, 1)
            c4, c5, c6, c7 = st.columns(4)
            ms = c4.number_input("Main Orders", 0, 200, 15, 1)
            mb = c5.number_input("Batch Orders", 0, 200, 5, 1)
            rs = c6.number_input("Rider Main Rate (₹)", 0.0, 500.0, def_rate, 1.0)
            rb = c7.number_input("Batch Rate (₹ Default 25)", 0.0, 500.0, 25.0, 1.0)
            ftot = mtot if mtot > 0 else (ms + mb)
            zday, rday = ftot * (zb + zi), (ms * rs) + (mb * rb)
            st.info(f"Zomato Pays: **₹{zday:,.2f}** | Rider Earns: **₹{rday:,.2f}** | Your Profit: **₹{zday - rday:,.2f}**")
            if st.form_submit_button("Save Daily Entry"):
                supabase.table("daily_logs").insert({"log_date": str(d_in), "rider_id": sel_id, "login_hours": mh, "total_orders": ftot, "single_orders": ms, "batch_orders": mb, "denied_orders": mden, "z_single_rate": zb, "z_batch_rate": zb, "r_single_rate": rs, "r_batch_rate": rb, "daily_bonus": zi}).execute()
                st.success(f"Saved! Profit: ₹{zday - rday:,.2f}")
                st.rerun()
    with t3:
        with st.form("adv"):
            ad_d = st.date_input("Date", value=date.today())
            ad_r = st.selectbox("Rider", riders["rider_id"] + " - " + riders["name"])
            ad_a = st.number_input("Amount (₹)", 1.0, 50000.0, 200.0)
            ad_n = st.text_input("Reason", "Petrol Cash")
            if st.form_submit_button("Save Deduction"):
                supabase.table("advances").insert({"adv_date": str(ad_d), "rider_id": ad_r.split(" - ")[0], "amount": ad_a, "note": ad_n}).execute()
                st.success("Saved!")
                st.rerun()
    with t4:
        st.subheader("Delete Wrong Daily Entry")
        if not logs.empty:
            st.dataframe(logs[["id", "log_date", "rider_id", "login_hours", "total_orders", "single_orders", "batch_orders", "denied_orders", "r_single_rate", "daily_bonus"]], use_container_width=True, hide_index=True)
            did = st.number_input("Entry ID to Delete", min_value=1, step=1)
            if st.button("Delete Daily Entry"):
                supabase.table("daily_logs").delete().eq("id", int(did)).execute()
                st.success("Deleted!")
                st.rerun()
