import os, json, requests
from pathlib import Path
import streamlit as st

CRONICLE_URL = os.getenv("CRONICLE_URL", "http://cronicle:3012").rstrip("/")
API_KEY       = os.environ["CRONICLE_API_KEY"]
HOST          = os.getenv("CRONICLE_HOST", "main")
TZ            = os.getenv("TZ", "Australia/Perth")

HEADERS = {"X-API-Key": API_KEY, "Content-Type": "application/json"}
JOBS_DIR = Path("/work/jobs")

st.set_page_config(page_title="PythonHub Scheduler", page_icon="⏱️")
st.title("🗓️ Schedule your Python/Notebook")
st.caption("Pick a file from /work/jobs, choose a time, click Create. That’s it.")

# Discover files
files = sorted(list(JOBS_DIR.rglob("*.py")) + list(JOBS_DIR.rglob("*.ipynb")))
if not files:
    st.info("No .py or .ipynb found under /work/jobs.")
    st.stop()

choices = [str(p.relative_to(Path("/work"))) for p in files]  # e.g., work/jobs/foo.py
opt = st.selectbox("File", options=choices)
hour = st.number_input("Hour (24h)", 0, 23, 9)
minute = st.number_input("Minute", 0, 59, 0)
title = st.text_input("Event title", value=f"portal: {Path(opt).name}")

timestamp_outputs = opt.endswith(".ipynb") and st.checkbox(
    "For notebooks: save executed copy in /work/outputs", value=True
)

def build_script():
    # Build a Shell Script Cronicle will execute
    if opt.endswith(".ipynb"):
        if timestamp_outputs:
            return ("#!/bin/sh\nset -e\n"
                    "docker exec -i pythonhub_jupyter bash -lc "
                    f"\"cd /home/jovyan/work && mkdir -p outputs && "
                    f"jupyter nbconvert --to notebook --execute {opt} "
                    "--output 'executed-$(date +%F-%H%M%S).ipynb' --output-dir outputs\"")
        else:
            return ("#!/bin/sh\nset -e\n"
                    "docker exec -i pythonhub_jupyter bash -lc "
                    f"\"jupyter nbconvert --to notebook --execute --inplace /home/jovyan/{opt}\"")
    else:
        return ("#!/bin/sh\nset -e\n"
                f"docker exec -i pythonhub_jupyter python /home/jovyan/{opt}")

def create_event():
    payload = {
        "title": title,
        "enabled": 1,
        "category": "general",         # default category
        "plugin": "shellplug",         # Shell Script plugin
        "target": HOST,                # run on this Cronicle host
        "timezone": TZ,
        "timing": {"hours": [int(hour)], "minutes": [int(minute)]},  # daily at HH:MM
        "params": {"script": build_script()}
    }
    r = requests.post(f"{CRONICLE_URL}/api/app/create_event/v1",
                      headers=HEADERS, data=json.dumps(payload), timeout=15)
    return r

if st.button("Create daily job"):
    resp = create_event()
    if resp.ok and resp.json().get("code") == 0:
        st.success(f"Created ✔ (id: {resp.json().get('id')}) – {hour:02d}:{minute:02d} daily")
    else:
        st.error(f"Create failed: {resp.status_code}\n{resp.text}")
