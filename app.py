import streamlit as st
import pandas as pd
from supabase import create_client
from datetime import date, timedelta

st.set_page_config(page_title="Zomato 3PL Fleet Pro", page_icon="🛵", layout="wide")
supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
ADMIN_PIN = str(st.secrets.get("ADMIN_PIN", "9999"))

st.markdown("<style>.stMetric{background:#f8f9fa;padding:12px;border-radius:10px;border-left:4px solid #e23744;}</style>", unsafe_allow_html=True)

if "role" not in st.session_state:
    st.session_state.update({"role": None, "uid": None, "uname": None})

st.title("🛵 Zomato 3PL Fleet Command Center")

if st.session_state.role is None:
    mode = st.radio("Select Portal", ["Rider Portal", "Owner (Admin)"], horizontal=True)
    if mode == "Owner (Admin)":
        pin = st.text_input("Owner PIN", type="password")
        if st.button("Unlock Dashboard", type="primary"):
            if pin == ADMIN_PIN:
                st.session_state.role = "admin"
                st.rerun()
            else:
                st.error("Wrong PIN")
    else:
        rid = st.text_input("Enter Your FE ID (e.g., R01)").strip().upper()
        rpin = st.text_input("4-Digit PIN", type="password").strip()
        if st.button("View My Work & Salary", type="primary"):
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
    st.header(f"👋 Welcome, {st.session_state.uname} ({uid})")
    ml = logs[logs["rider_id"] == uid].copy() if not logs.empty else pd.DataFrame()
    ma = advs[advs["rider_id"] == uid].copy() if not advs.empty else pd.DataFrame()
    if not ml.empty:
        for col in ["total_orders", "denied_orders", "rider_special_bonus"]:
            if col not in ml.columns: ml[col] = 0
        ml["Total"] = ml["total_orders"].where(ml["total_orders"] > 0, ml["single_orders"] + ml["batch_orders"])
        ml["Day Earning (₹)"] = (ml["single_orders"] * ml["r_single_rate"]) + (ml["batch_orders"] * ml["r_batch_rate"]) + (ml["Total"] * ml["rider_special_bonus"].fillna(0))
        tot_o = int(ml["Total"].sum())
        tot_h = round(float(ml["login_hours"].sum()), 2)
        tot_den = int(ml["denied_orders"].fillna(0).sum())
        gross = float(ml["Day Earning (₹)"].sum())
    else:
        tot_o, tot_h, tot_den, gross = 0, 0.0, 0, 0.0
    ded = float(ma["amount"].sum()) if not ma.empty else 0.0
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Orders", tot_o)
    c2.metric("Login Hours", f"{tot_h:.2f}h")
    c3.metric("Denied Orders", tot_den)
    c4.metric("Advances", f"₹{ded:,.0f}")
    c5.metric("Net Salary", f"₹{gross - ded:,.0f}")
    if not ml.empty:
        st.subheader("📅 Your Daily Work Log")
        st.dataframe(ml[["log_date", "login_hours", "Total", "single_orders", "batch_orders", "denied_orders", "Day Earning (₹)"]].rename(columns={"log_date": "Date", "login_hours": "Hours", "single_orders": "Main Orders", "batch_orders": "Batch Orders", "denied_orders": "Denied"}), use_container_width=True, hide_index=True)
    if not ma.empty:
        st.subheader("💸 Your Advances & Deductions")
        st.dataframe(ma[["adv_date", "amount", "note"]].rename(columns={"adv_date": "Date", "amount": "Amount (₹)", "note": "Reason"}), use_container_width=True, hide_index=True)

