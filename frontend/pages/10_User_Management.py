import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from api_client import create_user, get_users, update_user
from theme import apply_theme, render_sidebar, require_role

st.set_page_config(
    page_title="User & Role Management | ReguLens",
    page_icon="👥",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_theme()
render_sidebar()
require_role("Admin")

st.markdown("""
<div class="page-hero">
  <div class="page-hero-label">Administration</div>
  <h1>User &amp; Role Management</h1>
  <p>Manage workspace members, compliance reviewer roles, and account status.</p>
</div>
""", unsafe_allow_html=True)

ROLES = ["Admin", "Compliance Officer", "Reviewer", "Auditor"]
STATUSES = ["ACTIVE", "INACTIVE"]

try:
    users = get_users().get("users", [])
except Exception as error:
    users = []
    st.error(f"Unable to load users: {error}")

c1, c2, c3 = st.columns(3)
c1.metric("Total Users", len(users))
c2.metric("Active Users", sum(1 for u in users if u.get("status") == "ACTIVE"))
c3.metric("Reviewers", sum(1 for u in users if u.get("role") in {"Reviewer", "Compliance Officer"}))

st.divider()

with st.expander("Add New User"):
    with st.form("add_user_form"):
        col1, col2, col3 = st.columns(3)
        name = col1.text_input("Full Name")
        email = col2.text_input("Email")
        role = col3.selectbox("Role", ROLES)
        if st.form_submit_button("Create User", type="primary"):
            if not name.strip() or not email.strip():
                st.warning("Name and email are required.")
            else:
                try:
                    create_user({"name": name.strip(), "email": email.strip(), "role": role, "status": "ACTIVE"})
                    st.success(f"User {name.strip()} added.")
                    st.rerun()
                except Exception as error:
                    st.error(f"Could not create user: {error}")

for user in users:
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([2.5, 1.5, 1.2, 1])
        with c1:
            st.markdown(f"**{user['name']}**")
            st.caption(user["email"])
        with c2:
            new_role = st.selectbox(
                "Role",
                ROLES,
                index=ROLES.index(user["role"]) if user["role"] in ROLES else 0,
                key=f"role-{user['id']}",
            )
        with c3:
            new_status = st.selectbox(
                "Status",
                STATUSES,
                index=STATUSES.index(user["status"]) if user["status"] in STATUSES else 0,
                key=f"status-{user['id']}",
            )
        with c4:
            st.write("")
            st.write("")
            if st.button("Update", key=f"save-user-{user['id']}", type="primary"):
                update_user(user["id"], {"role": new_role, "status": new_status})
                st.rerun()
