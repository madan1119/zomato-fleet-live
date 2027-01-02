import streamlit as st
import pandas as pd
from supabase import create_client
from datetime import date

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
        rid = st.text_input("Rider ID (e.g., R01)").strip().upper()
        rpin = st.text_input("4-Digit PIN", type="password").strip()
        if st.button("View My Data"):
            res = supabase.table("riders").select("*").eq("rider_id", rid).eq("pin", rpin).execute()
            if res.data:
                st.session_state.role = "rider"
                st.session_state.uid = res.data[0]["rider_id"]
                st.session_state.uname = res.data[0]["name"]
                st.rerun()
            else:
                st.error("Invalid ID or PIN")
    st.stop()

if st.sidebar.button("Logout"):
    st.session_state.role = None
    st.rerun()

riders = pd.DataFrame(supabase.table("riders").select("*").order("rider_id").execute().data or [])
logs = pd.DataFrame(supabase.table("daily_logs").select("*").order("log_date", desc=True).execute().data or [])
advs = pd.DataFrame(supabase.table("advances").select("*").order("adv_date", desc=True).execute().data or [])

if st.session_state.role == "rider":
    uid = st.session_state.uid
    st.header(f"👋 {st.session_state.uname} ({uid})")
    ml = logs[logs["rider_id"] == uid].copy() if not logs.empty else pd.DataFrame()
    ma = advs[advs["rider_id"] == uid].copy() if not advs.empty else pd.DataFrame()
    if not ml.empty:
        ml["Pay (₹)"] = (ml["single_orders"] * ml["r_single_rate"]) + (ml["batch_orders"] * ml["r_batch_rate"]) + ml["daily_bonus"]
        tot_o = int((ml["single_orders"] + ml["batch_orders"]).sum())
        tot_h = round(float(ml["login_hours"].sum()), 1)
        gross = float(ml["Pay (₹)"].sum())
    else:
        tot_o, tot_h, gross = 0, 0.0, 0.0
    ded = float(ma["amount"].sum()) if not ma.empty else 0.0
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Orders", tot_o)
    c2.metric("Login Hrs", f"{tot_h}h")
    c3.metric("Advances", f"₹{ded:,.0f}")
    c4.metric("Net Salary", f"₹{gross - ded:,.0f}")
    if not ml.empty:
        st.dataframe(ml[["log_date", "login_hours", "single_orders", "batch_orders", "r_single_rate", "r_batch_rate", "daily_bonus", "Pay (₹)"]], use_container_width=True, hide_index=True)
    if not ma.empty:
        st.subheader("Advances & Deductions")
        st.dataframe(ma[["adv_date", "amount", "note"]], use_container_width=True, hide_index=True)

elif st.session_state.role == "admin":
    t1, t2, t3, t4 = st.tabs(["📊 Summary", "📤 Daily Entry", "💸 Advances", "👥 Riders"])
    with t1:
        if not logs.empty:
            logs["Z_Bill"] = (logs["single_orders"] * logs["z_single_rate"]) + (logs["batch_orders"] * logs["z_batch_rate"])
            logs["R_Pay"] = (logs["single_orders"] * logs["r_single_rate"]) + (logs["batch_orders"] * logs["r_batch_rate"]) + logs["daily_bonus"]
            tz, tr = float(logs["Z_Bill"].sum()), float(logs["R_Pay"].sum())
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Orders", int((logs["single_orders"] + logs["batch_orders"]).sum()))
            c2.metric("Zomato Billing", f"₹{tz:,.0f}")
            c3.metric("Rider Salary", f"₹{tr:,.0f}")
            c4.metric("Net Profit", f"₹{tz - tr:,.0f}")
            s = logs.groupby("rider_id").agg(Hrs=("login_hours", "sum"), Single=("single_orders", "sum"), Batch=("batch_orders", "sum"), Bonus=("daily_bonus", "sum"), Gross=("R_Pay", "sum"), Zomato=("Z_Bill", "sum")).reset_index()
            s["Profit"] = s["Zomato"] - s["Gross"]
            s = pd.merge(riders[["rider_id", "name"]], s, on="rider_id", how="left").fillna(0)
            if not advs.empty:
                ad = advs.groupby("rider_id")["amount"].sum().reset_index().rename(columns={"amount": "Advances"})
                s = pd.merge(s, ad, on="rider_id", how="left").fillna(0)
            else:
                s["Advances"] = 0.0
            s["Net_Payable"] = s["Gross"] - s["Advances"]
            st.dataframe(s, use_container_width=True, hide_index=True)
        else:
            st.info("Add today's entries in the 'Daily Entry' tab.")
    with t2:
        st.subheader("Today's Rates (Editable Daily)")
        col1, col2 = st.columns(2)
        d_in = col1.date_input("Date", value=date.today())
        zs = col1.number_input("Zomato Single Rate (₹)", value=42.0)
        zb = col1.number_input("Zomato Batch Rate (₹)", value=32.0)
        rs = col2.number_input("Rider Single Rate (₹)", value=35.0)
        rb = col2.number_input("Rider Batch Rate (₹)", value=25.0)
        up = st.file_uploader("Upload CSV/Excel (rider_id, login_hours, single_orders, batch_orders)", type=["csv", "xlsx"])
        if up and st.button("Save File"):
            df = pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up)
            df.columns = [c.strip().lower() for c in df.columns]
            rows = [{"log_date": str(d_in), "rider_id": str(r["rider_id"]).strip().upper(), "login_hours": float(r.get("login_hours", 0)), "single_orders": int(r.get("single_orders", 0)), "batch_orders": int(r.get("batch_orders", 0)), "z_single_rate": zs, "z_batch_rate": zb, "r_single_rate": rs, "r_batch_rate": rb, "daily_bonus": float(r.get("daily_bonus", 0))} for _, r in df.iterrows()]
            supabase.table("daily_logs").insert(rows).execute()
            st.success("Saved!")
            st.rerun()
        with st.form("man"):
            mr = st.selectbox("Manual Entry: Select Rider", riders["rider_id"] + " - " + riders["name"])
            ca, cb, cc, cd = st.columns(4)
            mh = ca.number_input("Hours", 0.0, 24.0, 9.0)
            ms = cb.number_input("Single", 0, 100, 15)
            mb = cc.number_input("Batch", 0, 100, 5)
            mbon = cd.number_input("Bonus (₹)", 0.0, 5000.0, 0.0)
            if st.form_submit_button("Save Rider"):
                supabase.table("daily_logs").insert({"log_date": str(d_in), "rider_id": mr.split(" - ")[0], "login_hours": mh, "single_orders": ms, "batch_orders": mb, "z_single_rate": zs, "z_batch_rate": zb, "r_single_rate": rs, "r_batch_rate": rb, "daily_bonus": mbon}).execute()
                st.success("Saved!")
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
        with st.form("ed"):
            ei = st.text_input("Rider ID (e.g. R01)").strip().upper()
            en = st.text_input("Name")
            ep = st.text_input("4-Digit PIN", max_chars=4)
            if st.form_submit_button("Update Rider"):
                if ei and en and ep:
                    supabase.table("riders").upsert({"rider_id": ei, "name": en, "pin": ep}).execute()
                    st.success("Updated!")
                    st.rerun()
        st.dataframe(riders, use_container_width=True, hide_index=True)

