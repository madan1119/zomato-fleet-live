import streamlit as st
import pandas as pd
from datetime import date, timedelta

def render_edit_and_riders(sb, logs, advs, riders):
    td = date.today()
    mon_this = td - timedelta(days=td.weekday())
    mon_last = mon_this - timedelta(days=7)
    sun_last = mon_this - timedelta(days=1)

    t4, t5, t6 = st.tabs(["📥 Download & Clear Week", "✏️ Edit / Delete Entry", "👥 Add / Edit Riders"])

    with t4:
        st.subheader(f"📥 Step 1: Download Report Before Deleting")
        st.caption(f"Last Week (Mon–Sun): **{mon_last}** to **{sun_last}** | Thursday Salary Payout")
        rep_choice = st.radio("Select Report to Download", ["Last Week (Mon–Sun)", "Both Weeks (14 Days)"], horizontal=True)
        dl_logs = logs[logs["log_date"] < str(mon_this)].copy() if (rep_choice == "Last Week (Mon–Sun)" and not logs.empty) else logs.copy()
        dl_advs = advs[advs["adv_date"] < str(mon_this)].copy() if (rep_choice == "Last Week (Mon–Sun)" and not advs.empty) else advs.copy()

        if not dl_logs.empty:
            for c in ["total_orders", "denied_orders", "rider_special_bonus"]:
                if c not in dl_logs.columns: dl_logs[c] = 0
            dl_logs["Total_Orders"] = dl_logs["total_orders"].where(dl_logs["total_orders"] > 0, dl_logs["single_orders"] + dl_logs["batch_orders"])
            dl_logs["Zomato_Rev"] = dl_logs["Total_Orders"] * (dl_logs["z_single_rate"].fillna(60.0) + dl_logs["daily_bonus"].fillna(0))
            dl_logs["Rider_Pay"] = (dl_logs["single_orders"] * dl_logs["r_single_rate"]) + (dl_logs["batch_orders"] * dl_logs["r_batch_rate"]) + (dl_logs["Total_Orders"] * dl_logs["rider_special_bonus"].fillna(0))
            dl_logs["Net_Profit"] = dl_logs["Zomato_Rev"] - dl_logs["Rider_Pay"]
            csv_data = dl_logs.to_csv(index=False).encode("utf-8")
            st.download_button("⬇️ Download Full Work & Profit Report (CSV)", data=csv_data, file_name=f"Zomato_Fleet_Report_{mon_last}_to_{sun_last}.csv", mime="text/csv", type="primary")
        else:
            st.info("No work logs found for the selected period.")

        if not dl_advs.empty:
            adv_csv = dl_advs.to_csv(index=False).encode("utf-8")
            st.download_button("⬇️ Download Advances Report (CSV)", data=adv_csv, file_name=f"Zomato_Advances_{mon_last}_to_{sun_last}.csv", mime="text/csv")

        st.divider()
        st.subheader(f"🗑️ Step 2: Permanently Delete Last Week ({mon_last} to {sun_last})")
        st.warning("Only do this after downloading your report and paying Thursday salary. This permanently removes Last Week's orders and advances while keeping This Week safe.")
        confirm_del = st.checkbox("Yes, I downloaded the report and paid salary — delete Last Week permanently")
        if st.button("🔥 Delete Last Week Data Permanently", type="primary", disabled=not confirm_del):
            sb.table("daily_logs").delete().lt("log_date", str(mon_this)).execute()
            sb.table("advances").delete().lt("adv_date", str(mon_this)).execute()
            st.success("Last week's data has been permanently deleted!")
            st.rerun()

    with t5:
        st.subheader("✏️ Edit or Delete Single Entry")
        if not logs.empty:
            opts = [f"#{r['id']} | {r['log_date']} | {r['rider_id']} | Orders: {r['total_orders']}" for _, r in logs.iterrows()]
            sel = st.selectbox("Select Entry", opts)
            eid = int(sel.split("|")[0].strip().lstrip("#"))
            row = logs.loc[logs["id"] == eid].to_dict("records")[0]
            with st.container(border=True):
                st.markdown(f"**Editing Entry #{eid} — Rider `{row['rider_id']}`**")
                with st.form("edit_log"):
                    c1, c2, c3 = st.columns(3)
                    ed_date = c1.date_input("Correct Date", value=date.fromisoformat(str(row["log_date"])))
                    ed_hrs = c2.number_input("Login Hours", 0.0, 24.0, float(row["login_hours"]), 0.01, format="%.2f")
                    ed_den = c3.number_input("Denied Orders", 0, 100, int(row.get("denied_orders") or 0), 1)
                    c4, c5, c6 = st.columns(3)
                    ed_tot = c4.number_input("Total Orders", 0, 200, int(row.get("total_orders") or 0), 1)
                    ed_ms = c5.number_input("Main Orders", 0, 200, int(row["single_orders"]), 1)
                    ed_mb = c6.number_input("Batch Orders", 0, 200, int(row["batch_orders"]), 1)
                    c7, c8, c9 = st.columns(3)
                    ed_rs = c7.number_input("Main Rate (₹)", 0.0, 500.0, float(row["r_single_rate"]), 1.0)
                    ed_rb = c8.number_input("Batch Rate (₹)", 0.0, 500.0, float(row["r_batch_rate"]), 1.0)
                    ed_sp = c9.number_input("Special Extra (₹)", 0.0, 500.0, float(row.get("rider_special_bonus") or 0.0), 5.0)
                    b1, b2 = st.columns(2)
                    if b1.form_submit_button("💾 Save Changes", type="primary", use_container_width=True):
                        sb.table("daily_logs").update({"log_date": str(ed_date), "login_hours": ed_hrs, "total_orders": ed_tot, "single_orders": ed_ms, "batch_orders": ed_mb, "denied_orders": ed_den, "r_single_rate": ed_rs, "r_batch_rate": ed_rb, "rider_special_bonus": ed_sp}).eq("id", eid).execute()
                        st.success("Updated!"); st.rerun()
                    if b2.form_submit_button("🗑️ Delete Entry", use_container_width=True):
                        sb.table("daily_logs").delete().eq("id", eid).execute()
                        st.warning("Deleted!"); st.rerun()
        st.divider()
        st.subheader("🗑️ Delete Wrong Advance")
        if not advs.empty:
            aopts = [f"#{r['id']} | {r['adv_date']} | {r['rider_id']} | ₹{r['amount']} ({r['note']})" for _, r in advs.iterrows()]
            asel = st.selectbox("Select Advance", aopts)
            if st.button("🗑️ Delete Selected Advance"):
                sb.table("advances").delete().eq("id", int(asel.split("|")[0].strip().lstrip("#"))).execute(); st.rerun()

    with t6:
        st.subheader(f"👥 Manage Riders ({len(riders)} Total)")
        with st.container(border=True):
            st.markdown("**➕ Add New Rider**")
            with st.form("add_r"):
                ca, cb, cc, cd = st.columns(4)
                ni = ca.text_input("New FE ID (e.g. R51 or FE201)").strip().upper()
                nn = cb.text_input("Rider Name")
                np = cc.text_input("4-Digit PIN", max_chars=4)
                nr = cd.number_input("Main Rate (₹)", 1.0, 500.0, 45.0, 1.0)
                if st.form_submit_button("➕ Add New Rider", type="primary"):
                    if ni and nn and np:
                        sb.table("riders").upsert({"rider_id": ni, "name": nn, "pin": np, "main_rate": nr}).execute()
                        st.success(f"Saved {ni} - {nn}!"); st.rerun()
                    else: st.error("Fill FE ID, Name, and PIN.")
        if not riders.empty:
            with st.container(border=True):
                st.markdown("**✏️ Edit Existing Rider**")
                pick_r = st.selectbox("Pick Rider", riders["rider_id"] + " - " + riders["name"])
                erid = pick_r.split(" - ")[0]
                rinfo = riders.loc[riders["rider_id"] == erid].to_dict("records")[0]
                with st.form("edit_r"):
                    ea, eb, ec = st.columns(3)
                    un = ea.text_input("Name", value=str(rinfo["name"]))
                    up = eb.text_input("4-Digit PIN", value=str(rinfo["pin"]), max_chars=4)
                    ur = ec.number_input("Main Rate (₹)", 1.0, 500.0, float(rinfo.get("main_rate") or 45.0), 1.0)
                    if st.form_submit_button("💾 Update Rider", type="primary"):
                        sb.table("riders").update({"name": un, "pin": up, "main_rate": ur}).eq("rider_id", erid).execute()
                        st.success(f"Updated {erid}!"); st.rerun()
            st.dataframe(riders[["rider_id", "name", "pin", "main_rate"]], use_container_width=True, hide_index=True)
