import streamlit as st
import pandas as pd
from supabase import create_client
from datetime import date, timedelta
from admin_tools import render_admin_tabs

st.set_page_config(page_title="Zomato 3PL Fleet", page_icon="🛵", layout="wide")
sb = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
PIN = str(st.secrets.get("ADMIN_PIN", "9999"))
st.markdown("<style>.stMetric{background:#f8f9fa;padding:10px;border-radius:8px;border-left:4px solid #e23744;} [data-testid='stToolbar'], [data-testid='stHeader'], #MainMenu, footer, .viewerBadge_container__1QSob, [class^='viewerBadge']{display:none !important;}</style>", unsafe_allow_html=True)

def red_denied(col):
    return ["background-color: #ffcccc; color: #b30000; font-weight: bold;" if pd.notna(v) and v > 0 else "" for v in col]

if "role" not in st.session_state: st.session_state.update({"role": None, "uid": None, "uname": None})
st.title("🛵 Zomato 3PL Fleet Manager")

if st.session_state.role is None:
    m = st.radio("Login", ["Rider", "Owner (Admin)"], horizontal=True)
    if m == "Owner (Admin)":
        p = st.text_input("Owner PIN", type="password")
        if st.button("Login", type="primary"):
            if p == PIN: st.session_state.role = "admin"; st.rerun()
            else: st.error("Wrong PIN")
    else:
        rid = st.text_input("FE ID (e.g., R01)").strip().upper()
        rp = st.text_input("4-Digit PIN", type="password").strip()
        if st.button("View My Data", type="primary"):
            res = sb.table("riders").select("*").eq("rider_id", rid).eq("pin", rp).execute()
            if res.data:
                u = res.data.pop(0)
                sb.table("login_logs").insert({"rider_id": u["rider_id"], "rider_name": u["name"]}).execute()
                st.session_state.update({"role": "rider", "uid": u["rider_id"], "uname": u["name"]}); st.rerun()
            else: st.error("Invalid FE ID or PIN")
    st.stop()

if st.sidebar.button("Logout"): st.session_state.role = None; st.rerun()

td = date.today()
mon_this = td - timedelta(days=td.weekday())
mon_last = mon_this - timedelta(days=7)
sun_last = mon_this - timedelta(days=1)

riders = pd.DataFrame(sb.table("riders").select("*").order("rider_id").execute().data or [])
logs = pd.DataFrame(sb.table("daily_logs").select("*").gte("log_date", str(mon_last)).order("log_date", desc=True).execute().data or [])
advs = pd.DataFrame(sb.table("advances").select("*").gte("adv_date", str(mon_last)).order("adv_date", desc=True).execute().data or [])
if not riders.empty and "main_rate" not in riders.columns: riders["main_rate"] = 45.0

if st.session_state.role == "rider":
    uid = st.session_state.uid
    st.header(f"👋 {st.session_state.uname} ({uid})")
    wk = st.radio("Week (Mon–Sun)", ["This Week", "Last Week", "2 Weeks (All)"], horizontal=True)
    ml = logs[logs["rider_id"] == uid].copy() if not logs.empty else pd.DataFrame()
    ma = advs[advs["rider_id"] == uid].copy() if not advs.empty else pd.DataFrame()
    if wk == "This Week":
        if not ml.empty: ml = ml[ml["log_date"] >= str(mon_this)]
        if not ma.empty: ma = ma[ma["adv_date"] >= str(mon_this)]
    elif wk == "Last Week":
        if not ml.empty: ml = ml[ml["log_date"] < str(mon_this)]
        if not ma.empty: ma = ma[ma["adv_date"] < str(mon_this)]
    if not ml.empty:
        for c in ["total_orders", "denied_orders", "rider_special_bonus", "extra_km_pay"]:
            if c not in ml.columns: ml[c] = 0
        ml["Total"] = ml["total_orders"].where(ml["total_orders"] > 0, ml["single_orders"] + ml["batch_orders"])
        ml["Day_Pay"] = (ml["single_orders"] * ml["r_single_rate"]) + (ml["batch_orders"] * ml["r_batch_rate"]) + (ml["Total"] * ml["rider_special_bonus"].fillna(0)) + ml["extra_km_pay"].fillna(0)
        to, th, tden, gr = int(ml["Total"].sum()), float(ml["login_hours"].sum()), int(ml["denied_orders"].fillna(0).sum()), float(ml["Day_Pay"].sum())
    else: to, th, tden, gr = 0, 0.0, 0, 0.0
    if tden > 0:
        st.error(f"🚨 ALERT ({tden} Denied Orders): Do NOT cancel or deny orders! If you cancel, your account will be permanently blocked by Zomato.")
    ded = float(ma["amount"].sum()) if not ma.empty else 0.0
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Orders", to); c2.metric("Hours", f"{th:.2f}h"); c3.metric("🚨 Denied", tden); c4.metric("Advances", f"₹{ded:,.0f}"); c5.metric("Net Salary", f"₹{gr - ded:,.0f}")
    if not ml.empty:
        r_tbl = ml[["log_date", "login_hours", "Total", "single_orders", "batch_orders", "denied_orders", "extra_km_pay", "Day_Pay"]].rename(columns={"log_date": "Date", "login_hours": "Hrs", "single_orders": "Main", "batch_orders": "Batch", "denied_orders": "Denied", "extra_km_pay": "Extra KM (₹)", "Day_Pay": "Earning (₹)"})
        st.dataframe(r_tbl.style.apply(red_denied, subset=["Denied"]), use_container_width=True, hide_index=True)
    if not ma.empty: st.subheader("Advances"); st.dataframe(ma[["adv_date", "amount", "note"]], use_container_width=True, hide_index=True)

