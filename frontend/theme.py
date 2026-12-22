import json
import os
import streamlit as st
from api_client import API_BASE_URL, get_demo_personas, login_user


CSS = r"""
<style>
:root {
  --navy-950: #0b1f33;
  --navy-900: #10243a;
  --navy-800: #17324f;
  --blue-600: #2563eb;
  --blue-500: #3182ce;
  --ink-900: #14283f;
  --ink-700: #334e68;
  --ink-600: #475569;
  --ink-500: #64748b;
  --line: #dfe7f1;
  --canvas: #f4f7fb;
  --white: #ffffff;
}

html, body, [class*="css"] { font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
.stApp { background: var(--canvas); }
[data-testid="stHeader"] { background: transparent !important; height: 2.75rem; }
#MainMenu, footer { visibility: hidden; }
[data-testid="stSidebar"] { background: linear-gradient(180deg, var(--navy-950) 0%, var(--navy-900) 100%) !important; border-right: 1px solid #243f5a; }
[data-testid="stSidebar"] > div:first-child { padding-top: 1rem; }
[data-testid="stSidebar"] * { color: #dce8f3; }
[data-testid="stSidebarNav"] { display: none !important; }
[data-testid="stSidebar"] [data-testid="stPageLink"] { border-radius: 8px; margin: 2px 0; padding: 4px 6px; transition: background .15s ease; }
[data-testid="stSidebar"] [data-testid="stPageLink"]:hover { background: #1b3652; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a { font-size: 13px; font-weight: 600; }
[data-testid="stSidebar"] [data-testid="stPageLink"] span { color: #eef5fb; }
[data-testid="stSidebar"] hr { border-color: #25405b; margin: .75rem 0; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #b2c3d4; }
[data-testid="stSidebar"] .stButton > button { background: #18324c !important; border: 1px solid #2f5174 !important; color: #ffffff !important; border-radius: 8px !important; min-height: 36px !important; font-size: 12.5px !important; }
[data-testid="stSidebar"] .stButton > button p { color: #ffffff !important; }
[data-testid="stSidebar"] .stButton > button:hover { background: #224466 !important; border-color: #3f6892 !important; }

.sidebar-user-card { background: rgba(255,255,255,.06); border: 1px solid #294664; border-radius: 10px; padding: 10px 12px; margin-bottom: 8px; }
.sidebar-user-name { color: #ffffff !important; font-size: 13.5px; font-weight: 700; margin: 0; }
.sidebar-user-role { display: inline-block; margin-top: 4px; padding: 2px 8px; border-radius: 999px; background: rgba(59,130,246,.22); border: 1px solid rgba(96,165,250,.35); color: #bfdbfe !important; font-size: 10.5px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; }

.block-container { max-width: 1440px; padding: 3.1rem 2.2rem 3.5rem !important; }
h1, h2, h3, h4 { color: var(--ink-900) !important; letter-spacing: -.02em; }
h1 { font-size: 1.9rem !important; margin-bottom: .25rem !important; }
h2 { font-size: 1.3rem !important; font-weight: 750 !important; }
h3 { font-size: 1.08rem !important; font-weight: 700 !important; }
[data-testid="stCaptionContainer"] { color: var(--ink-500) !important; }
p, label, [data-testid="stMarkdownContainer"] { color: var(--ink-600); }

[data-testid="stMetric"] { background: var(--white); border: 1px solid var(--line); border-top: 3px solid var(--blue-500); border-radius: 12px; padding: 16px 18px; box-shadow: 0 2px 10px rgba(20,40,63,.04); transition: box-shadow .15s ease, transform .15s ease; }
[data-testid="stMetric"]:hover { box-shadow: 0 6px 18px rgba(20,40,63,.07); }
[data-testid="stMetricLabel"] { color: var(--ink-500) !important; font-size: 11px !important; font-weight: 750 !important; text-transform: uppercase; letter-spacing: .05em; }
[data-testid="stMetricValue"] { color: var(--ink-900) !important; font-size: 1.75rem !important; font-weight: 800 !important; font-variant-numeric: tabular-nums; }
[data-testid="stMetricDelta"] { color: var(--ink-500) !important; font-size: 12px !important; }

[data-testid="stVerticalBlockBorderWrapper"] { background: var(--white) !important; border: 1px solid var(--line) !important; border-radius: 12px !important; box-shadow: 0 2px 10px rgba(20,40,63,.03); }
[data-testid="stExpander"] { border: 1px solid var(--line) !important; border-radius: 10px !important; background: var(--white); overflow: hidden; }
[data-testid="stExpander"] summary { color: var(--ink-900) !important; font-weight: 700; }
[data-testid="stExpander"] summary svg { color: var(--blue-600); }

[data-baseweb="tab-list"] { gap: 6px; border-bottom: 1px solid var(--line); padding-bottom: 4px; }
[data-baseweb="tab"] { border-radius: 8px 8px 0 0 !important; font-weight: 650 !important; font-size: 13.5px !important; color: var(--ink-600) !important; padding: 8px 16px !important; }
[data-baseweb="tab"][aria-selected="true"] { color: var(--blue-600) !important; background: #eff6ff !important; }

.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button { border-radius: 8px; border: 1px solid #cbd8e6; min-height: 40px; font-weight: 650; font-size: 13.5px; color: var(--ink-900); background: var(--white); box-shadow: 0 1px 2px rgba(15,23,42,.04); transition: all .15s ease; }
.stButton > button:hover, .stDownloadButton > button:hover { border-color: #94a3b8; background: #f8fafc; }
.stButton > button[kind="primary"], [data-testid="stFormSubmitButton"] > button[kind="primary"] { background: #1d4ed8 !important; border-color: #1d4ed8 !important; color: #ffffff !important; }
.stButton > button[kind="primary"] p, [data-testid="stFormSubmitButton"] > button[kind="primary"] p { color: #ffffff !important; }
.stButton > button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] > button[kind="primary"]:hover { background: #1e40af !important; border-color: #1e40af !important; }

.stTextInput input, .stTextArea textarea, .stNumberInput input, .stSelectbox div[data-baseweb="select"] > div, .stSelectbox div[data-baseweb="select"] span { background: #ffffff !important; color: var(--ink-900) !important; -webkit-text-fill-color: var(--ink-900) !important; caret-color: var(--ink-900) !important; border-radius: 8px !important; border-color: #ccd8e6 !important; }
.stTextInput input::placeholder, .stTextArea textarea::placeholder { color: #64748b !important; -webkit-text-fill-color: #64748b !important; opacity: 1 !important; }
div[data-baseweb="popover"] li, div[data-baseweb="menu"] li { color: var(--ink-900) !important; background: #ffffff !important; }
[data-testid="stFileUploader"] { background: white; border: 1px dashed #aebdd0; border-radius: 12px; padding: 10px; }

[data-testid="stAlert"] { border-radius: 10px; border-width: 1px; }
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] p { color: inherit; }
[data-testid="stCodeBlock"] { border-radius: 10px; }

[data-testid="stDataFrame"] { border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }
[data-testid="stDataFrame"] table { font-size: 13px; }

.sidebar-brand { color: #fff; font-size: 24px; font-weight: 800; letter-spacing: -.7px; line-height: 1.1; }
.sidebar-subtitle { color: #9fb3c8; font-size: 10px; font-weight: 700; letter-spacing: 1.2px; text-transform: uppercase; margin-top: 6px; }
.sidebar-section { color: #7892ac; font-size: 9.5px; font-weight: 800; letter-spacing: 1.45px; margin: 16px 0 5px; }
.planned-item { color: #adc0d2; font-size: 13px; padding: 6px 8px; opacity: .72; }
.planned-tag { color: #7892ac; font-size: 8.5px; letter-spacing: 1px; margin: -7px 0 4px 31px; }

.page-hero { background: linear-gradient(118deg, #10243a 0%, #1b4164 68%, #28608a 100%); border-radius: 14px; padding: 26px 30px; margin-bottom: 22px; box-shadow: 0 8px 24px rgba(16,36,58,.12); }
.page-hero-label { color: #a9c5df; font-size: 10px; font-weight: 800; letter-spacing: 1.8px; text-transform: uppercase; }
.page-hero h1 { color: #fff !important; margin: 8px 0 6px !important; }
.page-hero p { color: #d8e4ef; max-width: 760px; margin: 0; }

.section-heading { margin: 20px 0 12px; }
.section-heading h2 { margin: 0; }
.section-heading p { color: var(--ink-500); margin: 3px 0 0; font-size: 13px; }
.footer { color: #94a3b8; font-size: 11px; text-align: center; padding-top: 18px; }
</style>
"""


