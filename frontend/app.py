import html
import requests
import streamlit as st


# =========================================================
# CONFIGURATION
# =========================================================

API_URL = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="SupportPilot | Workspace",
    page_icon="💬",
    layout="wide",
    initial_sidebar_state="expanded",
)

REQUEST_TIMEOUT = 30
CHAT_TIMEOUT = 180
UPLOAD_TIMEOUT = 300


# =========================================================
# SESSION STATE
# =========================================================

DEFAULTS = {
    "access_token": None,
    "current_user": None,
    "page": "Dashboard",
    "conversation_id": None,
    "messages": [],
    "conversation_title": "New conversation",
    "loaded_conversation_id": None,
    "show_sources": False,
    "backend_status": None,
    "notice": None,
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


# =========================================================
# API HELPERS
# =========================================================

def get_headers():
    return {"Authorization": f"Bearer {st.session_state.access_token}"}


def api_request(method, endpoint, **kwargs):
    try:
        response = requests.request(
            method,
            f"{API_URL}{endpoint}",
            headers={**get_headers(), **kwargs.pop("headers", {})},
            timeout=kwargs.pop("timeout", REQUEST_TIMEOUT),
            **kwargs,
        )

        if response.status_code == 401:
            logout()
            st.rerun()

        return response

    except requests.exceptions.RequestException as error:
        st.error(f"Unable to connect to SupportPilot: {error}")
        return None


def response_error(response):
    try:
        return response.json().get("detail", response.text)
    except (ValueError, AttributeError):
        return "An unexpected error occurred."


def logout():
    for key, value in DEFAULTS.items():
        st.session_state[key] = value


def set_notice(message, notice_type="success"):
    st.session_state.notice = (notice_type, message)


def display_notice():
    notice = st.session_state.notice
    if notice:
        notice_type, message = notice
        if notice_type == "success":
            st.success(message)
        elif notice_type == "error":
            st.error(message)
        else:
            st.info(message)
        st.session_state.notice = None


# =========================================================
# DATA HELPERS
# =========================================================

def fetch_documents():
    response = api_request("GET", "/documents/")
    if response and response.status_code == 200:
        return response.json().get("documents", [])
    return []


def fetch_conversations():
    response = api_request("GET", "/chat/conversations")
    if response and response.status_code == 200:
        return response.json().get("conversations", [])
    return []


def fetch_tickets():
    response = api_request("GET", "/tickets/")
    if response and response.status_code == 200:
        return response.json().get("tickets", [])
    return []


def load_conversation(conversation_id):
    response = api_request("GET", f"/chat/conversations/{conversation_id}")

    if response and response.status_code == 200:
        data = response.json()
        st.session_state.conversation_id = conversation_id
        st.session_state.conversation_title = data["conversation"]["title"]
        st.session_state.messages = [
            {
                "role": message["role"],
                "content": message["content"],
                "sources": message.get("sources", []),
                "show_sources": False,
            }
            for message in data.get("messages", [])
        ]
        st.session_state.loaded_conversation_id = conversation_id
        return True

    if response is not None:
        st.error(response_error(response))
    return False


def start_new_chat():
    st.session_state.conversation_id = None
    st.session_state.conversation_title = "New conversation"
    st.session_state.messages = []
    st.session_state.loaded_conversation_id = None
    st.session_state.page = "Customer Chat"
    st.rerun()


def create_conversation():
    response = api_request(
        "POST",
        "/chat/conversations",
        json={"title": "New conversation"},
    )
    if response and response.status_code == 200:
        data = response.json()
        st.session_state.conversation_id = data["conversation_id"]
        st.session_state.conversation_title = data["title"]
        st.session_state.loaded_conversation_id = data["conversation_id"]
        st.session_state.messages = []
        return True

    if response is not None:
        st.error(response_error(response))
    return False


def rename_conversation(conversation_id, title):
    response = api_request(
        "PATCH",
        f"/chat/conversations/{conversation_id}",
        json={"title": title},
    )
    if response and response.status_code == 200:
        st.session_state.conversation_title = title
        return True

    if response is not None:
        st.error(response_error(response))
    return False


def delete_conversation(conversation_id):
    response = api_request("DELETE", f"/chat/conversations/{conversation_id}")

    if response and response.status_code == 200:
        if st.session_state.conversation_id == conversation_id:
            st.session_state.conversation_id = None
            st.session_state.conversation_title = "New conversation"
            st.session_state.messages = []
            st.session_state.loaded_conversation_id = None
        return True

    if response is not None:
        st.error(response_error(response))
    return False


def delete_document(document_id):
    response = api_request("DELETE", f"/documents/{document_id}")
    if response and response.status_code == 200:
        return True

    if response is not None:
        st.error(response_error(response))
    return False


# =========================================================
# GLOBAL STYLING
# =========================================================

st.markdown(
    """
<style>
:root {
    --primary: #2449D8;
    --primary-dark: #1B38AD;
    --navy: #111C32;
    --navy-hover: #253956;
    --background: #F5F7FB;
    --surface: #FFFFFF;
    --text: #172033;
    --muted: #475569;
    --border: #CBD5E1;
}

.stApp { background: var(--background); color: var(--text); color-scheme: light; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stMainBlockContainer"] { max-width: 1200px; padding-top: 3rem; padding-bottom: 3rem; }
#MainMenu, footer { visibility: hidden; }

/* ---------- Text: always dark on light surfaces ---------- */
.stApp h1, .stApp h2, .stApp h3, .stApp h4 { color: var(--text); letter-spacing: -0.02em; }
.stApp p, .stApp li, .stApp label, .stApp summary,
.stApp [data-testid="stWidgetLabel"] *,
.stApp [data-testid="stMetricValue"] { color: var(--text); }
.stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stCaptionContainer"] *,
.stApp [data-testid="stMetricLabel"] *, .stApp [data-testid="InputInstructions"],
.stApp [data-testid="stFileUploader"] small { color: var(--muted); opacity: 1; }
[data-testid="stTooltipIcon"] svg { stroke: var(--muted); }

/* ---------- Tabs ---------- */
.stApp [data-baseweb="tab"] p, .stApp [data-testid="stTab"] p { color: var(--muted); font-weight: 600; }
.stApp [aria-selected="true"] p { color: var(--primary); }

/* ---------- Buttons (includes form submit buttons) ---------- */
.stApp button[data-testid^="stBaseButton-secondary"] {
    background: var(--surface); border: 1px solid var(--border); color: var(--text);
}
.stApp button[data-testid^="stBaseButton-primary"] {
    background: var(--primary); border: 1px solid var(--primary); color: #FFFFFF;
}
.stApp button[data-testid^="stBaseButton-secondary"]:hover { background: #EEF2FF; border-color: var(--primary); }
.stApp button[data-testid^="stBaseButton-primary"]:hover { background: var(--primary-dark); }
.stApp button[data-testid^="stBaseButton"] p,
.stApp button[data-testid^="stBaseButton"] span { color: inherit; font-weight: 600; }
.stApp button:disabled { background: #E2E8F0 !important; color: #475569 !important; border-color: #CBD5E1 !important; }
.stApp button:focus-visible { outline: 3px solid #7C9CFF; outline-offset: 2px; }

/* ---------- Inputs, select boxes, dropdowns ---------- */
.stApp [data-baseweb="input"], .stApp [data-baseweb="base-input"],
.stApp [data-baseweb="textarea"], .stApp [data-baseweb="select"] > div {
    background: var(--surface); border-color: var(--border);
}
.stApp [data-baseweb="input"] { border: 1px solid var(--border); }
.stApp [data-baseweb="input"]:focus-within { border-color: var(--primary); }
.stApp input, .stApp textarea, .stApp [data-baseweb="select"] * {
    color: var(--text); -webkit-text-fill-color: var(--text); caret-color: var(--text);
}
.stApp input::placeholder, .stApp textarea::placeholder { color: #64748B; -webkit-text-fill-color: #64748B; opacity: 1; }
.stApp [data-testid="stTextInput"] button { background: var(--surface); color: var(--muted); }
[data-baseweb="popover"] > div, [data-baseweb="popover"] ul { background: #FFFFFF !important; }
[data-baseweb="popover"] li, [data-baseweb="popover"] li * { color: #172033 !important; }
[data-baseweb="popover"] li:hover, [data-baseweb="popover"] li[aria-selected="true"] { background: #EEF2FF !important; }

/* ---------- Cards, chat, uploader ---------- */
[data-testid="stForm"], [data-testid="stMetric"], [data-testid="stExpander"] details,
[data-testid="stChatMessage"] {
    background: var(--surface); border: 1px solid #E2E8F0; border-radius: 12px;
}
[data-testid="stMetric"], [data-testid="stChatMessage"] { padding: 14px 16px; }
.stApp [data-testid="stFileUploader"] section { background: var(--surface); border: 1.5px dashed #94A3B8; border-radius: 12px; }
[data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] { background: var(--background); }
.stApp [data-testid="stChatInput"] > div { background: var(--surface); border: 1px solid #94A3B8; }
.stApp [data-testid="stChatInput"] textarea { background: var(--surface); }

/* ---------- Page headings and custom blocks ---------- */
.hero { background: linear-gradient(115deg, #101B32, #1D3D82); border-radius: 14px; padding: 26px 30px; margin-bottom: 24px; }
.stApp .hero h2 { color: #FFFFFF; font-size: 26px; margin: 0; padding: 0 0 6px; }
.stApp .hero p { color: #E2EAFB; margin: 0; }
.page-title { font-size: 26px; font-weight: 800; color: var(--text); }
.page-subtitle, .section-description { color: var(--muted); font-size: 14px; margin-bottom: 16px; }
.section-heading { font-size: 17px; font-weight: 700; color: var(--text); margin-bottom: 4px; }
.panel { background: var(--surface); border: 1px solid #E2E8F0; border-radius: 12px; padding: 16px; margin-bottom: 12px; }
.file-name { color: var(--text); font-size: 14px; font-weight: 700; overflow-wrap: anywhere; }
.file-meta { color: var(--muted); font-size: 12px; margin-top: 4px; }
.empty-state { background: var(--surface); border: 1px dashed var(--border); border-radius: 12px; text-align: center; padding: 32px 20px; }
.stApp .empty-state p { color: var(--muted); }

/* ---------- Sidebar: light text on navy ---------- */
.stApp [data-testid="stSidebar"], .stApp [data-testid="stSidebarContent"] { background: var(--navy); }
.stApp [data-testid="stSidebar"] p,
.stApp [data-testid="stSidebar"] [data-testid="stCaptionContainer"] * { color: #E2E8F0; }
.stApp [data-testid="stSidebar"] hr { border-color: #2A3B57; }
.stApp [data-testid="stSidebar"] [data-testid="stSidebarHeader"] button,
.stApp [data-testid="stSidebar"] [data-testid="stSidebarHeader"] span { color: #FFFFFF; }
.brand { font-size: 27px; font-weight: 850; color: #FFFFFF; }
.brand span { color: #9BB5FF; }
.stApp [data-testid="stSidebar"] .brand-sub, .stApp [data-testid="stSidebar"] .sidebar-section {
    color: #A9BAD6; font-size: 11px; font-weight: 700; letter-spacing: 1.2px; margin: 8px 0;
}
.stApp [data-testid="stSidebar"] button[data-testid^="stBaseButton-secondary"] {
    background: transparent; border-color: #354C6B; color: #E2E8F0; justify-content: flex-start;
}
.stApp [data-testid="stSidebar"] button[data-testid^="stBaseButton-secondary"]:hover { background: var(--navy-hover); color: #FFFFFF; }
.stApp [data-testid="stSidebar"] button[data-testid^="stBaseButton-primary"] { background: #315EFB; justify-content: flex-start; }

@media (max-width: 768px) {
    [data-testid="stMainBlockContainer"] { padding: 3rem 1rem 2rem; }
    .hero { padding: 20px; }
}
</style>
""",
    unsafe_allow_html=True,
)


# =========================================================
# AUTHENTICATION PAGE
# =========================================================

def show_authentication():
    _, center, _ = st.columns([1, 1.5, 1])

    with center:
        st.markdown(
            """
            <div style="text-align:center; padding:25px 0 15px 0;">
                <div style="font-size:34px;font-weight:850;color:#172033;">
                    Support<span style="color:#315EFB;">Pilot</span>
                </div>
                <div style="font-size:10px;font-weight:800;letter-spacing:2px;color:#475569;">
                    INTELLIGENT SUPPORT PLATFORM
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        login_tab, signup_tab = st.tabs(["Sign in", "Create account"])

        with login_tab:
            st.markdown("### Welcome back")
            st.caption("Sign in to access your support workspace.")

            with st.form("login_form"):
                email = st.text_input("Email address", placeholder="you@example.com")
                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password",
                )
                submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)

            if submitted:
                if not email.strip() or not password:
                    st.error("Please enter your email and password.")
                else:
                    try:
                        with st.spinner("Signing in..."):
                            response = requests.post(
                                f"{API_URL}/auth/login",
                                json={"email": email.strip(), "password": password},
                                timeout=15,
                            )

                        if response.status_code == 200:
                            result = response.json()
                            st.session_state.access_token = result["access_token"]
                            st.session_state.current_user = result["user"]
                            st.session_state.page = "Dashboard"
                            st.rerun()
                        else:
                            st.error(response_error(response))

                    except requests.exceptions.RequestException as error:
                        st.error(f"Backend connection error: {error}")

        with signup_tab:
            st.markdown("### Create your account")
            st.caption("Set up your own private support workspace.")

            with st.form("signup_form"):
                name = st.text_input("Full name", placeholder="Your name")
                email = st.text_input("Email address", placeholder="you@example.com")
                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="At least 8 characters",
                )
                confirm = st.text_input("Confirm password", type="password")
                submitted = st.form_submit_button(
                    "Create account",
                    type="primary",
                    use_container_width=True,
                )

            if submitted:
                if not name.strip() or not email.strip():
                    st.error("Please complete all required fields.")
                elif len(password) < 8:
                    st.error("Password must contain at least 8 characters.")
                elif len(password.encode("utf-8")) > 72:
                    st.error("Password must not exceed 72 bytes.")
                elif password != confirm:
                    st.error("Passwords do not match.")
                else:
                    try:
                        with st.spinner("Creating your account..."):
                            response = requests.post(
                                f"{API_URL}/auth/signup",
                                json={
                                    "name": name.strip(),
                                    "email": email.strip(),
                                    "password": password,
                                },
                                timeout=15,
                            )

                        if response.status_code == 200:
                            result = response.json()
                            st.session_state.access_token = result["access_token"]
                            st.session_state.current_user = result["user"]
                            st.session_state.page = "Dashboard"
                            st.rerun()
                        else:
                            st.error(response_error(response))

                    except requests.exceptions.RequestException as error:
                        st.error(f"Backend connection error: {error}")

        st.markdown(
            "<p style='text-align:center;color:#475569;font-size:12px;margin-top:25px;'>"
            "SupportPilot · Intelligent Support Workspace</p>",
            unsafe_allow_html=True,
        )


# =========================================================
# AUTHENTICATION GATE
# =========================================================

if not st.session_state.access_token:
    show_authentication()
    st.stop()


# =========================================================
# SIDEBAR
# =========================================================

user = st.session_state.current_user or {}

with st.sidebar:
    st.markdown(
        """
        <div class="brand">Support<span>Pilot</span></div>
        <div class="brand-sub">INTELLIGENT SUPPORT PLATFORM</div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="sidebar-section">ACCOUNT</div>',
        unsafe_allow_html=True,
    )

    st.markdown(f"**{html.escape(str(user.get('name', 'User')))}**")
    st.caption(html.escape(str(user.get("email", ""))))

    if st.button("↪  Sign out", use_container_width=True, key="sidebar_signout"):
        logout()
        st.rerun()

    st.divider()

    st.markdown(
        '<div class="sidebar-section">WORKSPACE</div>',
        unsafe_allow_html=True,
    )

    pages = [
        ("Dashboard", "⌂  Dashboard"),
        ("Customer Chat", "◉  Customer Chat"),
        ("My Files", "▤  My Files"),
        (
            "Ticket Management" if st.session_state.current_user.get("role") == "admin" else "My Tickets",
            "▣  " + ("Ticket Management" if st.session_state.current_user.get("role") == "admin" else "My Tickets"),
        ),
    ]

    for page_name, label in pages:
        if st.button(
            label,
            key=f"nav_{page_name}",
            type="primary" if st.session_state.page == page_name else "secondary",
            use_container_width=True,
        ):
            st.session_state.page = page_name
            st.rerun()

    st.divider()

    st.markdown(
        '<div class="sidebar-section">RECENT CONVERSATIONS</div>',
        unsafe_allow_html=True,
    )

    conversations = fetch_conversations()

    if st.button(
        "+ New conversation",
        key="new_conversation",
        use_container_width=True,
        type="primary",
    ):
        start_new_chat()

    if not conversations:
        st.caption("No conversations yet.")
    else:
        for conversation in conversations[:12]:
            conversation_id = conversation["id"]
            title = str(conversation.get("title", "Untitled conversation"))
            label = title[:28] + ("..." if len(title) > 28 else "")
            is_active = st.session_state.conversation_id == conversation_id

            if st.button(
                f"{'●' if is_active else '○'}  {label}",
                key=f"conversation_{conversation_id}",
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                if load_conversation(conversation_id):
                    st.session_state.page = "Customer Chat"
                    st.rerun()

    st.divider()

    st.markdown(
        '<div class="sidebar-section">SYSTEM</div>',
        unsafe_allow_html=True,
    )

    if st.button("Check backend connection", use_container_width=True):
        try:
            response = requests.get(f"{API_URL}/health", timeout=5)
            st.session_state.backend_status = response.status_code == 200
        except requests.exceptions.RequestException:
            st.session_state.backend_status = False

    if st.session_state.backend_status is True:
        st.success("Backend connected")
    elif st.session_state.backend_status is False:
        st.error("Backend unavailable")
    else:
        st.caption("Connection not checked")

    st.divider()
    st.caption("SupportPilot · Version 0.5.0")
    st.caption("Customer support workspace")


# =========================================================
# GLOBAL HERO
# =========================================================

if st.session_state.page == "Dashboard":
    st.markdown(
        """
        <div class="hero">
            <h2>Your intelligent support workspace</h2>
            <p>Manage your documents, explore previous conversations,
            and get answers from your knowledge base.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

display_notice()


# =========================================================
# DASHBOARD PAGE
# =========================================================

if st.session_state.page == "Dashboard":
    st.markdown('<div class="page-title">Dashboard</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-subtitle">Overview of your SupportPilot workspace.</div>',
        unsafe_allow_html=True,
    )

    documents = fetch_documents()
    conversations = fetch_conversations()

    total_documents = len(documents)
    total_conversations = len(conversations)
    total_chunks = sum(document.get("total_chunks", 0) for document in documents)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(
            "Uploaded documents",
            total_documents,
            help="Documents in your personal knowledge base.",
        )
    with col2:
        st.metric(
            "Conversations",
            total_conversations,
            help="Saved customer chat conversations.",
        )
    with col3:
        st.metric(
            "Indexed chunks",
            total_chunks,
            help="Document chunks stored in the vector database.",
        )

    st.divider()
    left, right = st.columns([1.3, 1])

    with left:
        st.markdown(
            '<div class="section-heading">Recent documents</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="section-description">Your recently uploaded knowledge-base files.</div>',
            unsafe_allow_html=True,
        )

        if documents:
            for document in documents[:5]:
                filename = html.escape(str(document.get("original_filename", "Unnamed file")))
                created_at = html.escape(str(document.get("created_at", "")))
                st.markdown(
                    f"""
                    <div class="panel">
                        <div class="file-name">▤ &nbsp; {filename}</div>
                        <div class="file-meta">
                            {document.get("total_chunks", 0)} chunks
                            &nbsp; · &nbsp; {created_at}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.info("You haven't uploaded any documents yet.")

        if st.button("Manage my files →", use_container_width=True):
            st.session_state.page = "My Files"
            st.rerun()

    with right:
        st.markdown(
            '<div class="section-heading">Recent conversations</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="section-description">Continue where you left off.</div>',
            unsafe_allow_html=True,
        )

        if conversations:
            for conversation in conversations[:5]:
                title = html.escape(str(conversation.get("title", "Untitled conversation")))
                st.markdown(
                    f"""
                    <div class="panel">
                        <div class="file-name">◉ &nbsp; {title}</div>
                        <div class="file-meta">
                            {conversation.get("message_count", 0)} messages
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                if st.button(
                    "Open conversation",
                    key=f"dashboard_open_{conversation['id']}",
                    use_container_width=True,
                ):
                    if load_conversation(conversation["id"]):
                        st.session_state.page = "Customer Chat"
                        st.rerun()
        else:
            st.info("Your conversation history will appear here.")

        if st.button("Open customer chat →", use_container_width=True):
            st.session_state.page = "Customer Chat"
            st.rerun()

    st.divider()
    st.markdown(
        '<div class="section-heading">Get started</div>',
        unsafe_allow_html=True,
    )

    action1, action2 = st.columns(2)
    with action1:
        with st.container(border=True):
            st.markdown("### Upload knowledge")
            st.write(
                "Add your PDF, DOCX or TXT documents to your personal knowledge base."
            )
            if st.button(
                "Upload a document",
                key="dashboard_upload",
                use_container_width=True,
            ):
                st.session_state.page = "My Files"
                st.rerun()

    with action2:
        with st.container(border=True):
            st.markdown("### Ask a question")
            st.write(
                "Start a conversation and get answers from your uploaded documentation."
            )
            if st.button(
                "Start chatting",
                key="dashboard_chat",
                use_container_width=True,
            ):
                start_new_chat()


# =========================================================
# MY FILES PAGE
# =========================================================

elif st.session_state.page == "My Files":
    st.markdown('<div class="page-title">My Files</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-subtitle">Upload, view and manage your personal knowledge-base documents.</div>',
        unsafe_allow_html=True,
    )
    st.divider()
    st.markdown("### Upload a new document")

    uploaded_file = st.file_uploader(
        "Choose a document",
        type=["pdf", "docx", "txt"],
        help="PDF, DOCX and TXT files. Maximum size: 10 MB.",
        key="customer_file_uploader",
    )

    if uploaded_file:
        st.info(
            f"Selected: {uploaded_file.name} "
            f"({uploaded_file.size / 1024:.1f} KB)"
        )

    if st.button(
        "Upload and process",
        disabled=uploaded_file is None,
        use_container_width=True,
        key="upload_document_button",
    ):
        try:
            with st.spinner("Processing document and generating embeddings..."):
                files = {
                    "file": (
                        uploaded_file.name,
                        uploaded_file.getvalue(),
                        uploaded_file.type,
                    )
                }
                response = api_request(
                    "POST",
                    "/documents/upload",
                    files=files,
                    timeout=UPLOAD_TIMEOUT,
                )

            if response and response.status_code == 200:
                data = response.json()
                document = data.get("document", {})
                set_notice(
                    f"{document.get('original_filename', uploaded_file.name)} uploaded successfully."
                )
                st.rerun()
            elif response is not None:
                st.error(f"Upload failed: {response_error(response)}")

        except requests.exceptions.RequestException as error:
            st.error(f"Upload error: {error}")

    st.divider()
    st.markdown("### Your documents")
    documents = fetch_documents()

    if documents:
        search_query = st.text_input(
            "Search files",
            placeholder="Search by filename...",
            key="file_search",
        )

        filtered_documents = [
            document
            for document in documents
            if search_query.lower()
            in str(document.get("original_filename", "")).lower()
        ]

        st.caption(
            f"Showing {len(filtered_documents)} of {len(documents)} documents"
        )

        for document in filtered_documents:
            document_id = document["id"]

            with st.container(border=True):
                file_col, meta_col, action_col = st.columns([4, 2, 1])

                with file_col:
                    st.markdown(
                        f"**▤ {html.escape(str(document.get('original_filename', 'Unnamed file')))}**"
                    )
                    st.caption(
                        f"Uploaded: {document.get('created_at', 'Unknown date')}"
                    )

                with meta_col:
                    st.metric("Chunks", document.get("total_chunks", 0))

                with action_col:
                    if st.button(
                        "Delete",
                        key=f"delete_file_{document_id}",
                        type="secondary",
                        use_container_width=True,
                    ):
                        st.session_state[f"confirm_file_{document_id}"] = True

                if st.session_state.get(f"confirm_file_{document_id}", False):
                    st.warning(
                        f"Are you sure you want to delete "
                        f"{document.get('original_filename', 'this file')}? "
                        "This also removes its indexed chunks."
                    )

                    confirm_col, cancel_col = st.columns(2)
                    with confirm_col:
                        if st.button(
                            "Yes, delete file",
                            key=f"confirm_delete_{document_id}",
                            type="primary",
                            use_container_width=True,
                        ):
                            if delete_document(document_id):
                                st.session_state.pop(
                                    f"confirm_file_{document_id}", None
                                )
                                set_notice("Document deleted successfully.")
                                st.rerun()

                    with cancel_col:
                        if st.button(
                            "Cancel",
                            key=f"cancel_delete_{document_id}",
                            use_container_width=True,
                        ):
                            st.session_state.pop(
                                f"confirm_file_{document_id}", None
                            )
                            st.rerun()

    else:
        st.markdown(
            """
            <div class="empty-state">
                <h3>Your knowledge base is empty</h3>
                <p>Upload your first document to start using SupportPilot.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )


# =========================================================

# =========================================================
# TICKET MANAGEMENT PAGE
# =========================================================

elif st.session_state.page in ("Ticket Management", "My Tickets"):
    is_admin = st.session_state.current_user.get("role") == "admin"
    st.markdown(
        '<div class="page-title">' + ("Ticket Management" if is_admin else "My Tickets") + '</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="page-subtitle">Track support requests and monitor their progress.</div>',
        unsafe_allow_html=True,
    )

    tickets = fetch_tickets()

    if is_admin:
        metrics_response = api_request("GET", "/tickets/metrics")
        if metrics_response and metrics_response.status_code == 200:
            metrics = metrics_response.json()
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total tickets", metrics["total"])
            c2.metric("Open", metrics["open"])
            c3.metric("In progress", metrics["in_progress"])
            c4.metric("Solved", metrics["solved"])
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("My tickets", len(tickets))
        c2.metric("Open", sum(t["status"] == "Open" for t in tickets))
        c3.metric("In progress", sum(t["status"] == "In-Progress" for t in tickets))
        c4.metric("Solved", sum(t["status"] == "Solved" for t in tickets))

    st.divider()
    st.markdown("### Support tickets")

    if not tickets:
        st.info("No tickets yet. A ticket is created when SupportPilot cannot find a reliable answer.")
    else:
        status_filter = st.selectbox(
            "Filter by status",
            ["All", "Open", "In-Progress", "Waiting for User", "Solved", "Closed"],
            key="ticket_status_filter",
        )
        priority_filter = st.selectbox(
            "Filter by priority",
            ["All", "Low", "Medium", "High", "Urgent"],
            key="ticket_priority_filter",
        )

        visible = [
            t for t in tickets
            if (status_filter == "All" or t.get("status") == status_filter)
            and (priority_filter == "All" or t.get("priority") == priority_filter)
        ]

        st.caption(f"Showing {len(visible)} of {len(tickets)} tickets")

        for ticket in visible:
            ticket_id = ticket["id"]
            number = ticket.get("ticket_number") or f"Ticket #{ticket_id}"
            with st.container(border=True):
                left, right = st.columns([3, 1])
                with left:
                    st.markdown(f"### {html.escape(str(number))}")
                    st.markdown(f"**{html.escape(str(ticket.get('subject', 'Support request')))}**")
                with right:
                    st.caption(str(ticket.get("created_at", "")))
                    st.write(ticket.get("status", "Open"))

                st.write(ticket.get("description", ""))
                d1, d2, d3 = st.columns(3)
                d1.caption(f"Category: {ticket.get('category', 'General')}")
                d2.caption(f"Priority: {ticket.get('priority', 'Medium')}")
                if is_admin:
                    d3.caption(f"Customer: {ticket.get('customer_name', 'Unknown')}")
                    st.caption(f"Email: {ticket.get('customer_email', '')}")

                    statuses = ["Open", "In-Progress", "Waiting for User", "Solved", "Closed"]
                    priorities = ["Low", "Medium", "High", "Urgent"]
                    current_status = ticket.get("status", "Open")
                    current_priority = ticket.get("priority", "Medium")
                    e1, e2, e3 = st.columns([2, 2, 1])
                    with e1:
                        new_status = st.selectbox(
                            "Status", statuses,
                            index=statuses.index(current_status) if current_status in statuses else 0,
                            key=f"ticket_status_{ticket_id}",
                        )
                    with e2:
                        new_priority = st.selectbox(
                            "Priority", priorities,
                            index=priorities.index(current_priority) if current_priority in priorities else 1,
                            key=f"ticket_priority_{ticket_id}",
                        )
                    with e3:
                        st.write("")
                        st.write("")
                        if st.button("Save", key=f"save_ticket_{ticket_id}", use_container_width=True):
                            response = api_request(
                                "PATCH", f"/tickets/{ticket_id}",
                                json={"status": new_status, "priority": new_priority},
                            )
                            if response and response.status_code == 200:
                                set_notice(f"{number} updated successfully.")
                                st.rerun()
                            elif response is not None:
                                st.error(response_error(response))

                    with st.expander("View conversation history"):
                        detail = api_request("GET", f"/tickets/{ticket_id}")
                        if detail and detail.status_code == 200:
                            history = detail.json()["ticket"].get("conversation_messages", [])
                            if history:
                                for msg in history:
                                    st.markdown(f"**{msg.get('role', '').title()}:** {msg.get('content', '')}")
                                    st.caption(msg.get("created_at", ""))
                            else:
                                st.caption("No conversation history available.")
                else:
                    f1, f2 = st.columns(2)
                    with f1:
                        if st.button("👍 Helpful", key=f"ticket_up_{ticket_id}"):
                            response = api_request(
                                "POST", f"/tickets/{ticket_id}/feedback",
                                json={"feedback": "up"},
                            )
                            if response and response.status_code == 200:
                                set_notice("Thank you for your feedback.")
                                st.rerun()
                            elif response is not None:
                                st.error(response_error(response))
                    with f2:
                        if st.button("👎 Not resolved", key=f"ticket_down_{ticket_id}"):
                            response = api_request(
                                "POST", f"/tickets/{ticket_id}/feedback",
                                json={"feedback": "down"},
                            )
                            if response and response.status_code == 200:
                                set_notice("Ticket reopened for further support.", "info")
                                st.rerun()
                            elif response is not None:
                                st.error(response_error(response))


# CUSTOMER CHAT PAGE
# =========================================================

elif st.session_state.page == "Customer Chat":
    st.markdown(
        '<div class="page-title">Customer Chat</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="page-subtitle">Ask questions using your uploaded knowledge-base documents.</div>',
        unsafe_allow_html=True,
    )

    current_id = st.session_state.conversation_id

    if current_id is not None:
        conversations = fetch_conversations()
        current_conversation = next(
            (item for item in conversations if item["id"] == current_id),
            None,
        )
        if current_conversation:
            st.session_state.conversation_title = current_conversation["title"]

    title_col, action_col = st.columns([4, 1])
    with title_col:
        st.markdown(
            f"**{html.escape(str(st.session_state.conversation_title))}**"
        )
    with action_col:
        if st.button("+ New chat", use_container_width=True):
            start_new_chat()

    if current_id is not None:
        with st.expander("Conversation settings"):
            rename_col, delete_col = st.columns(2)

            with rename_col:
                new_title = st.text_input(
                    "Conversation title",
                    value=st.session_state.conversation_title,
                    key=f"rename_input_{current_id}",
                )
                if st.button(
                    "Save title",
                    key=f"rename_button_{current_id}",
                    use_container_width=True,
                ):
                    if new_title.strip():
                        if rename_conversation(current_id, new_title.strip()):
                            set_notice("Conversation renamed successfully.")
                            st.rerun()
                    else:
                        st.error("Title cannot be empty.")

            with delete_col:
                st.write("Delete this conversation permanently.")
                if st.button(
                    "Delete conversation",
                    key=f"delete_conversation_{current_id}",
                    use_container_width=True,
                ):
                    st.session_state.confirm_delete_conversation = True

                if st.session_state.get("confirm_delete_conversation", False):
                    st.warning("This action cannot be undone.")

                    if st.button(
                        "Confirm deletion",
                        key=f"confirm_conversation_delete_{current_id}",
                        type="primary",
                        use_container_width=True,
                    ):
                        if delete_conversation(current_id):
                            st.session_state.confirm_delete_conversation = False
                            set_notice("Conversation deleted.")
                            st.rerun()

                    if st.button(
                        "Cancel",
                        key=f"cancel_conversation_delete_{current_id}",
                        use_container_width=True,
                    ):
                        st.session_state.confirm_delete_conversation = False
                        st.rerun()

    st.divider()

    if not st.session_state.messages:
        st.markdown(
            """
            <div class="empty-state">
                <h3>How can I help you today?</h3>
                <p>
                    Ask a technical question about your uploaded documents.
                    SupportPilot will search your knowledge base for relevant information.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("#### Suggested questions")
        suggestion1, suggestion2 = st.columns(2)

        with suggestion1:
            if st.button(
                "What information is available in my documents?",
                use_container_width=True,
            ):
                st.session_state.pending_question = (
                    "What information is available in my documents?"
                )
                st.rerun()

        with suggestion2:
            if st.button(
                "What are the support working hours?",
                use_container_width=True,
            ):
                st.session_state.pending_question = (
                    "What are the support working hours?"
                )
                st.rerun()

    for index, message in enumerate(st.session_state.messages):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

            if message["role"] == "assistant" and message.get("show_sources"):
                sources = message.get("sources", [])
                if sources:
                    with st.expander("Source documents", expanded=True):
                        for source in sources:
                            st.markdown(
                                f"**{html.escape(str(source.get('title', 'Document')))}**"
                            )
                            st.caption(
                                source.get(
                                    "original_filename",
                                    source.get("filename", ""),
                                )
                            )
                else:
                    st.caption(
                        "Source details are not available for this response."
                    )

            elif message["role"] == "assistant" and message.get("sources"):
                if st.button("Show sources", key=f"show_sources_{index}"):
                    st.session_state.messages[index]["show_sources"] = True
                    st.rerun()

    pending_question = st.session_state.pop("pending_question", None)
    question = st.chat_input("Ask your support question...")

    if pending_question:
        question = pending_question

    if question:
        question = question.strip()

        if question:
            st.session_state.messages.append(
                {
                    "role": "user",
                    "content": question,
                    "sources": [],
                    "show_sources": False,
                }
            )

            payload = {
                "question": question,
                "conversation_id": st.session_state.conversation_id,
            }

            try:
                with st.spinner(
                    "Searching your knowledge base and generating an answer..."
                ):
                    response = api_request(
                        "POST",
                        "/chat/ask",
                        json=payload,
                        timeout=CHAT_TIMEOUT,
                    )

                if response and response.status_code == 200:
                    data = response.json()
                    st.session_state.conversation_id = data["conversation_id"]
                    st.session_state.loaded_conversation_id = data["conversation_id"]

                    st.session_state.messages.append(
                        {
                            "role": "assistant",
                            "content": data.get(
                                "answer", "No answer was returned."
                            ),
                            "sources": data.get("sources", []),
                            "show_sources": False,
                        }
                    )

                    updated_conversations = fetch_conversations()
                    matching = next(
                        (
                            item
                            for item in updated_conversations
                            if item["id"] == data["conversation_id"]
                        ),
                        None,
                    )
                    if matching:
                        st.session_state.conversation_title = matching["title"]

                elif response is not None:
                    st.session_state.messages.append(
                        {
                            "role": "assistant",
                            "content": f"Request failed: {response_error(response)}",
                            "sources": [],
                            "show_sources": False,
                        }
                    )
                else:
                    st.session_state.messages.append(
                        {
                            "role": "assistant",
                            "content": (
                                "Unable to connect to the backend. Please try again."
                            ),
                            "sources": [],
                            "show_sources": False,
                        }
                    )

            except requests.exceptions.RequestException as error:
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": f"Connection error: {error}",
                        "sources": [],
                        "show_sources": False,
                    }
                )

            st.rerun()
