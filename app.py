import os
import html
import hashlib
import uuid

import pandas as pd
import requests
import streamlit as st
import plotly.express as px

from contextlib import closing
from dotenv import load_dotenv

from database import get_connection
from agent import CedarTechAgent
from voice import transcribe_audio
from admin_ui import render_administration_page
from evaluation_ui import render_evaluation_page
from v2_ui import authenticate_ui, render_business

from monitoring import (
    initialize_monitoring,
    log_agent_turn,
    get_metrics,
    get_logs,
    get_tool_statistics,
    get_latency_history,
    get_error_statistics,
    get_support_tickets
)


load_dotenv()


# ==================================================
# 1. PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="CedarTech AI Assistant",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)


# Shared visual theme for Plotly figures.
import plotly.io as pio
from copy import deepcopy
cedar_template = deepcopy(pio.templates["plotly_dark"])
cedar_template.layout.update(paper_bgcolor="#111D32", plot_bgcolor="#111D32",
    font=dict(color="#E2E8F0"), colorway=["#22D3EE", "#14B8A6", "#818CF8", "#FBBF24", "#FB7185"],
    xaxis=dict(gridcolor="#263A50"), yaxis=dict(gridcolor="#263A50"))
pio.templates["cedartech_dark"] = cedar_template
pio.templates.default = "cedartech_dark"

API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "http://127.0.0.1:8000"
)


# ==================================================
# 2. INITIALIZE PERSISTENT MONITORING
# ==================================================

@st.cache_resource
def setup_monitoring():

    initialize_monitoring()

    return True


try:

    setup_monitoring()

except Exception:

    st.error(
        "Monitoring database initialization failed. "
        "Run python monitoring.py and try again."
    )

    st.stop()


# ==================================================
# 3. CUSTOM DESIGN
# ==================================================

st.markdown(
    """
    <style>
    .stApp {background: radial-gradient(ellipse at 90% 0%, #142b42 0%, transparent 42%), #080F1E;}
    [data-testid="stHeader"] {background: #080F1E;}
    [data-testid="stSidebar"] {background: linear-gradient(180deg,#111D32,#0A1425); border-right:1px solid #263A50;}
    [data-testid="stSidebar"] h1 {color:#22D3EE; letter-spacing:-1px;}
    .block-container {padding-top: 3rem; max-width: 1440px;}
    .main-header {background: linear-gradient(115deg,#111D32,#12394B); border:1px solid #28536A; border-left:4px solid #22D3EE; padding:28px; border-radius:18px; margin-bottom:24px; box-shadow:0 12px 36px #0003;}
    .main-header::before {content:'CEDARTECH / INTELLIGENCE PLATFORM'; color:#67E8F9; font-size:11px; font-weight:700; letter-spacing:2px; display:block; margin-bottom:12px;}
    .main-header h1 {color:#F1F5F9; margin:0; font-size:32px; letter-spacing:-.8px;}
    .main-header p {color:#B5CADB; margin:8px 0 0;}
    .customer-card {background:#14283C; color:#E2E8F0; padding:16px; border-radius:12px; margin-bottom:15px; border:1px solid #29475B; border-left:3px solid #14B8A6;}
    .status-online {color:#5EEAD4; font-weight:700;}
    .status-offline {color:#FDA4AF; font-weight:700;}
    [data-testid="stChatMessage"] {background:#111D32; border:1px solid #263A50; border-radius:16px; padding:16px; margin-bottom:10px;}
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {background:#123047; border-color:#28536A;}
    [data-testid="stMetric"] {background:linear-gradient(145deg,#15243A,#101B2D); padding:18px; border-radius:14px; border:1px solid #2A4057; border-top:2px solid #22D3EE;}
    [data-testid="stMetricValue"] {color:#67E8F9; font-weight:650;}
    [data-testid="stMetricLabel"] {color:#C0D1E2;}
    [data-testid="stButton"] button, [data-testid="stDownloadButton"] button, [data-testid="stFormSubmitButton"] button {border-radius:10px; transition:border-color .15s, box-shadow .15s;}
    [data-testid="stButton"] button:hover, [data-testid="stDownloadButton"] button:hover {border-color:#22D3EE; box-shadow:0 0 14px #22D3EE22;}
    button[kind="primary"] {color:#080F1E !important; font-weight:650;}
    [data-testid="stForm"], [data-testid="stExpander"] {border:1px solid #2A4057; border-radius:14px; background:#111D32;}
    [data-testid="stTabs"] [role="tablist"] {gap:12px;}
    [data-testid="stTabs"] [aria-selected="true"] {color:#67E8F9;}
    [data-testid="stSidebar"] [role="radiogroup"] label {padding:8px 10px; border-radius:9px;}
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {background:#16364A;}
    [data-testid="stCaptionContainer"] {color:#A8BDD0;}
    [data-testid="stChatInput"] {border-radius:14px;}
    </style>
    """,
    unsafe_allow_html=True
)


