import subprocess
import sys
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.review_queue import review_case

QUEUE_PATH = ROOT / 'data' / 'processed' / 'investigation_queue.csv'

st.set_page_config(page_title='NEXSUS Fraud & Anomaly Triage', layout='wide')
st.title('NEXSUS — Alert Correlation & HITL Triage UI')

if st.button('Run End-to-End Pipeline'):
    proc = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'run_pipeline.py')], cwd=ROOT, capture_output=True, text=True)
    st.code(proc.stdout or proc.stderr)

if QUEUE_PATH.exists():
    df = pd.read_csv(QUEUE_PATH)
    c1, c2, c3, c4 = st.columns(4)
    status_series = df['hitl_status'].fillna('').astype(str) if 'hitl_status' in df.columns else pd.Series([], dtype=str)
    c1.metric('Total Cases', len(df))
    c2.metric('ESCALATED', int((status_series == 'ESCALATED').sum()))
    c3.metric('DISMISSED', int((status_series == 'DISMISSED').sum()))
    c4.metric('PENDING_REVIEW', int((status_series == 'PENDING_REVIEW').sum()))
    statuses = ['ALL'] + sorted(df['hitl_status'].dropna().astype(str).unique().tolist()) if 'hitl_status' in df.columns else ['ALL']
    selected_status = st.selectbox('Filter by HITL Status', statuses)
    search_query = st.text_input('Search by Case ID or Review Note', value='').strip().lower()
    filtered_df = df if selected_status == 'ALL' else df[df['hitl_status'].astype(str) == selected_status]
    if search_query:
        case_match = filtered_df['case_id'].fillna('').astype(str).str.lower().str.contains(search_query, regex=False) if 'case_id' in filtered_df.columns else False
        note_match = filtered_df['review_note'].fillna('').astype(str).str.lower().str.contains(search_query, regex=False) if 'review_note' in filtered_df.columns else False
        filtered_df = filtered_df[case_match | note_match]
    st.dataframe(filtered_df, use_container_width=True)
    case_id = st.selectbox('Case ID', df['case_id'].astype(str).tolist())
    status = st.selectbox('Status', ['ESCALATED', 'DISMISSED', 'PENDING_REVIEW'])
    analyst = st.text_input('Analyst', value='analyst-lead')
    note = st.text_input('Note', value='Reviewed via NEXSUS UI')
    if st.button('Save Disposition'):
        review_case(queue_csv=QUEUE_PATH, case_id=case_id, status=status, analyst=analyst, note=note)
        st.rerun()
else:
    st.info('Run the pipeline first to generate investigation_queue.csv.')