elif st.session_state.role == "admin":
    t1, t2, t3, t4, t5 = st.tabs(["📊 Owner Profit Pro", "📤 Daily Entry", "💸 Advances", "🛠️ Fix / Delete", "👥 50 Riders & Rates"])
    with t1:
        if not logs.empty:
            filt = st.radio("Period", ["All Time", "Today", "Last 7 Days", "This Month"], horizontal=True)
            td = date.today()
            if filt == "Today":
                fl = logs[logs["log_date"] == str(td)].copy()
                fa = advs[advs["adv_date"] == str(td)].copy() if not advs.empty else pd.DataFrame()
            elif filt == "Last 7 Days":
                fl = logs[logs["log_date"] >= str(td - timedelta(days=7))].copy()
                fa = advs[advs["adv_date"] >= str(td - timedelta(days=7))].copy() if not advs.empty else pd.DataFrame()
            elif filt == "This Month":
                fl = logs[logs["log_date"] >= str(td.replace(day=1))].copy()
                fa = advs[advs["adv_date"] >= str(td.replace(day=1))].copy() if not advs.empty else pd.DataFrame()
            else:
                fl, fa = logs.copy(), advs.copy()

            if not fl.empty:
                for col in ["total_orders", "denied_orders", "rider_special_bonus"]:
                    if col not in fl.columns: fl[col] = 0
                fl["Total_Ord"] = fl["total_orders"].where(fl["total_orders"] > 0, fl["single_orders"] + fl["batch_orders"])
                fl["Zomato_Rev"] = fl["Total_Ord"] * (fl["z_single_rate"].fillna(60.0) + fl["daily_bonus"].fillna(0))
                fl["Rider_Pay"] = (fl["single_orders"] * fl["r_single_rate"]) + (fl["batch_orders"] * fl["r_batch_rate"]) + (fl["Total_Ord"] * fl["rider_special_bonus"].fillna(0))
                fl["Net_Profit"] = fl["Zomato_Rev"] - fl["Rider_Pay"]

                z_tot, r_tot, p_tot = float(fl["Zomato_Rev"].sum()), float(fl["Rider_Pay"].sum()), float(fl["Net_Profit"].sum())
                margin = (p_tot / z_tot * 100) if z_tot > 0 else 0.0

                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Total Orders", int(fl["Total_Ord"].sum()))
                c2.metric("Main / Batch", f"{int(fl['single_orders'].sum())} / {int(fl['batch_orders'].sum())}")
                c3.metric("Denied Orders", int(fl["denied_orders"].fillna(0).sum()))
                c4.metric("Profit Margin", f"{margin:.1f}%")

                p1, p2, p3 = st.columns(3)
                p1.metric("Zomato Billing (₹60+Inc)", f"₹{z_tot:,.0f}")
                p2.metric("Total Rider Salary", f"₹{r_tot:,.0f}")
                p3.metric("👑 Your Net Profit", f"₹{p_tot:,.0f}")

                st.subheader("📈 Daily Profit vs. Rider Payout")
                chart_df = fl.groupby("log_date")[["Zomato_Rev", "Rider_Pay", "Net_Profit"]].sum()
                st.bar_chart(chart_df)

                st.subheader("📋 Rider-Wise Orders & Profit Sheet")
                s = fl.groupby("rider_id").agg(Hrs=("login_hours", "sum"), Total=("Total_Ord", "sum"), Main=("single_orders", "sum"), Batch=("batch_orders", "sum"), Denied=("denied_orders", "sum"), Zomato=("Zomato_Rev", "sum"), Rider_Pay=("Rider_Pay", "sum"), Profit=("Net_Profit", "sum")).reset_index()
                s = pd.merge(riders[["rider_id", "name", "main_rate"]].rename(columns={"rider_id": "FE_ID", "name": "Name", "main_rate": "MainRate"}), s, left_on="FE_ID", right_on="rider_id", how="left").drop(columns=["rider_id"]).fillna(0)
                if not fa.empty:
                    s = pd.merge(s, fa.groupby("rider_id")["amount"].sum().reset_index().rename(columns={"rider_id": "FE_ID", "amount": "Advances"}), on="FE_ID", how="left").fillna(0)
                else:
                    s["Advances"] = 0.0
                s["Net_Payable"] = s["Rider_Pay"] - s["Advances"]
                st.dataframe(s, use_container_width=True, hide_index=True)
            else:
                st.info("No records for selected period.")
        else:
            st.info("Add entries in the Daily Entry tab.")
    with t2:
        d_in = st.date_input("Date", value=date.today())
        mr = st.selectbox("Select Rider (FE ID - Name)", riders["rider_id"] + " - " + riders["name"])
        sel_id = mr.split(" - ")[0]
        def_rate = float(riders[riders["rider_id"] == sel_id].iloc[0].get("main_rate", 45.0) or 45.0)
        with st.form("man"):
            z1, z2, z3 = st.columns(3)
            zb = z1.number_input("Zomato Pay / Order (₹)", 0.0, 500.0, 60.0, 1.0)
            zi = z2.number_input("Zomato Incentive / Order (₹)", 0.0, 500.0, 0.0, 1.0)
            rsp = z3.number_input("🎉 Special Day Rider Extra / Order (₹)", 0.0, 500.0, 0.0, 5.0)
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
            zday = ftot * (zb + zi)
            rday = (ms * rs) + (mb * rb) + (ftot * rsp)
            st.info(f"Zomato Pays: **₹{zday:,.2f}** | Rider Earns: **₹{rday:,.2f}** | Your Profit: **₹{zday - rday:,.2f}**")
            if st.form_submit_button("Save Daily Entry", type="primary"):
