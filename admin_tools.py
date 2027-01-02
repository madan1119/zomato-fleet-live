import streamlit as st
import pandas as pd
from datetime import date, timedelta

def render_admin_tabs(sb, logs, advs, riders, td, mon_this, mon_last, sun_last):
    t2, t3, t4, t5, t6, t7 = st.tabs(["📤 Daily Entry", "💸 Advances", "👀 Who Logged In", "📥 Download & Clear", "✏️ Edit / Delete", "👥 Riders"])
    with t2:
        d_in = st.date_input("Date", value=td)
        mr = st.selectbox("Rider", riders["rider_id"] + " - " + riders["name"])
        sid = mr.split(" - ").pop(0)
        dr = float(riders.loc[riders["rider_id"] == sid].to_dict("records").pop(0).get("main_rate") or 45.0)
        with st.form("man"):
            z1, z2, z3, z4 = st.columns(4)
            zb = z1.number_input("Zomato Base (₹)", 0.0, 500.0, 60.0, 1.0); zi = z2.number_input("Zomato Incentive (₹)", 0.0, 500.0, 0.0, 1.0); rsp = z3.number_input("🎉 Special Extra/Ord (₹)", 0.0, 500.0, 0.0, 5.0); ekm = z4.number_input("🛣️ Extra KM (₹)", 0.0, 5000.0, 0.0, 10.0)
            c1, c2, c3 = st.columns(3)
            mh = c1.number_input("Hours (e.g. 10.67)", 0.0, 24.0, 10.0, 0.01, format="%.2f"); mtot = c2.number_input("Total Orders", 0, 200, 20, 1); mden = c3.number_input("Denied", 0, 100, 0, 1)
            c4, c5, c6, c7 = st.columns(4)
            ms = c4.number_input("Main Orders", 0, 200, 15, 1); mb = c5.number_input("Batch Orders", 0, 200, 5, 1); rs = c6.number_input("Main Rate (₹)", 0.0, 500.0, dr, 1.0); rb = c7.number_input("Batch Rate (₹)", 0.0, 500.0, 25.0, 1.0)
            ft = mtot if mtot > 0 else (ms + mb)
            zd, rd = ft * (zb + zi), (ms * rs) + (mb * rb) + (ft * rsp) + ekm
            st.info(f"Zomato: **₹{zd:,.2f}** | Rider: **₹{rd:,.2f}** (incl. ₹{ekm:,.0f} Extra KM) | Profit: **₹{zd - rd:,.2f}**")
            if st.form_submit_button("Save Entry", type="primary"):
                sb.table("daily_logs").insert({"log_date": str(d_in), "rider_id": sid, "login_hours": mh, "total_orders": ft, "single_orders": ms, "batch_orders": mb, "denied_orders": mden, "z_single_rate": zb, "z_batch_rate": zb, "r_single_rate": rs, "r_batch_rate": rb, "daily_bonus": zi, "rider_special_bonus": rsp, "extra_km_pay": ekm}).execute()
                st.success("Saved!"); st.rerun()
    with t3:
        with st.form("adv"):
            ad_d = st.date_input("Date", value=td); ad_r = st.selectbox("Rider", riders["rider_id"] + " - " + riders["name"]); ad_a = st.number_input("Amount (₹)", 1.0, 50000.0, 200.0); ad_n = st.text_input("Reason", "Petrol Cash")
            if st.form_submit_button("Save Advance", type="primary"):
                sb.table("advances").insert({"adv_date": str(ad_d), "rider_id": ad_r.split(" - ").pop(0), "amount": ad_a, "note": ad_n}).execute(); st.rerun()
    with t4:
        ll = pd.DataFrame(sb.table("login_logs").select("*").order("login_time", desc=True).limit(200).execute().data or [])
        if not ll.empty:
            ll["IST"] = pd.to_datetime(ll["login_time"]).dt.tz_convert("Asia/Kolkata").dt.strftime("%d %b %Y, %I:%M %p")
            st.metric("Unique Riders Logged In", ll["rider_id"].nunique())
            st.dataframe(ll[["rider_id", "rider_name", "IST"]], use_container_width=True, hide_index=True)
            if st.button("🗑️ Clear Login History"): sb.table("login_logs").delete().neq("id", 0).execute(); st.rerun()
        else: st.info("No logins yet.")
    with t5:
        rc = st.radio("Report", ["Last Week (Mon–Sun)", "Both Weeks"], horizontal=True)
        dl = logs[logs["log_date"] < str(mon_this)].copy() if (rc == "Last Week (Mon–Sun)" and not logs.empty) else logs.copy()
        if not dl.empty: st.download_button("⬇️ Download Work Report (CSV)", data=dl.to_csv(index=False).encode("utf-8"), file_name=f"Report_{mon_last}_to_{sun_last}.csv", mime="text/csv", type="primary")
        ok = st.checkbox("Confirm: Paid Thursday salary — delete Last Week permanently")
        if st.button("🔥 Delete Last Week Permanently", type="primary", disabled=not ok):
            sb.table("daily_logs").delete().lt("log_date", str(mon_this)).execute(); sb.table("advances").delete().lt("adv_date", str(mon_this)).execute(); st.rerun()
    with t6:
        if not logs.empty:
            opts = [f"#{r['id']} | {r['log_date']} | {r['rider_id']} | Orders: {r['total_orders']}" for _, r in logs.iterrows()]
            eid = int(st.selectbox("Select Entry", opts).split("|").pop(0).strip().lstrip("#"))
            row = logs.loc[logs["id"] == eid].to_dict("records").pop(0)
            with st.form("edit_log"):
                c1, c2, c3 = st.columns(3)
                ed_d = c1.date_input("Date", value=date.fromisoformat(str(row["log_date"]))); ed_h = c2.number_input("Hours", 0.0, 24.0, float(row["login_hours"]), 0.01, format="%.2f"); ed_den = c3.number_input("Denied", 0, 100, int(row.get("denied_orders") or 0), 1)
                c4, c5, c6 = st.columns(3)
                ed_t = c4.number_input("Total", 0, 200, int(row.get("total_orders") or 0), 1); ed_ms = c5.number_input("Main", 0, 200, int(row["single_orders"]), 1); ed_mb = c6.number_input("Batch", 0, 200, int(row["batch_orders"]), 1)
                c7, c8, c9, c10 = st.columns(4)
                ed_rs = c7.number_input("Main Rate", 0.0, 500.0, float(row["r_single_rate"]), 1.0); ed_rb = c8.number_input("Batch Rate", 0.0, 500.0, float(row["r_batch_rate"]), 1.0); ed_sp = c9.number_input("Special", 0.0, 500.0, float(row.get("rider_special_bonus") or 0.0), 5.0); ed_km = c10.number_input("Extra KM", 0.0, 5000.0, float(row.get("extra_km_pay") or 0.0), 10.0)
                b1, b2 = st.columns(2)
                if b1.form_submit_button("💾 Save", type="primary"): sb.table("daily_logs").update({"log_date": str(ed_d), "login_hours": ed_h, "total_orders": ed_t, "single_orders": ed_ms, "batch_orders": ed_mb, "denied_orders": ed_den, "r_single_rate": ed_rs, "r_batch_rate": ed_rb, "rider_special_bonus": ed_sp, "extra_km_pay": ed_km}).eq("id", eid).execute(); st.rerun()
                if b2.form_submit_button("🗑️ Delete"): sb.table("daily_logs").delete().eq("id", eid).execute(); st.rerun()
    with t7:
        with st.form("add_r"):
            ca, cb, cc, cd = st.columns(4)
            ni = ca.text_input("New FE ID").strip().upper(); nn = cb.text_input("Name"); np = cc.text_input("PIN", max_chars=4); nr = cd.number_input("Rate", 1.0, 500.0, 45.0, 1.0)
            if st.form_submit_button("➕ Add Rider", type="primary") and ni and nn and np: sb.table("riders").upsert({"rider_id": ni, "name": nn, "pin": np, "main_rate": nr}).execute(); st.rerun()
        if not riders.empty:
            erid = st.selectbox("Edit Rider", riders["rider_id"] + " - " + riders["name"]).split(" - ").pop(0)
            ri = riders.loc[riders["rider_id"] == erid].to_dict("records").pop(0)
            with st.form("edit_r"):
                ea, eb, ec = st.columns(3)
                un = ea.text_input("Name", value=str(ri["name"])); up = eb.text_input("PIN", value=str(ri["pin"]), max_chars=4); ur = ec.number_input("Rate", 1.0, 500.0, float(ri.get("main_rate") or 45.0), 1.0)
                if st.form_submit_button("💾 Update", type="primary"): sb.table("riders").update({"name": un, "pin": up, "main_rate": ur}).eq("rider_id", erid).execute(); st.rerun()
            st.dataframe(riders[["rider_id", "name", "pin", "main_rate"]], use_container_width=True, hide_index=True)