def apply_theme():
    st.markdown(CSS, unsafe_allow_html=True)


def _render_login_gate():
    with st.sidebar:
        st.markdown('<div class="sidebar-brand">🛡️ ReguLens</div>', unsafe_allow_html=True)
        st.markdown('<div class="sidebar-subtitle">Enterprise Compliance Intelligence</div>', unsafe_allow_html=True)
        st.divider()
        st.info("Sign in to access the GRC workspace.")
        st.divider()
        st.caption("REGULENS • V1.0")

    st.markdown("""
    <div class="page-hero">
      <div class="page-hero-label">Enterprise GRC Authentication</div>
      <h1>Sign In to ReguLens</h1>
      <p>Authenticate with your role credentials to access compliance assessments, human reviews, trackers, and governance controls.</p>
    </div>
    """, unsafe_allow_html=True)

    col_form, col_demo = st.columns([1.2, 1])

    with col_form:
        with st.form("regulens_login_form"):
            st.subheader("Account Sign In")
            email = st.text_input("Email", placeholder="name@novacart.example")
            password = st.text_input("Password", type="password", placeholder="Enter password")
            submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)
            if submitted:
                try:
                    data = login_user(email.strip(), password)
                    st.session_state.auth_token = data["access_token"]
                    st.session_state.current_user = data["user"]
                    st.rerun()
                except Exception as error:
                    st.error(f"Sign in failed: {error}")

    with col_demo:
        with st.container(border=True):
            st.subheader("Quick Demo Personas")
            st.caption("1-click sign-in with seeded GRC roles (demo password: `regulens123`).")
            try:
                personas = get_demo_personas().get("personas", [])
            except Exception:
                personas = [
                    {"name": "Aarav Mehta", "email": "aarav.mehta@novacart.example", "role": "Admin"},
                    {"name": "Priya Nair", "email": "priya.nair@novacart.example", "role": "Compliance Officer"},
                    {"name": "Rohan Kulkarni", "email": "rohan.kulkarni@novacart.example", "role": "Reviewer"},
                    {"name": "Kavya Iyer", "email": "kavya.iyer@novacart.example", "role": "Auditor"},
                ]
            for persona in personas:
                label = f"{persona['name']} — {persona['role']}"
                if st.button(label, key=f"demo-login-{persona['email']}", use_container_width=True):
                    try:
                        data = login_user(persona["email"], "regulens123")
                        st.session_state.auth_token = data["access_token"]
                        st.session_state.current_user = data["user"]
                        st.rerun()
                    except Exception as error:
                        st.error(f"Demo login failed: {error}")

    st.stop()


