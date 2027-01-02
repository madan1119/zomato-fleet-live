import streamlit as st
import pandas as pd
from datetime import date, timedelta

def render_edit_and_riders(sb, logs, advs, riders):
    td = date.today()
    mon_this = td - timedelta(days=td.weekday())
    mon_last = mon_this - timedelta(days=7)
    sun_last = mon_this - timedelta(days=1)

    t4, t5, t6, t7 = st.tabs(["👀 Who Logged In", "📥 Download & Clear", "✏️ Edit / Delete", "👥 Riders"])

    with t4:
        st.subheader("👀 Rider Login History (IST)")
        ll = pd.DataFrame(sb.table("login_logs").select("*").order("login_time", desc=True).limit(200).execute().data or [])
        if not ll.empty:
            ll["IST_Time"] = pd.to_datetime(ll["login_time"]).dt.tz_convert("Asia/Kolkata").dt.strftime("%d %b %Y, %I:%M %p")
            st.metric("Unique Riders Logged In", ll["rider_id"].nunique())
            st.dataframe(ll[["rider_id", "rider_name", "IST_Time"]].rename(columns={"rider_id": "FE ID", "rider_name": "Name", "IST_Time": "Login Time (IST)"}), use_container_width=True, hide_index=True)
            if st.button("🗑️ Clear Login History"):
                sb.table("login_logs").delete().neq("id", 0).execute(); st.rerun()
        else:
            st.info("No rider logins recorded yet.")

    with t5:
        st.subheader("📥 Download Report Before Thursday Cleanup")
        rep_choice = st.radio("Report Period", ["Last Week (Mon–Sun)", "Both Weeks (14 Days)"], horizontal=True)
        dl_logs = logs[logs["log_date"] < str(mon_this)].copy() if (rep_choice == "Last Week (Mon–Sun)" and not logs.empty) else logs.copy()
        if not dl_logs.empty:
            st.download_button("⬇️ Download Work Report (CSV)", data=dl_logs.to_csv(index=False).encode("utf-8"), file_name=f"Fleet_Report_{mon_last}_to_{sun_last}.csv", mime="text/csv", type="primary")
        if not advs.empty:
            dl_advs = advs[advs["adv_date"] < str(mon_this)].copy() if rep_choice == "Last Week (Mon–Sun)" else advs.copy()
            if not dl_advs.empty:
                st.download_button("⬇️ Download Advances (CSV)", data=dl_advs.to_csv(index=False).encode("utf-8"), file_name=f"Advances_{mon_last}_to_{sun_last}.csv", mime="text/csv")
        st.divider()
        st.subheader(f"🗑️ Clear Last Week ({mon_last} to {sun_last})")
        ok = st.checkbox("Confirm: I downloaded the report and paid Thursday salary")
        if st.button("🔥 Delete Last Week Permanently", type="primary", disabled=not ok):
            sb.table("daily_logs").delete().lt("log_date", str(mon_this)).execute()
            sb.table("advances").delete().lt("adv_date", str(mon_this)).execute()
            st.success("Last week deleted!"); st.rerun()

    with t6:
        st.subheader("✏️ Edit or Delete Single Entry")
        if not logs.empty:
            opts = [f"#{r['id']} | {r['log_date']} | {r['rider_id']} | Orders: {r['total_orders']}" for _, r in logs.iterrows()]
            sel = st.selectbox("Select Entry", opts)
            eid = int(sel.split("|").pop(0).strip().lstrip("#"))
            row = logs.loc[logs["id"] == eid].to_dict("records").pop(0)
            with st.form("edit_log"):
                c1, c2, c3 = st.columns(3)
                ed_date = c1.date_input("Date", value=date.fromisoformat(str(row["log_date"])))
                ed_hrs = c2.number_input("Hours", 0.0, 24.0, float(row["login_hours"]), 0.01, format="%.2f")
                ed_den = c3.number_input("Denied", 0, 100, int(row.get("denied_orders") or 0), 1)
                c4, c5, c6 = st.columns(3)
                ed_tot = c4.number_input("Total Orders", 0, 200, int(row.get("total_orders") or 0), 1)
                ed_ms = c5.number_input("Main Orders", 0, 200, int(row["single_orders"]), 1)
                ed_mb = c6.number_input("Batch Orders", 0, 200, int(row["batch_orders"]), 1)
                c7, c8, c9, c10 = st.columns(4)
                ed_rs = c7.number_input("Main Rate", 0.0, 500.0, float(row["r_single_rate"]), 1.0)
                ed_rb = c8.number_input("Batch Rate", 0.0, 500.0, float(row["r_batch_rate"]), 1.0)
                ed_sp = c9.number_input("Special Extra", 0.0, 500.0, float(row.get("rider_special_bonus") or 0.0), 5.0)
                ed_km = c10.number_input("Extra KM (₹)", 0.0, 5000.0, float(row.get("extra_km_pay") or 0.0), 10.0)
                b1, b2 = st.columns(2)
                if b1.form_submit_button("💾 Save Changes", type="primary"):
                    sb.table("daily_logs").update({"log_date": str(ed_date), "login_hours": ed_hrs, "total_orders": ed_tot, "single_orders": ed_ms, "batch_orders": ed_mb, "denied_orders": ed_den, "r_single_rate": ed_rs, "r_batch_rate": ed_rb, "rider_special_bonus": ed_sp, "extra_km_pay": ed_km}).eq("id", eid).execute(); st.rerun()
                if b2.form_submit_button("🗑️ Delete Entry"):
                    sb.table("daily_logs").delete().eq("id", eid).execute(); st.rerun()
        if not advs.empty:
            aopts = [f"#{r['id']} | {r['adv_date']} | {r['rider_id']} | ₹{r['amount']}" for _, r in advs.iterrows()]
            asel = st.selectbox("Select Advance", aopts)
            if st.button("🗑️ Delete Advance"):
                sb.table("advances").delete().eq("id", int(asel.split("|").pop(0).strip().lstrip("#"))).execute(); st.rerun()

    with t7:
        st.subheader("➕ Add New Rider")
        with st.form("add_r"):
            ca, cb, cc, cd = st.columns(4)
            ni = ca.text_input("New FE ID").strip().upper(); nn = cb.text_input("Name"); np = cc.text_input("PIN", max_chars=4); nr = cd.number_input("Main Rate", 1.0, 500.0, 45.0, 1.0)
            if st.form_submit_button("➕ Add Rider", type="primary") and ni and nn and np:
                sb.table("riders").upsert({"rider_id": ni, "name": nn, "pin": np, "main_rate": nr}).execute(); st.rerun()
        if not riders.empty:
            pick_r = st.selectbox("Edit Rider", riders["rider_id"] + " - " + riders["name"])
            erid = pick_r.split(" - ").pop(0); rinfo = riders.loc[riders["rider_id"] == erid].to_dict("records").pop(0)
            with st.form("edit_r"):
                ea, eb, ec = st.columns(3)
                un = ea.text_input("Name", value=str(rinfo["name"])); up = eb.text_input("PIN", value=str(rinfo["pin"]), max_chars=4); ur = ec.number_input("Rate", 1.0, 500.0, float(rinfo.get("main_rate") or 45.0), 1.0)
                if st.form_submit_button("💾 Update Rider", type="primary"):
                    sb.table("riders").update({"name": un, "pin": up, "main_rate": ur}).eq("rider_id", erid).execute(); st.rerun()
            st.dataframe(riders[["rider_id", "name", "pin", "main_rate"]], use_container_width=True, hide_index=True)
