import pandas as pd
import streamlit as st

from administration import (
    get_simulation_settings,
    update_simulation_settings,
    restore_all_services,
    get_system_health,
    get_incident_recommendations,
    update_ticket_status,
    ALLOWED_TRANSITIONS
)

from monitoring import get_support_tickets

from tools import (
    check_inventory,
    track_order
)


# ==================================================
# 1. SERVICE STATUS DISPLAY
# ==================================================

def display_service_status(column, name, status):

    with column:

        with st.container(border=True):

            st.markdown(f"**{name}**")

            if status == "ONLINE":

                st.success("Online")

            elif status == "NO_SIMULATED_OUTAGE":

                st.success("No simulated outage")

            elif status == "SIMULATED_OUTAGE":

                st.error("Simulated outage")

            elif status == "UNAVAILABLE":

                st.error("Unavailable")

            elif status == "NOT_CHECKED":

                st.info("Not checked")

            else:

                st.warning("Unknown")


# ==================================================
# 2. SYSTEM HEALTH OVERVIEW
# ==================================================

def render_system_health():

    st.subheader("System Health Overview")

    health = get_system_health()

    col1, col2, col3 = st.columns(3)

    display_service_status(
        col1,
        "Company API",
        health["company_api"]
    )

    display_service_status(
        col2,
        "Live Inventory",
        health["inventory"]
    )

    display_service_status(
        col3,
        "Order Tracking",
        health["tracking"]
    )

    col4, col5 = st.columns(2)

    display_service_status(
        col4,
        "Promotions Service",
        health["promotions"]
    )

    display_service_status(
        col5,
        "Policy Knowledge Base",
        health["policy_rag"]
    )

    st.caption(
        "Inventory and tracking statuses represent "
        "simulation settings. Use recovery verification "
        "to test the actual endpoints."
    )


# ==================================================
# 3. FAILURE SIMULATION CONTROLS
# ==================================================

def render_simulation_controls():

    st.subheader("Failure Simulation")

    st.warning(
        "Controlled academic testing environment. "
        "These settings affect the local CedarTech "
        "backend and all its active sessions."
    )

    result = get_simulation_settings()

    if not result["success"]:

        st.error(result["error"])

        return

    settings = result["settings"]

    with st.form("simulation_settings_form"):

        inventory_outage = st.toggle(
            "Simulate inventory outage",
            value=settings["inventory_outage"],
            help=(
                "The inventory endpoint will return "
                "HTTP 503 Service Unavailable."
            )
        )

        tracking_outage = st.toggle(
            "Simulate order tracking outage",
            value=settings["tracking_outage"],
            help=(
                "Order tracking and return eligibility "
                "will become temporarily unavailable."
            )
        )

        submitted = st.form_submit_button(
            "Apply Simulation Settings",
            type="primary",
            use_container_width=True
        )

    if submitted:

        result = update_simulation_settings(
            inventory_outage=inventory_outage,
            tracking_outage=tracking_outage
        )

        if result["success"]:

            st.session_state.admin_notice = (
                "Simulation settings updated successfully."
            )

            st.session_state.pop(
                "recovery_results",
                None
            )

            st.rerun()

        else:

            st.error(result["error"])

    if st.button(
        "Restore All Services",
        use_container_width=True
    ):

        result = restore_all_services()

        if result["success"]:

            st.session_state.admin_notice = (
                "All simulated outages disabled. "
                "Run recovery verification to test services."
            )

            st.session_state.pop(
                "recovery_results",
                None
            )

            st.rerun()

        else:

            st.error(result["error"])


# ==================================================
# 4. INCIDENT RESPONSE
# ==================================================

def render_incident_response():

    st.subheader("Incident Response")

    recommendations = (
        get_incident_recommendations()
    )

    if not recommendations:

        st.success(
            "No active simulated incidents detected."
        )

        return

    for incident in recommendations:

        with st.container(border=True):

            st.markdown(
                f"### {incident['service']}"
            )

            if incident["severity"] == "CRITICAL":

                st.error(
                    incident["problem"]
                )

            else:

                st.warning(
                    incident["problem"]
                )

            st.markdown(
                "**Recommended corrective action**"
            )

            st.write(
                incident["action"]
            )

    st.info(
        "Isolate affected services whenever possible. "
        "Keep unaffected capabilities available. "
        "Consider suspending the entire agent only "
        "when the risk cannot be safely isolated."
    )


# ==================================================
# 5. RECOVERY VERIFICATION
# ==================================================