def _render_floating_chatbot(token: str):
    safe_token = json.dumps(token)
    safe_api_url = json.dumps(os.environ.get("REGULENS_CHAT_API_URL", API_BASE_URL))
    st.html(f"""
    <style>
      #rl-chat-fab {{
        position: fixed;
        bottom: 24px;
        right: 24px;
        z-index: 99999;
        width: 56px;
        height: 56px;
        border-radius: 50%;
        border: none;
        background: linear-gradient(135deg, #10243a 0%, #1d4ed8 100%);
        color: #ffffff;
        font-size: 24px;
        cursor: pointer;
        box-shadow: 0 10px 26px rgba(16, 36, 58, 0.28);
        display: flex;
        align-items: center;
        justify-content: center;
        transition: transform 0.15s ease;
      }}
      #rl-chat-fab:hover {{ transform: scale(1.06); }}
      #rl-chat-drawer {{
        position: fixed;
        bottom: 92px;
        right: 24px;
        z-index: 99999;
        width: 380px;
        max-width: calc(100vw - 32px);
        height: 500px;
        max-height: calc(100vh - 120px);
        background: #ffffff;
        border: 1px solid #d5e0ec;
        border-radius: 16px;
        box-shadow: 0 18px 44px rgba(16, 36, 58, 0.22);
        display: none;
        flex-direction: column;
        overflow: hidden;
        font-family: Inter, "Segoe UI", sans-serif;
      }}
      #rl-chat-drawer.open {{ display: flex; }}
      .rl-chat-hdr {{
        background: linear-gradient(118deg, #10243a 0%, #1b4164 68%, #28608a 100%);
        color: #ffffff;
        padding: 12px 14px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        font-size: 13.5px;
        font-weight: 700;
      }}
      .rl-chat-hdr-actions button {{
        background: rgba(255,255,255,0.14);
        border: none;
        color: #ffffff;
        border-radius: 6px;
        padding: 3px 8px;
        margin-left: 4px;
        cursor: pointer;
        font-size: 12px;
      }}
      .rl-chat-scopes {{
        display: flex;
        gap: 6px;
        padding: 8px 10px;
        border-bottom: 1px solid #e6edf5;
        background: #f8fafd;
        overflow-x: auto;
      }}
      .rl-scope-btn {{
        border: 1px solid #cfdbe8;
        background: #ffffff;
        color: #334e68;
        border-radius: 999px;
        padding: 3px 10px;
        font-size: 11.5px;
        font-weight: 600;
        cursor: pointer;
        white-space: nowrap;
      }}
      .rl-scope-btn.active {{
        background: #1d4ed8;
        color: #ffffff;
        border-color: #1d4ed8;
      }}
      #rl-chat-body {{
        flex: 1;
        overflow-y: auto;
        padding: 12px;
        background: #f4f7fb;
        display: flex;
        flex-direction: column;
        gap: 8px;
      }}
      .rl-msg {{
        max-width: 88%;
        padding: 9px 12px;
        border-radius: 12px;
        font-size: 12.5px;
        line-height: 1.45;
        white-space: pre-wrap;
        word-break: break-word;
      }}
      .rl-msg.user {{
        align-self: flex-end;
        background: #1d4ed8;
        color: #ffffff;
        border-bottom-right-radius: 4px;
      }}
      .rl-msg.bot {{
        align-self: flex-start;
        background: #ffffff;
        color: #14283f;
        border: 1px solid #dfe7f1;
        border-bottom-left-radius: 4px;
      }}
      .rl-sources {{
        margin-top: 6px;
        padding-top: 6px;
        border-top: 1px solid #e6edf5;
        font-size: 11px;
        color: #475569;
      }}
      .rl-src-details {{
        margin-top: 6px;
        padding-top: 6px;
        border-top: 1px solid #e6edf5;
        font-size: 11px;
        color: #334e68;
      }}
      .rl-src-details summary {{
        cursor: pointer;
        font-weight: 700;
        color: #1d4ed8;
      }}
      .rl-src-item {{
        margin-top: 5px;
        padding: 5px 7px;
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 6px;
      }}
      .rl-src-snip {{
        color: #475569;
        margin-top: 2px;
        font-size: 10.5px;
      }}
      .rl-starters {{
        display: flex;
        gap: 6px;
        padding: 6px 10px;
        background: #f8fafd;
        border-bottom: 1px solid #e6edf5;
        overflow-x: auto;
      }}
      .rl-starter-btn {{
        border: 1px solid #dbe4f0;
        background: #ffffff;
        color: #1e3a5f;
        border-radius: 8px;
        padding: 4px 8px;
        font-size: 11px;
        font-weight: 600;
        cursor: pointer;
        white-space: nowrap;
      }}
      .rl-starter-btn:hover {{
        background: #eff6ff;
        border-color: #93c5fd;
      }}
      .rl-chat-form {{
        display: flex;
        gap: 6px;
        padding: 10px;
        border-top: 1px solid #e2e8f0;
        background: #ffffff;
      }}
      #rl-chat-input {{
        flex: 1;
        border: 1px solid #cbd8e6;
        border-radius: 8px;
        padding: 8px 10px;
        font-size: 12.5px;
        color: #14283f;
        background: #ffffff;
        outline: none;
      }}
      #rl-chat-send {{
        background: #1d4ed8;
        color: #ffffff;
        border: none;
        border-radius: 8px;
        padding: 8px 13px;
        font-size: 12.5px;
        font-weight: 700;
        cursor: pointer;
      }}
    </style>

    <div id="rl-chat-drawer">
      <div class="rl-chat-hdr">
        <span>🛡️ ReguLens Assistant</span>
        <div class="rl-chat-hdr-actions">
          <button id="rl-clear-btn" type="button" title="Clear chat">Clear</button>
          <button id="rl-close-btn" type="button" title="Close">✕</button>
        </div>
      </div>
      <div class="rl-chat-scopes">
        <button type="button" class="rl-scope-btn active" data-scope="">All Docs</button>
        <button type="button" class="rl-scope-btn" data-scope="internal_policy">Policies</button>
        <button type="button" class="rl-scope-btn" data-scope="audit_evidence">Evidence</button>
        <button type="button" class="rl-scope-btn" data-scope="regulation">Regulations</button>
      </div>
      <div class="rl-starters">
        <button type="button" class="rl-starter-btn" data-q="What is NovaCart's retention schedule for inactive accounts?">Inactive retention?</button>
        <button type="button" class="rl-starter-btn" data-q="What is NovaCart's periodic access review policy?">Access review policy?</button>
        <button type="button" class="rl-starter-btn" data-q="Which regulations have gaps right now?">Current gaps?</button>
      </div>
      <div id="rl-chat-body"></div>
      <form id="rl-chat-form" class="rl-chat-form">
        <input id="rl-chat-input" type="text" placeholder="Ask about NovaCart policies or evidence..." />
        <button id="rl-chat-send" type="submit">Send</button>
      </form>
    </div>
    <button id="rl-chat-fab" type="button" title="ReguLens Assistant">💬</button>

    <script>
      (function() {{
        const TOKEN = {safe_token};
        const API_URL = {safe_api_url};
        const STORAGE_KEY = "regulens_floating_chat_v1";
        const OPEN_KEY = "regulens_floating_chat_open";
        let currentScope = "";

        const drawer = document.getElementById("rl-chat-drawer");
        const fab = document.getElementById("rl-chat-fab");
        const closeBtn = document.getElementById("rl-close-btn");
        const clearBtn = document.getElementById("rl-clear-btn");
        const form = document.getElementById("rl-chat-form");
        const scopeBtns = document.querySelectorAll(".rl-scope-btn");

        function loadMsgs() {{
          try {{
            const raw = sessionStorage.getItem(STORAGE_KEY);
            if (raw) return JSON.parse(raw);
          }} catch (e) {{}}
          return [{{ role: "bot", text: "Hi! Ask me anything about NovaCart's internal policies, audit evidence, or regulations.", sources: [] }}];
        }}

        function saveMsgs(msgs) {{
          try {{ sessionStorage.setItem(STORAGE_KEY, JSON.stringify(msgs.slice(-20))); }} catch (e) {{}}
        }}

        function renderMsgs() {{
          const body = document.getElementById("rl-chat-body");
          if (!body) return;
          const msgs = loadMsgs();
          body.innerHTML = "";
          msgs.forEach(m => {{
            const div = document.createElement("div");
            div.className = "rl-msg " + (m.role === "user" ? "user" : "bot");
            div.textContent = m.text;
            if (m.llm_status) {{
              const metaDiv = document.createElement("div");
              metaDiv.className = "rl-sources";
              metaDiv.textContent = m.llm_status === "ollama" ? "Answered by Ollama (qwen3:4b)" : "Retrieval Fallback";
              div.appendChild(metaDiv);
            }}
            if (m.sources && m.sources.length) {{
              const details = document.createElement("details");
              details.className = "rl-src-details";
              const summary = document.createElement("summary");
              summary.textContent = "View Sources (" + m.sources.length + ")";
              details.appendChild(summary);
              m.sources.forEach(s => {{
                const item = document.createElement("div");
                item.className = "rl-src-item";
                const title = document.createElement("div");
                const confStr = s.confidence != null ? " · " + Math.round(Number(s.confidence) * 100) + "%" : "";
                title.textContent = s.document + (s.control_id ? " (" + s.control_id + ")" : "") + confStr;
                item.appendChild(title);
                if (s.snippet) {{
                  const snip = document.createElement("div");
                  snip.className = "rl-src-snip";
                  snip.textContent = s.snippet;
                  item.appendChild(snip);
                }}
                details.appendChild(item);
              }});
              div.appendChild(details);
            }}
            body.appendChild(div);
          }});
          body.scrollTop = body.scrollHeight;
        }}

        function toggleChat() {{
          if (!drawer) return;
          const isOpen = drawer.classList.toggle("open");
          try {{ sessionStorage.setItem(OPEN_KEY, isOpen ? "1" : "0"); }} catch (e) {{}}
          if (isOpen) renderMsgs();
        }}

        if (fab) fab.addEventListener("click", toggleChat);
        if (closeBtn) closeBtn.addEventListener("click", toggleChat);
        if (clearBtn) clearBtn.addEventListener("click", function() {{
          sessionStorage.removeItem(STORAGE_KEY);
          renderMsgs();
        }});

        scopeBtns.forEach(function(btn) {{
          btn.addEventListener("click", function() {{
            currentScope = btn.getAttribute("data-scope") || "";
            scopeBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
          }});
        }});

        async function sendQuestion(q) {{
          const sendBtn = document.getElementById("rl-chat-send");
          if (!q || (sendBtn && sendBtn.disabled)) return;
          if (sendBtn) {{
            sendBtn.disabled = true;
            sendBtn.textContent = "...";
          }}

          const priorMsgs = loadMsgs();
          const historyPayload = priorMsgs
            .slice(-6)
            .filter(m => m.text && (m.role === "user" || m.role === "bot"))
            .map(m => ({{
              role: m.role === "user" ? "user" : "assistant",
              content: m.text
            }}));

          const msgs = priorMsgs.slice();
          msgs.push({{ role: "user", text: q }});
          msgs.push({{ role: "bot", text: "Searching & thinking...", sources: [] }});
          saveMsgs(msgs);
          renderMsgs();

          try {{
            const res = await fetch(API_URL + "/chat/ask", {{
              method: "POST",
              headers: {{
                "Content-Type": "application/json",
                "Authorization": "Bearer " + TOKEN
              }},
              body: JSON.stringify({{
                question: q,
                document_types: currentScope ? [currentScope] : null,
                top_k: 4,
                history: historyPayload
              }})
            }});
            const data = await res.json();
            msgs.pop();
            if (!res.ok) {{
              msgs.push({{ role: "bot", text: data.detail || "Unable to answer right now.", sources: [] }});
            }} else {{
              msgs.push({{ role: "bot", text: data.answer || "No answer returned.", sources: data.sources || [], llm_status: data.llm_status || "" }});
            }}
          }} catch (err) {{
            msgs.pop();
            msgs.push({{ role: "bot", text: "Connection error reaching ReguLens API.", sources: [] }});
          }} finally {{
            if (sendBtn) {{
              sendBtn.disabled = false;
              sendBtn.textContent = "Send";
            }}
          }}
          saveMsgs(msgs);
          renderMsgs();
        }}

        document.querySelectorAll(".rl-starter-btn").forEach(function(btn) {{
          btn.addEventListener("click", function() {{
            const q = btn.getAttribute("data-q") || "";
            if (q) sendQuestion(q);
          }});
        }});

        if (form) {{
          form.addEventListener("submit", function(e) {{
            e.preventDefault();
            const input = document.getElementById("rl-chat-input");
            const q = (input.value || "").trim();
            if (!q) return;
            input.value = "";
            sendQuestion(q);
          }});
        }}

        if (drawer && sessionStorage.getItem(OPEN_KEY) === "1") {{
          drawer.classList.add("open");
        }}
        renderMsgs();
      }})();
    </script>
    """, unsafe_allow_javascript=True)


