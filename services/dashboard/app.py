"""KubeGitOps console (Streamlit)."""
import html
import os

import data
import pandas as pd
import streamlit as st

st.set_page_config(page_title="KubeGitOps console", page_icon="⎈", layout="wide")
st.markdown("""<style>
.hero{border-bottom:2px solid #38bdf8;padding:0 0 .8rem;margin-bottom:1rem}
.hero h1{margin:0;padding:0;font-size:2rem}.hero p{margin:0;color:#94a9c4}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:.75rem;margin-bottom:1rem}
.card{background:#131f33;border:1px solid #243650;border-left:4px solid var(--c);border-radius:6px;padding:.75rem 1rem}
.card b{display:block}.card small{color:#94a9c4;display:block}.kpi b{font-size:1.8rem;color:var(--c)}
</style>""", unsafe_allow_html=True)

OK, WARN, BAD, INFO = "#34d399", "#fbbf24", "#fb7185", "#38bdf8"
COLORS = {"Healthy": OK, "Progressing": WARN, "Degraded": BAD}


def cards(items, css="card"):
    """items: (color, title, [lines]). All text is escaped."""
    blocks = "".join(
        f'<div class="{css}" style="--c:{color}"><b>{html.escape(str(title))}</b>'
        + "".join(f"<small>{html.escape(line)}</small>" for line in lines) + "</div>"
        for color, title, lines in items)
    st.markdown(f'<div class="grid">{blocks}</div>', unsafe_allow_html=True)


def table(rows, empty):
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.info(empty)


env = st.sidebar.selectbox("Environment", ["all", *data.ENVS])
statuses = st.sidebar.multiselect("Health status", list(COLORS), placeholder="Any status")

apps, live = data.get_apps(env), False
server, token = os.getenv("ARGOCD_SERVER"), os.getenv("ARGOCD_TOKEN")
if server and token:
    try:
        apps = [a for a in data.fetch_live_apps(server, token) if env in ("all", a["env"])]
        live = True
    except (OSError, ValueError, KeyError) as error:
        st.error(f"Could not read Argo CD ({type(error).__name__}). Showing simulated data.")

st.markdown('<div class="hero"><h1>KubeGitOps console</h1>'
            "<p>What Git declares, and what each environment is doing</p></div>", unsafe_allow_html=True)
if live:
    st.warning("Applications are live from Argo CD. Workloads, alerts and events are still SIMULATED.")
else:
    st.warning("SIMULATED DATA: nothing on this page comes from a real cluster.")

alerts = data.get_alerts(env)
s = data.summary(apps, alerts)
cards([(INFO, f"{s['synced']}/{s['total']}", ["Apps synced"]),
       (OK, s["healthy"], ["Healthy"]),
       (BAD, s["degraded"], ["Degraded"]),
       (WARN, s["alerts"], ["Alerts firing (simulated)"])], "card kpi")

# Status filter applies to apps and workloads; headline counts cover the whole environment.
shown = [a for a in apps if not statuses or a["health"] in statuses]
st.subheader("Argo CD applications")
if not shown:
    st.info("No applications match these filters. Clear the health status filter.")
cards([(COLORS.get(a["health"], INFO), a["name"],
        [f"Environment: {a['env']}", f"Sync: {a['sync']}", f"Health: {a['health']}",
         f"Revision: {a['revision']}", f"Image tag: {a['image_tag']}"]) for a in shown])

workloads_tab, alerts_tab, events_tab = st.tabs(["Workloads", "Alert queue", "Sync events"])
with workloads_tab:
    table([w for w in data.get_workloads(env) if not statuses or w["status"] in statuses],
          "No workloads match these filters.")
with alerts_tab:
    table(alerts, "No alerts firing in this environment.")
with events_tab:
    query = st.text_input("Search log").lower()
    lines = [f"{e['time']}  {e['level']:<5}  {e['service']}-{e['env']}  {e['message']}" for e in data.get_events(env)]
    st.code("\n".join(line for line in lines if query in line.lower()) or "No matching events.", language="log")