def render_recovery_verification():

    st.subheader("Service Recovery Verification")

    st.write(
        "Execute real requests against the local "
        "company APIs to verify service availability."
    )

    st.caption(
        "Uses synthetic product P001 and "
        "demo order CT-1045 owned by C001. "
        "No Gemini API calls are required."
    )

    if st.button(
        "Run Service Verification",
        type="primary",
        use_container_width=True
    ):

        with st.spinner("Verifying services..."):

            inventory = check_inventory("P001")

            tracking = track_order(
                "CT-1045",
                "C001"
            )

        st.session_state.recovery_results = {
            "Inventory": inventory,
            "Order Tracking": tracking
        }

    results = st.session_state.get(
        "recovery_results"
    )

    if not results:

        return

    rows = []

    for service, result in results.items():

        rows.append({

            "Service": service,

            "Result": (
                "PASS"
                if result.get("success")
                else "FAIL"
            ),

            "HTTP Status": (
                200
                if result.get("success")
                else result.get("status_code")
            ),

            "Attempts": result.get(
                "attempts",
                0
            ),

            "Latency (s)": result.get(
                "response_time",
                0
            ),

            "Error": result.get(
                "error",
                ""
            )
        })

    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        use_container_width=True
    )

    if all(
        result.get("success")
        for result in results.values()
    ):

        st.success(
            "Both tested services responded successfully."
        )

    else:

        st.warning(
            "At least one tested service is unavailable. "
            "Review the incident recommendations."
        )

    st.caption(
        "Results represent the most recent verification "
        "run, not continuous health monitoring."
    )


# ==================================================
# 6. HUMAN SUPPORT MANAGEMENT
# ==================================================

def render_ticket_management():

    st.subheader("Human Support Management")

    st.info(
        "This section represents a human employee's "
        "review interface. The AI agent cannot access "
        "these administrative status controls."
    )

    try:

        tickets = get_support_tickets()

    except Exception:

        st.error(
            "Support tickets could not be loaded."
        )

        return

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Tickets",
        len(tickets)
    )

    col2.metric(
        "Open",
        int((tickets["status"] == "Open").sum())
    )

    col3.metric(
        "In Review",
        int((tickets["status"] == "In Review").sum())
    )

    col4.metric(
        "Resolved",
        int((tickets["status"] == "Resolved").sum())
    )

    if tickets.empty:

        st.info(
            "No support tickets have been submitted yet."
        )

        return

    status_filter = st.selectbox(
        "Filter tickets",
        [
            "All",
            "Open",
            "In Review",
            "Resolved"
        ],
        key="admin_ticket_filter"
    )

    filtered = tickets.copy()

    if status_filter != "All":

        filtered = filtered[
            filtered["status"] == status_filter
        ]

    if filtered.empty:

        st.info(
            "No tickets match the selected status."
        )

        return

    st.dataframe(
        filtered[
            [
                "ticket_id",
                "customer_id",
                "order_id",
                "issue_type",
                "status",
                "created_at"
            ]
        ],
        hide_index=True,
        use_container_width=True
    )

    for _, ticket in filtered.iterrows():

        ticket_id = int(
            ticket["ticket_id"]
        )

        current_status = ticket["status"]

        with st.expander(
            f"Ticket #{ticket_id} — "
            f"{ticket['issue_type']} — "
            f"{current_status}"
        ):

            st.write(
                "**Customer ID:**",
                ticket["customer_id"]
            )

            st.write(
                "**Order ID:**",
                ticket["order_id"]
                if pd.notna(ticket["order_id"])
                else "Not specified"
            )

            st.write(
                "**Issue:**",
                ticket["issue_type"]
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
                "**Current status:**",
                current_status
            )

            allowed = sorted(
                ALLOWED_TRANSITIONS.get(
                    current_status,
                    set()
                )
            )

            if not allowed:

                st.warning(
                    "No valid status transitions available."
                )

                continue

            with st.form(
                f"ticket_form_{ticket_id}_{current_status}"
            ):

                new_status = st.selectbox(
                    "Change ticket status",
                    options=[current_status] + allowed
                )

                reviewed = st.checkbox(
                    "I confirm this status change "
                    "is a human administrative decision."
                )

                submitted = st.form_submit_button(
                    "Update Ticket Status",
                    type="primary"
                )

            if submitted:

                if not reviewed:

                    st.warning(
                        "Human confirmation is required."
                    )

                else:

                    result = update_ticket_status(
                        ticket_id,
                        new_status
                    )

                    if result["success"]:

                        st.session_state.admin_notice = (
                            result["message"]
                        )

                        st.rerun()

                    else:

                        st.error(result["error"])

            st.caption(
                "Resolving a support ticket does not "
                "automatically approve a refund, "
                "replacement or financial transaction."
            )


# ==================================================
# 7. MAIN ADMINISTRATION PAGE
# ==================================================

def render_administration_page():

    st.markdown(
        """
        <div class="main-header">
            <h1>CedarTech Control Center</h1>
            <p>
                Service management, incident response
                and human oversight.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.warning(
        "Administration demonstration only. "
        "Production deployment requires employee "
        "authentication and role-based access control."
    )

    notice = st.session_state.pop(
        "admin_notice",
        None
    )

    if notice:

        st.success(notice)

    if st.button("Refresh System Status"):

        st.session_state.pop(
            "recovery_results",
            None
        )

        st.rerun()

    render_system_health()

    st.divider()

    (
        simulation_tab,
        incidents_tab,
        recovery_tab,
        tickets_tab
    ) = st.tabs(
        [
            "Failure Simulation",
            "Incident Response",
            "Recovery Verification",
            "Human Support"
        ]
    )

    with simulation_tab:

        render_simulation_controls()

    with incidents_tab:

        render_incident_response()

    with recovery_tab:

        render_recovery_verification()

    with tickets_tab:

        render_ticket_management()