def get_current_user():
    return st.session_state.get("current_user")


def require_role(*allowed_roles: str):
    user = get_current_user()
    if not user or user.get("role") not in allowed_roles:
        st.error(f"Access restricted. Required role: {', '.join(allowed_roles)}.")
        st.stop()
    return user


def render_sidebar():
    token = st.session_state.get("auth_token")
    user = st.session_state.get("current_user")
    if not token or not user:
        _render_login_gate()
        return

    role = user.get("role", "Auditor")

    with st.sidebar:
        st.markdown('<div class="sidebar-brand">🛡️ ReguLens</div>', unsafe_allow_html=True)
        st.markdown('<div class="sidebar-subtitle">Enterprise Compliance Intelligence</div>', unsafe_allow_html=True)
        st.divider()

        st.markdown(
            f"""
            <div class="sidebar-user-card">
                <div class="sidebar-user-name">{user.get('name', 'User')}</div>
                <div class="sidebar-user-role">{role}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Sign Out", key="sidebar-signout", use_container_width=True):
            st.session_state.pop("auth_token", None)
            st.session_state.pop("current_user", None)
            st.rerun()

        st.divider()

        st.markdown('<div class="sidebar-section">WORKSPACE</div>', unsafe_allow_html=True)
        st.page_link("Home.py", label="Executive Dashboard", icon="📊")

        st.markdown('<div class="sidebar-section">REGULATORY INTELLIGENCE</div>', unsafe_allow_html=True)
        st.page_link("pages/5_Regulatory_Monitor.py", label="Regulatory Monitor", icon="🏛️")
        st.page_link("pages/6_Regulatory_Library.py", label="Regulatory Library", icon="📚")

        st.markdown('<div class="sidebar-section">POLICY MANAGEMENT</div>', unsafe_allow_html=True)
        st.page_link("pages/1_Documents.py", label="Internal Documents", icon="📁")
        st.page_link("pages/7_Policy_Change_Tracker.py", label="Policy Change Tracker", icon="🔄")

        st.markdown('<div class="sidebar-section">COMPLIANCE OPERATIONS</div>', unsafe_allow_html=True)
        st.page_link("pages/2_Assessments.py", label="Impact Assessments", icon="📋")
        st.page_link("pages/3_Human_Review.py", label="Human Reviews", icon="👤")
        st.page_link("pages/8_Remediation_Tracker.py", label="Remediation Tracker", icon="📝")

        st.markdown('<div class="sidebar-section">REPORTING</div>', unsafe_allow_html=True)
        st.page_link("pages/4_Final_Report.py", label="Assessment Reports", icon="📑")

        if role == "Admin":
            st.markdown('<div class="sidebar-section">ADMINISTRATION</div>', unsafe_allow_html=True)
            st.page_link("pages/9_Organisation_Profile.py", label="Organisation Profile", icon="🏢")
            st.page_link("pages/10_User_Management.py", label="User & Role Management", icon="👥")
            st.page_link("pages/11_Settings.py", label="Settings", icon="⚙️")

        st.divider()
        st.caption("REGULENS • V1.0")

    _render_floating_chatbot(token)
