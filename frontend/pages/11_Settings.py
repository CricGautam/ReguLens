import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from api_client import get_evaluation_metrics, get_settings, reset_demo_state, save_settings
from theme import apply_theme, render_sidebar, require_role

st.set_page_config(
    page_title="Settings | ReguLens",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_theme()
render_sidebar()
require_role("Admin")

st.markdown("""
<div class="page-hero">
  <div class="page-hero-label">Administration</div>
  <h1>Platform Settings</h1>
  <p>Configure RAG retrieval thresholds, chunking parameters, PII masking, and demo reset controls.</p>
</div>
""", unsafe_allow_html=True)

try:
    settings_rows = get_settings().get("settings", [])
except Exception as error:
    settings_rows = []
    st.error(f"Unable to load settings: {error}")

with st.form("settings_form"):
    updated_values = {}
    for item in settings_rows:
        key = item["key"]
        label = key.replace("_", " ").title()
        updated_values[key] = st.text_input(
            label,
            value=str(item.get("value", "")),
            help=item.get("description") or "",
        )

    if st.form_submit_button("Save Settings", type="primary"):
        try:
            save_settings(updated_values)
            st.success("Settings saved.")
            st.rerun()
        except Exception as error:
            st.error(f"Failed to save settings: {error}")

st.divider()
st.subheader("Demo Environment Controls")
st.caption("Clear transient assessment runs and human-review checkpoints while preserving seeded documents and mappings.")

if st.button("Reset Demo Assessment State", type="secondary"):
    try:
        reset_demo_state()
        st.session_state.assessments = []
        st.session_state.pop("latest_completed_response", None)
        st.success("Demo assessment state reset successfully.")
    except Exception as error:
        st.error(f"Reset failed: {error}")

st.divider()
st.subheader("System Quality & Benchmark Metrics")
st.caption("Latest production evaluation benchmarks across ML models, Hybrid RAG, PII Shield, and LangGraph orchestration.")

try:
    eval_resp = get_evaluation_metrics()
    if eval_resp.get("available"):
        m = eval_resp["metrics"]
        ml = m.get("ml_models", {})
        rag = m.get("rag", {})
        pii = m.get("pii_shield", {})
        orch = m.get("orchestration", {})

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Hybrid RAG Recall@3", f"{rag.get('hybrid_rrf', {}).get('recall_at_3', 0):.1%}")
        c2.metric("RAG False Positive Rate", f"{rag.get('threshold_calibration', {}).get('sweep', {}).get('0.55', {}).get('fpr', 0):.1%}")
        c3.metric("Risk ML Macro-F1", f"{ml.get('risk_severity', {}).get('macro_f1', 0):.2f}")
        c4.metric("Graph 2-HITL Latency", f"{orch.get('full_graph_with_2_hitl_ms', 0):.0f} ms")

        c5, c6, c7, c8 = st.columns(4)
        c5.metric("Doc Classifier (Real Docs)", f"{ml.get('document_classifier_real_docs', {}).get('accuracy', 0):.1%}")
        c6.metric("Query Router Macro-F1", f"{ml.get('query_router', {}).get('macro_f1', 0):.2f}")
        c7.metric("PII Shield F1", f"{pii.get('f1', 0):.2f}")
        c8.metric("RAG Avg Latency", f"{rag.get('hybrid_rrf', {}).get('avg_latency_ms', 0):.1f} ms")
    else:
        st.info("No evaluation_report.json found. Run evaluate_production_suite.py to generate benchmarks.")
except Exception as error:
    st.warning(f"Unable to load evaluation metrics: {error}")