# ==================================================
# 4. REUSABLE HEADER
# ==================================================

def render_header(title, subtitle):

    st.markdown(
        f"""
        <div class="main-header">
            <h1>{html.escape(title)}</h1>
            <p>{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True
    )


# ==================================================
# 5. CUSTOMER INFORMATION
# ==================================================

def load_customers():

    with closing(get_connection()) as conn:

        customers = conn.execute(
            """
            SELECT customer_id, name
            FROM customers
            ORDER BY customer_id
            """
        ).fetchall()

    return [
        dict(customer)
        for customer in customers
    ]


# ==================================================
# 6. BACKEND HEALTH CHECK
# ==================================================

def check_backend():

    try:

        response = requests.get(
            f"{API_BASE_URL}/health",
            timeout=2
        )

        return (
            response.status_code == 200
            and response.json().get("status") == "online"
        )

    except (
        requests.RequestException,
        ValueError
    ):

        return False


# ==================================================
# 7. SESSION INITIALIZATION
# ==================================================

WELCOME_MESSAGE = (
    "Welcome to CedarTech Electronics! 👋\n\n"
    "I'm your AI customer support assistant. "
    "I can help you with:\n\n"
    "- Product availability and prices\n"
    "- Order tracking\n"
    "- Promotions and discounts\n"
    "- Returns and warranty policies\n"
    "- Damaged products and human support\n\n"
    "How can I assist you today?"
)


def clear_voice_draft():
    # Rotate widget keys rather than modifying instantiated widgets.
    for key in list(st.session_state.keys()):
        if key in ("voice_result", "voice_digest", "voice_generation"):
            del st.session_state[key]
    st.session_state.voice_generation = uuid.uuid4().hex


def initialize_session(customer_id):

    clear_voice_draft()

    st.session_state.agent = CedarTechAgent(
        customer_id=customer_id
    )

    st.session_state.current_customer = customer_id

    st.session_state.messages = [
        {
            "role": "assistant",
            "content": WELCOME_MESSAGE
        }
    ]

    st.session_state.latest_trace = []

    st.session_state.turn_count = 0

    st.session_state.total_tokens = 0

    st.session_state.response_times = []

    st.session_state.guardrail_count = 0

    st.session_state.conflict_count = 0

    st.session_state.ticket_count = 0

    st.session_state.latest_usage = {}

    st.session_state.latest_request_id = None

    st.session_state.logging_warning = None


# ==================================================
# 8. CLASSIFY REQUEST OUTCOME
# ==================================================

def classify_request_outcome(answer):

    # These messages are deterministic fallbacks
    # returned by the existing agent implementation.

    if answer.startswith(
        "The AI service is temporarily unavailable."
    ):

        return "FAILED", "AI_SERVICE_UNAVAILABLE"

    if answer.startswith(
        "I could not complete your request "
        "within the allowed execution limit."
    ):

        return "FAILED", "EXECUTION_LIMIT"

    if answer.startswith(
        "I could not verify that the ticket was created."
    ):

        return "FAILED", "TICKET_SUBMISSION_UNVERIFIED"

    if answer.startswith(
        "The support ticket could not be submitted"
    ):

        return "FAILED", "TICKET_VALIDATION_ERROR"

    return "COMPLETED", None


# ==================================================
# 9. PROCESS CUSTOMER MESSAGES
# ==================================================

def process_message(message):

    message = message.strip()

    if not message:

        return

    st.session_state.messages.append(
        {
            "role": "user",
            "content": message
        }
    )

    with st.spinner(
        "CedarTech Assistant is processing your request..."
    ):

        answer = st.session_state.agent.chat(
            message
        )

    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": answer
        }
    )

    # Capture the latest execution trace

    trace = list(
        st.session_state.agent.trace
    )

    st.session_state.latest_trace = trace

    # Update session statistics

    st.session_state.turn_count += 1

    response_time = (
        st.session_state.agent.last_response_time
    )

    st.session_state.response_times.append(
        response_time
    )

    usage = (
        st.session_state.agent.last_usage
        or {}
    )

    st.session_state.latest_usage = usage

    st.session_state.total_tokens += (
        usage.get("total_tokens", 0)
    )

    for entry in trace:

        if entry.get("guardrail_triggered"):

            st.session_state.guardrail_count += 1

        if entry.get("data_conflict"):

            st.session_state.conflict_count += 1

        if (
            entry.get("tool") == "create_support_ticket"
            and entry.get("success")
        ):

            st.session_state.ticket_count += 1

    # ==============================================
    # PERSISTENT RUNTIME LOGGING
    # ==============================================

    outcome, error_type = classify_request_outcome(
        answer
    )

    st.session_state.latest_request_id = None

    st.session_state.logging_warning = None

    try:

        request_id = log_agent_turn(
            trace=trace,
            response_time=response_time,
            usage=usage,
            outcome=outcome,
            error_type=error_type
        )

        st.session_state.latest_request_id = (
            request_id
        )

    except Exception as error:

        # A monitoring failure must not erase
        # the customer response.

        st.session_state.logging_warning = (
            "The latest runtime event could not be "
            "fully saved to the monitoring database."
        )

        print(
            "Monitoring error:",
            type(error).__name__
        )


# ==================================================
# 10. LOAD DEMO CUSTOMERS
# ==================================================

try:

    customers = load_customers()

except Exception:

    st.error(
        "The CedarTech database could not be loaded. "
        "Make sure database.py has been executed."
    )

    st.stop()


if not customers:

    st.error("No demo customers were found.")

    st.stop()


identity = authenticate_ui()
if identity and identity["role"] not in ("admin", "support"):
    customers = [c for c in customers if c["customer_id"] == identity["sub"]]

if not customers:
    st.error("No authorized customer records found.")
    st.stop()

customer_options = {

    f"{customer['name']} ({customer['customer_id']})":
        customer

    for customer in customers
}


# ==================================================
# 11. SIDEBAR
# ==================================================

with st.sidebar:

    st.title("CedarTech")

    st.caption(
        "Intelligent Customer Support"
    )

    st.divider()

    st.subheader("Agent Assist" if identity and identity["role"] in ("admin", "support") else "Authenticated Customer" if identity else "Demo Customer")
    if identity:
        st.caption(f"Signed in as: {identity.get('actor', identity['role'])} ({identity['role']})")
        if identity["role"] in ("admin", "support"):
            st.caption("Select a customer to assist. Switching starts a new conversation.")

    selected_customer = st.selectbox(
        "Select customer identity",
        options=list(customer_options.keys())
    )

    customer = customer_options[
        selected_customer
    ]

    customer_id = customer["customer_id"]

    # Initialize or switch customer session

    if (
        "agent" not in st.session_state
        or st.session_state.get("current_customer")
        != customer_id
        or "latest_request_id" not in st.session_state
    ):

        try:

            initialize_session(customer_id)

        except ValueError as error:

            st.error(str(error))

            st.stop()

    st.markdown(
        f"""
        <div class="customer-card">
            <b>{html.escape(customer['name'])}</b>
            <br>
            Customer ID: {html.escape(customer_id)}
            <br>
            {"Authenticated session" if identity else "Demo session"}
        </div>
        """,
        unsafe_allow_html=True
    )

    st.caption(
        "Authenticated local prototype." if identity else "Simulated identity selection for academic demonstration only."
    )

    st.divider()

    st.subheader("Navigation")

    pages = ["Customer Support", "Execution Monitor", "Operations Dashboard", "Administration & Control", "Evaluation Results", "Enterprise Readiness"]
    if identity and identity["role"] != "admin":
        pages = ["Customer Support"]
    page = st.radio(
        "Application section",
        pages,
        label_visibility="collapsed"
    )

    st.divider()

    st.subheader("System Status")

    backend_online = check_backend()

    if backend_online:

        st.markdown(
            '<span class="status-online">'
            '● Company API Online'
            '</span>',
            unsafe_allow_html=True
        )

    else:

        st.markdown(
            '<span class="status-offline">'
            '● Company API Offline'
            '</span>',
            unsafe_allow_html=True
        )

    st.caption(
        f"Model: {os.getenv('GEMINI_MODEL', 'Not configured')}"
    )

    st.caption(
        "Persistent monitoring enabled"
    )

    st.divider()

    if st.button(
        "＋ New Conversation",
        use_container_width=True
    ):

        initialize_session(customer_id)

        st.rerun()

    st.caption(
        "CedarTech AI Agent v2.0"
    )

    st.caption(
        "Academic prototype — synthetic data"
    )


# ==================================================
# 12. CUSTOMER SUPPORT PAGE
# ==================================================

if page != "Customer Support":
    clear_voice_draft()

if page == "Customer Support":

    render_header(
        "CedarTech Assistant",
        "Smart assistance. Verified information. "
        "Reliable customer support."
    )

    if not backend_online:

        st.warning(
            "Company services are currently unavailable. "
            "Policy assistance may still be available."
        )

    # Quick actions

    st.caption("QUICK ACTIONS")

    col1, col2, col3, col4 = st.columns(4)

    quick_message = None

    with col1:

        if st.button(
            "📦 Track Order",
            use_container_width=True
        ):

            quick_message = (
                "I would like to track my order."
            )

    with col2:

        if st.button(
            "📱 Find Product",
            use_container_width=True
        ):

            quick_message = (
                "What smartphones do you sell?"
            )

    with col3:

        if st.button(
            "↩️ Returns",
            use_container_width=True
        ):

            quick_message = (
                "What is your return policy?"
            )

    with col4:

        if st.button(
            "🎧 Human Support",
            use_container_width=True
        ):

            quick_message = (
                "I would like assistance from "
                "a human support representative."
            )

    st.divider()

    # Display conversation

    for message in st.session_state.messages:

        avatar = (
            "👤"
            if message["role"] == "user"
            else "🤖"
        )

        with st.chat_message(
            message["role"],
            avatar=avatar
        ):

            st.markdown(message["content"])

    # Human confirmation

    pending_ticket = (
        st.session_state.agent.pending_ticket
    )

    confirmation_message = None

    if pending_ticket:

        st.warning(
            "Human support ticket awaiting confirmation"
        )

        with st.container(border=True):

            st.write(
                "**Issue:**",
                pending_ticket["issue_type"]
            )

            st.write(
                "**Description:**",
                pending_ticket["description"]
            )

            st.write(
                "**Escalation reason:**",
                pending_ticket["escalation_reason"]
            )

            st.write(
                "**Order:**",
                pending_ticket.get("order_id")
                or "Not specified"
            )

            st.caption(
                "Submitting a ticket does not approve "
                "a refund, return or replacement."
            )

            confirm_col, cancel_col = st.columns(2)

            with confirm_col:

                if st.button(
                    "Confirm Support Ticket",
                    type="primary",
                    use_container_width=True
                ):

                    confirmation_message = (
                        "CONFIRM TICKET"
                    )

            with cancel_col:

                if st.button(
                    "Cancel Ticket",
                    use_container_width=True
                ):

                    confirmation_message = (
                        "CANCEL TICKET"
                    )

    # Voice input: a reviewed transcript follows the normal agent pipeline.
    voice_message = None
    if "voice_generation" not in st.session_state:
        clear_voice_draft()
    generation = st.session_state.voice_generation
    with st.expander("🎙️ Voice message · English / Arabic", expanded=False):
        st.caption("Maximum 60 seconds / 10 MB. Audio is sent to Gemini for transcription only when you select Transcribe. Avoid sensitive information. Review the text before sending.")
        audio = st.audio_input("Record your message", key=f"voice_audio_{generation}")
        if audio is not None:
            audio_bytes = audio.getvalue()
            digest = hashlib.sha256(audio_bytes).hexdigest()
            if st.session_state.get("voice_digest") != digest:
                st.session_state.pop("voice_result", None)
                st.session_state.voice_digest = digest
            if st.button("Transcribe voice message", key=f"voice_transcribe_{generation}", type="primary"):
                with st.spinner("Transcribing your recording..."):
                    st.session_state.voice_result = transcribe_audio(audio_bytes)
                st.session_state.pop(f"voice_edit_{generation}_{digest}", None)
            result = st.session_state.get("voice_result")
            if result:
                if result.get("success"):
                    st.caption(f"Recording: {result['duration']}s · Transcription: {result['response_time']}s · Reported tokens: {result['total_tokens']}")
                    draft = st.text_area("Review and edit transcription", value=result["transcription"], key=f"voice_edit_{generation}_{digest}", height=100)
                    if st.button("Send voice message", key=f"voice_send_{generation}", type="primary", disabled=not draft.strip()):
                        voice_message = draft.strip()
                else:
                    st.error(result.get("error", "Transcription failed."))
            if st.button("Discard recording", key=f"voice_discard_{generation}"):
                clear_voice_draft()
                st.rerun()
        else:
            st.session_state.pop("voice_result", None)
            st.session_state.pop("voice_digest", None)

    # Customer input

    typed_message = st.chat_input(
        "Ask CedarTech Assistant..."
    )

    message = (
        confirmation_message
        or typed_message
        or voice_message
        or quick_message
    )

    if message:

        clear_voice_draft()
        process_message(message)

        st.rerun()


# ==================================================
# 13. EXECUTION MONITOR PAGE
# ==================================================

elif page == "Execution Monitor":

    render_header(
        "Execution Monitor",
        "Observe agent actions, tool results, "
        "latency and safety mechanisms."
    )

    st.info(
        "Developer demonstration view. "
        "In production, this page must be restricted "
        "to authorized employees."
    )

    if st.session_state.logging_warning:

        st.warning(
            st.session_state.logging_warning
        )

    # Session metrics

    response_times = (
        st.session_state.response_times
    )

    average_latency = (
        sum(response_times) / len(response_times)
        if response_times
        else 0
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Requests",
        st.session_state.turn_count
    )

    col2.metric(
        "Average Latency",
        f"{average_latency:.2f}s"
    )

    col3.metric(
        "Total Tokens",
        st.session_state.total_tokens
    )

    col4.metric(
        "Guardrail Events",
        st.session_state.guardrail_count
    )

    col5, col6, col7 = st.columns(3)

    col5.metric(
        "Data Conflicts",
        st.session_state.conflict_count
    )

    col6.metric(
        "Support Tickets",
        st.session_state.ticket_count
    )

    col7.metric(
        "Latest Latency",
        f"{st.session_state.agent.last_response_time:.2f}s"
    )

    st.divider()

    # Latest request identifier

    if st.session_state.latest_request_id:

        st.caption(
            "Persistent Request ID: "
            + st.session_state.latest_request_id
        )

    # Latest execution trace

    st.subheader("Latest Execution Trace")

    trace = st.session_state.latest_trace

    if not trace:

        st.info(
            "No tool execution has been recorded "
            "for the latest request."
        )

    else:

        for index, entry in enumerate(
            trace,
            start=1
        ):

            if entry.get("guardrail_triggered"):

                status = "🛡️ Blocked"

            elif (
                entry.get("action_status")
                == "CONFIRMATION_REQUIRED"
            ):

                status = "⏳ Awaiting Confirmation"

            elif entry.get("success"):

                status = "✅ Successful"

            else:

                status = "❌ Failed"

            with st.expander(
                f"{index}. {entry['tool']} — {status}",
                expanded=True
            ):

                left, right = st.columns(2)

                with left:

                    st.write(
                        "**Tool:**",
                        entry.get("tool")
                    )

                    st.write(
                        "**Attempts:**",
                        entry.get("attempts")
                    )

                    st.write(
                        "**HTTP Status:**",
                        entry.get("status_code")
                        or "Not applicable"
                    )

                with right:

                    st.write(
                        "**Latency:**",
                        f"{entry.get('response_time', 0)}s"
                    )

                    st.write(
                        "**Guardrail triggered:**",
                        entry.get(
                            "guardrail_triggered",
                            False
                        )
                    )

                    st.write(
                        "**Data conflict:**",
                        entry.get(
                            "data_conflict",
                            False
                        )
                    )

                if entry.get("data_conflict"):

                    st.warning(
                        "A data inconsistency was detected. "
                        "The authoritative live source "
                        "was prioritized."
                    )

                if entry.get("error"):

                    st.error(
                        entry["error"]
                    )

                if entry.get("policy_sources"):

                    st.markdown(
                        "**Retrieved Policy Sources**"
                    )

                    st.dataframe(
                        pd.DataFrame(
                            entry["policy_sources"]
                        ),
                        hide_index=True,
                        use_container_width=True
                    )

                st.caption("Structured trace")

                st.json(
                    entry,
                    expanded=False
                )

    st.divider()

    # Session response time history

    st.subheader("Response Time History")

    if response_times:

        latency_df = pd.DataFrame(
            {
                "Request": range(
                    1,
                    len(response_times) + 1
                ),
                "Latency (seconds)": response_times
            }
        )

        st.line_chart(
            latency_df.set_index("Request")
        )

    else:

        st.caption(
            "Send a customer message to begin "
            "collecting latency measurements."
        )

    # Latest token usage

    st.subheader("Latest Token Usage")

    usage = st.session_state.latest_usage

    if usage:

        token_col1, token_col2, token_col3 = (
            st.columns(3)
        )

        token_col1.metric(
            "Input Tokens",
            usage.get("input_tokens", 0)
        )

        token_col2.metric(
            "Output Tokens",
            usage.get("output_tokens", 0)
        )

        token_col3.metric(
            "Total Tokens",
            usage.get("total_tokens", 0)
        )

    else:

        st.caption(
            "No LLM token usage recorded "
            "for the latest request."
        )


# ==================================================
# 14. OPERATIONS DASHBOARD
# ==================================================

elif page == "Operations Dashboard":

    render_header(
        "CedarTech Operations Center",
        "Persistent runtime monitoring, "
        "performance analytics and AI governance."
    )

    st.info(
        "Internal operations demonstration. "
        "Metrics are retrieved from the SQLite database "
        "and preserved across conversations."
    )

    if st.session_state.logging_warning:

        st.warning(
            st.session_state.logging_warning
        )

    if st.button("🔄 Refresh Dashboard"):

        st.rerun()

    # Load persistent monitoring data

    try:

        metrics = get_metrics()

        tool_statistics = get_tool_statistics()

        latency_history = get_latency_history()

        error_statistics = get_error_statistics()

        logs = get_logs(limit=500)

        tickets = get_support_tickets()

    except Exception:

        st.error(
            "Monitoring information could not be loaded."
        )

        st.stop()

    # ==============================================
    # 14.1. MAIN PERFORMANCE INDICATORS
    # ==============================================

    st.subheader("Runtime Overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Requests",
        metrics["total_requests"]
    )

    col2.metric(
        "Average Latency",
        f"{metrics['average_latency']:.2f}s"
    )

    executed_tools = (
        metrics["successful_tools"]
        + metrics["failed_tools"]
    )

    success_rate_label = (
        f"{metrics['tool_success_rate']:.2f}%"
        if executed_tools
        else "N/A"
    )

    col3.metric(
        "Tool Success Rate",
        success_rate_label
    )

    col4.metric(
        "Total Tokens",
        f"{metrics['total_tokens']:,}"
    )

    col5, col6, col7, col8 = st.columns(4)

    col5.metric(
        "Guardrail Events",
        metrics["guardrail_events"]
    )

    col6.metric(
        "Data Conflicts",
        metrics["data_conflicts"]
    )

    col7.metric(
        "Human Escalations",
        metrics["escalations"]
    )

    col8.metric(
        "Retry Attempts",
        metrics["retries"]
    )

    st.caption(
        "Tool success rate excludes blocked actions "
        "and pending confirmations. It is not a "
        "measurement of answer accuracy."
    )

    st.divider()

    # ==============================================
    # 14.2. RUNTIME OBSERVATIONS
    # ==============================================

    st.subheader("Runtime Observations")

    if metrics["total_requests"] == 0:

        st.info(
            "No persistent runtime requests have "
            "been recorded yet."
        )

    else:

        if metrics["failed_tools"] > 0:

            st.warning(
                f"{metrics['failed_tools']} failed tool "
                "execution(s) recorded historically."
            )

        if metrics["data_conflicts"] > 0:

            st.warning(
                f"{metrics['data_conflicts']} data "
                "conflict(s) detected historically."
            )

        if metrics["guardrail_events"] > 0:

            st.info(
                f"{metrics['guardrail_events']} guardrail "
                "event(s) recorded. Review the logs "
                "to identify the blocked actions."
            )

        if metrics["failed_requests"] > 0:

            st.warning(
                f"{metrics['failed_requests']} request "
                "fallback failure(s) recorded."
            )

        if (
            metrics["failed_tools"] == 0
            and metrics["failed_requests"] == 0
            and metrics["data_conflicts"] == 0
            and metrics["guardrail_events"] == 0
        ):

            st.success(
                "No failures, conflicts or guardrail "
                "events recorded in the monitoring history."
            )

    st.divider()

    # ==============================================
    # 14.3. DASHBOARD TABS
    # ==============================================

    (
        performance_tab,
        tools_tab,
        governance_tab,
        logs_tab,
        tickets_tab
    ) = st.tabs(
        [
            "📈 Performance",
            "🛠️ Tools",
            "🛡️ Governance",
            "📋 Runtime Logs",
            "🎧 Support Tickets"
        ]
    )

    # ==============================================
    # PERFORMANCE TAB
    # ==============================================

    with performance_tab:

        st.subheader("Request Performance")

        if latency_history.empty:

            st.info(
                "No performance measurements available."
            )

        else:

            history = latency_history.copy()

            history["request_number"] = range(
                1,
                len(history) + 1
            )

            latency_chart = px.line(
                history,
                x="request_number",
                y="response_time",
                markers=True,
                title="Request Response Time",
                labels={
                    "request_number": "Request",
                    "response_time": "Latency (seconds)"
                },
                color_discrete_sequence=[
                    "#2DD4BF"
                ]
            )

            latency_chart.update_layout(
                template="cedartech_dark"
            )

            st.plotly_chart(
                latency_chart,
                use_container_width=True
            )

            token_chart = px.bar(
                history,
                x="request_number",
                y="total_tokens",
                title="Token Consumption per Request",
                labels={
                    "request_number": "Request",
                    "total_tokens": "Tokens"
                },
                color_discrete_sequence=[
                    "#38BDF8"
                ]
            )

            token_chart.update_layout(
                template="cedartech_dark"
            )

            st.plotly_chart(
                token_chart,
                use_container_width=True
            )

            p1, p2, p3 = st.columns(3)

            p1.metric(
                "Fastest Request",
                f"{history['response_time'].min():.2f}s"
            )

            p2.metric(
                "Slowest Request",
                f"{history['response_time'].max():.2f}s"
            )

            p3.metric(
                "95th Percentile Latency",
                f"{history['response_time'].quantile(0.95):.2f}s"
            )

            st.caption(
                "Percentile estimates are less reliable "
                "when only a few requests are available."
            )

    # ==============================================
    # TOOLS TAB
    # ==============================================

    with tools_tab:

        st.subheader("Tool Execution Analytics")

        outcomes = pd.DataFrame(
            {
                "Outcome": [
                    "Successful",
                    "Failed",
                    "Blocked",
                    "Pending confirmation"
                ],
                "Count": [
                    metrics["successful_tools"],
                    metrics["failed_tools"],
                    metrics["blocked_tools"],
                    metrics["pending_tools"]
                ]
            }
        )

        left, right = st.columns(2)

        with left:

            if outcomes["Count"].sum() > 0:

                outcome_chart = px.pie(
                    outcomes,
                    names="Outcome",
                    values="Count",
                    hole=0.55,
                    title="Tool Outcomes",
                    color="Outcome",
                    color_discrete_map={
                        "Successful": "#2DD4BF",
                        "Failed": "#FB7185",
                        "Blocked": "#FBBF24",
                        "Pending confirmation": "#38BDF8"
                    }
                )

                st.plotly_chart(
                    outcome_chart,
                    use_container_width=True
                )

            else:

                st.info(
                    "No tool outcomes recorded."
                )

        with right:

            if not tool_statistics.empty:

                tool_chart = px.bar(
                    tool_statistics,
                    x="total_calls",
                    y="tool_name",
                    orientation="h",
                    title="Tool Usage Frequency",
                    labels={
                        "total_calls": "Calls",
                        "tool_name": "Tool"
                    },
                    color_discrete_sequence=[
                        "#2DD4BF"
                    ]
                )

                tool_chart.update_layout(
                    template="cedartech_dark",
                    yaxis={
                        "categoryorder": "total ascending"
                    }
                )

                st.plotly_chart(
                    tool_chart,
                    use_container_width=True
                )

        st.subheader("Tool Performance Statistics")

        if not tool_statistics.empty:

            st.dataframe(
                tool_statistics,
                hide_index=True,
                use_container_width=True
            )

            tool_latency_chart = px.bar(
                tool_statistics,
                x="tool_name",
                y="average_latency",
                title="Average Latency by Tool",
                labels={
                    "tool_name": "Tool",
                    "average_latency": "Seconds"
                },
                color_discrete_sequence=[
                    "#38BDF8"
                ]
            )

            st.plotly_chart(
                tool_latency_chart,
                use_container_width=True
            )

        else:

            st.info(
                "No tool statistics available."
            )

    # ==============================================
    # GOVERNANCE TAB
    # ==============================================

    with governance_tab:

        st.subheader("AI Governance and Safety")

        g1, g2, g3 = st.columns(3)

        g1.metric(
            "Blocked Actions",
            metrics["blocked_tools"]
        )

        g2.metric(
            "Data Conflicts",
            metrics["data_conflicts"]
        )

        g3.metric(
            "Human Escalations",
            metrics["escalations"]
        )

        st.divider()

        st.subheader("Error Distribution")

        if error_statistics.empty:

            st.info(
                "No error events recorded."
            )

        else:

            error_chart = px.bar(
                error_statistics,
                x="occurrences",
                y="error_type",
                orientation="h",
                labels={
                    "occurrences": "Occurrences",
                    "error_type": "Error Type"
                },
                color_discrete_sequence=[
                    "#FB7185"
                ]
            )

            error_chart.update_layout(
                template="cedartech_dark"
            )

            st.plotly_chart(
                error_chart,
                use_container_width=True
            )

            st.dataframe(
                error_statistics,
                hide_index=True,
                use_container_width=True
            )

        st.subheader("Recent Safety Events")

        if not logs.empty:

            safety_events = logs[
                (logs["guardrail_triggered"] == 1)
                | (logs["data_conflict"] == 1)
                | (logs["escalated"] == 1)
            ]

            if safety_events.empty:

                st.info(
                    "No safety events in the latest "
                    "500 log records."
                )

            else:

                st.dataframe(
                    safety_events[
                        [
                            "timestamp",
                            "tool_name",
                            "outcome",
                            "error_type",
                            "data_conflict",
                            "guardrail_triggered",
                            "escalated"
                        ]
                    ],
                    hide_index=True,
                    use_container_width=True
                )

        else:

            st.info(
                "No runtime logs available."
            )

        st.subheader("Governance Mechanisms")

        st.markdown(
            """
            - **Tool allowlist:** restricts available actions.
            - **Input validation:** checks tool arguments.
            - **Source authority:** prioritizes live data.
            - **Policy version control:** excludes archived policies.
            - **Ownership verification:** restricts order access.
            - **Bounded retries:** prevents endless service retries.
            - **Human oversight:** requires review of sensitive decisions.
            - **Execution limits:** constrain agent tool calls.
            """
        )

    # ==============================================
    # RUNTIME LOGS TAB
    # ==============================================

    with logs_tab:

        st.subheader("Persistent Runtime Logs")

        st.caption(
            "Displaying up to 500 recent events. "
            "Logs contain operational metadata, "
            "not full customer conversations."
        )

        if logs.empty:

            st.info(
                "No persistent logs available."
            )

        else:

            filter1, filter2 = st.columns(2)

            with filter1:

                event_filter = st.selectbox(
                    "Event type",
                    [
                        "All",
                        "REQUEST",
                        "TOOL"
                    ]
                )

            with filter2:

                outcome_filter = st.selectbox(
                    "Outcome",
                    [
                        "All",
                        "COMPLETED",
                        "SUCCESS",
                        "FAILED",
                        "BLOCKED",
                        "PENDING_CONFIRMATION"
                    ]
                )

            filtered_logs = logs.copy()

            if event_filter != "All":

                filtered_logs = filtered_logs[
                    filtered_logs["event_type"]
                    == event_filter
                ]

            if outcome_filter != "All":

                filtered_logs = filtered_logs[
                    filtered_logs["outcome"]
                    == outcome_filter
                ]

            request_filter = st.text_input(
                "Filter by Request ID",
                placeholder="Optional request identifier"
            ).strip()

            if request_filter:

                filtered_logs = filtered_logs[
                    filtered_logs["request_id"]
                    .fillna("")
                    .str.contains(
                        request_filter,
                        regex=False
                    )
                ]

            st.caption(
                f"{len(filtered_logs)} matching events"
            )

            display_columns = [
                "timestamp",
                "request_id",
                "event_type",
                "tool_name",
                "outcome",
                "response_time",
                "status_code",
                "error_type",
                "attempts",
                "total_tokens",
                "data_conflict",
                "guardrail_triggered",
                "escalated",
                "policy_sources"
            ]

            st.dataframe(
                filtered_logs[display_columns],
                hide_index=True,
                use_container_width=True
            )

            csv_data = filtered_logs[
                display_columns
            ].to_csv(
                index=False
            ).encode("utf-8")

            st.download_button(
                "⬇️ Export Runtime Logs",
                data=csv_data,
                file_name="cedartech_runtime_logs.csv",
                mime="text/csv"
            )

    # ==============================================
    # SUPPORT TICKETS TAB
    # ==============================================

    with tickets_tab:

        st.subheader("Human Support Queue")

        st.caption(
            "Internal demonstration using synthetic "
            "customer records. Tickets require human "
            "review and do not approve financial actions."
        )

        total_tickets = len(tickets)

        open_tickets = (
            int(
                (tickets["status"] == "Open").sum()
            )
            if not tickets.empty
            else 0
        )

        t1, t2 = st.columns(2)

        t1.metric(
            "Total Support Tickets",
            total_tickets
        )

        t2.metric(
            "Open Tickets",
            open_tickets
        )

        if tickets.empty:

            st.info(
                "No support tickets have been submitted."
            )

        else:

            st.dataframe(
                tickets,
                hide_index=True,
                use_container_width=True
            )

            for _, ticket in tickets.iterrows():

                with st.expander(
                    f"Ticket #{ticket['ticket_id']} "
                    f"— {ticket['issue_type']}"
                ):

                    st.write(
                        "**Customer:**",
                        ticket["customer_id"]
                    )

                    st.write(
                        "**Order:**",
                        ticket["order_id"]
                        if pd.notna(ticket["order_id"])
                        else "Not specified"
                    )

                    st.write(
                        "**Description:**",
                        ticket["description"]
                    )

                    st.write(
                        "**Escalation reason:**",
                        ticket["escalation_reason"]
                    )

                    st.write(
                        "**Status:**",
                        ticket["status"]
                    )

                    st.write(
                        "**Created at:**",
                        ticket["created_at"]
                    )

                    st.warning(
                        "Human review required. "
                        "No automatic refund or "
                        "replacement approval."
                    )
# ==================================================
# 15. ADMINISTRATION AND CONTROL
# ==================================================

elif page == "Administration & Control":

    render_administration_page()

elif page == "Evaluation Results":

    render_evaluation_page()    

elif page == "Enterprise Readiness":
    render_business()