elif st.session_state.role == "admin":
    t1, t_manage = st.tabs(["📊 Profit (2 Wks)", "⚙️ Manage Fleet"])
    with t1:
        if not logs.empty:
            wk = st.radio("Week (Mon–Sun)", ["This Week", "Last Week", "2 Weeks (All)"], horizontal=True)
            fl = logs[logs["log_date"] >= str(mon_this)].copy() if wk == "This Week" else (logs[logs["log_date"] < str(mon_this)].copy() if wk == "Last Week" else logs.copy())
            fa = (advs[advs["adv_date"] >= str(mon_this)].copy() if wk == "This Week" else (advs[advs["adv_date"] < str(mon_this)].copy() if wk == "Last Week" else advs.copy())) if not advs.empty else pd.DataFrame()
            if not fl.empty:
                for c in ["total_orders", "denied_orders", "rider_special_bonus", "extra_km_pay"]:
                    if c not in fl.columns: fl[c] = 0
                fl["Tot"] = fl["total_orders"].where(fl["total_orders"] > 0, fl["single_orders"] + fl["batch_orders"])
                fl["Z_Rev"] = fl["Tot"] * (fl["z_single_rate"].fillna(60.0) + fl["daily_bonus"].fillna(0))
                fl["R_Pay"] = (fl["single_orders"] * fl["r_single_rate"]) + (fl["batch_orders"] * fl["r_batch_rate"]) + (fl["Tot"] * fl["rider_special_bonus"].fillna(0)) + fl["extra_km_pay"].fillna(0)
                fl["Profit"] = fl["Z_Rev"] - fl["R_Pay"]
                zt, rt, pt = float(fl["Z_Rev"].sum()), float(fl["R_Pay"].sum()), float(fl["Profit"].sum())
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Orders", int(fl["Tot"].sum())); c2.metric("Main/Batch", f"{int(fl['single_orders'].sum())}/{int(fl['batch_orders'].sum())}"); c3.metric("🚨 Denied", int(fl["denied_orders"].fillna(0).sum())); c4.metric("Margin", f"{(pt/zt*100 if zt>0 else 0):.1f}%")
                p1, p2, p3 = st.columns(3)
                p1.metric("Zomato Billing", f"₹{zt:,.0f}"); p2.metric("Rider Salary", f"₹{rt:,.0f}"); p3.metric("👑 Net Profit", f"₹{pt:,.0f}")
                st.bar_chart(fl.groupby("log_date")[["Z_Rev", "R_Pay", "Profit"]].sum())
                s = fl.groupby("rider_id").agg(Hrs=("login_hours", "sum"), Total=("Tot", "sum"), Main=("single_orders", "sum"), Batch=("batch_orders", "sum"), Denied=("denied_orders", "sum"), Extra_KM=("extra_km_pay", "sum"), Zomato=("Z_Rev", "sum"), Rider_Pay=("R_Pay", "sum"), Profit=("Profit", "sum")).reset_index()
                s = pd.merge(riders[["rider_id", "name", "main_rate"]].rename(columns={"rider_id": "FE_ID", "name": "Name", "main_rate": "Rate"}), s, left_on="FE_ID", right_on="rider_id", how="left").drop(columns=["rider_id"]).fillna(0)
                s = pd.merge(s, fa.groupby("rider_id")["amount"].sum().reset_index().rename(columns={"rider_id": "FE_ID", "amount": "Adv"}), on="FE_ID", how="left").fillna(0) if not fa.empty else s.assign(Adv=0.0)
                s["Net_Pay"] = s["Rider_Pay"] - s["Adv"]
                bad_riders = s[s["Denied"] > 0]["Name"].tolist()
                if bad_riders: st.error(f"🚨 High Denied Orders Warning: {', '.join(bad_riders)}")
                st.dataframe(s.style.apply(red_denied, subset=["Denied"]), use_container_width=True, hide_index=True)
    with t_manage:
        render_admin_tabs(sb, logs, advs, riders, td, mon_this, mon_last, sun_last)
