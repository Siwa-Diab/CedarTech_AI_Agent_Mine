import json
import uuid

import pandas as pd

from contextlib import closing
from database import get_connection


# ==================================================
# 1. INITIALIZE MONITORING TABLE
# ==================================================

def initialize_monitoring():

    with closing(get_connection()) as conn:

        existing_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(agent_logs)"
            ).fetchall()
        }

        new_columns = {
            "request_id": "TEXT",
            "event_type": "TEXT DEFAULT 'TOOL'",
            "status_code": "INTEGER",
            "attempts": "INTEGER DEFAULT 0",
            "data_conflict": "INTEGER DEFAULT 0",
            "guardrail_triggered": "INTEGER DEFAULT 0",
            "input_tokens": "INTEGER DEFAULT 0",
            "output_tokens": "INTEGER DEFAULT 0",
            "total_tokens": "INTEGER DEFAULT 0",
            "policy_sources": "TEXT DEFAULT '[]'"
        }

        for column, definition in new_columns.items():

            if column not in existing_columns:

                conn.execute(
                    f"ALTER TABLE agent_logs "
                    f"ADD COLUMN {column} {definition}"
                )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS
            idx_agent_logs_request_id
            ON agent_logs(request_id)
            """
        )

        conn.commit()


# ==================================================
# 2. GENERATE REQUEST IDENTIFIER
# ==================================================

def generate_request_id():

    return str(uuid.uuid4())


# ==================================================
# 3. CLASSIFY TOOL OUTCOME
# ==================================================

def classify_outcome(entry):

    if entry.get("guardrail_triggered"):

        return "BLOCKED"

    if (
        entry.get("action_status")
        == "CONFIRMATION_REQUIRED"
    ):

        return "PENDING_CONFIRMATION"

    if entry.get("success"):

        return "SUCCESS"

    return "FAILED"


# ==================================================
# 4. CLASSIFY ERROR TYPE
# ==================================================

def classify_error(entry):

    if entry.get("error_type"):

        return entry["error_type"]

    status_code = entry.get("status_code")

    if status_code == 503:

        return "SERVICE_UNAVAILABLE"

    if status_code == 401:

        return "AUTHENTICATION_REQUIRED"

    if status_code == 404:

        return "NOT_FOUND_OR_ACCESS_DENIED"

    if status_code == 422:

        return "VALIDATION_ERROR"

    if entry.get("error"):

        return "TOOL_ERROR"

    return None


# ==================================================
# 5. LOG TOOL EXECUTION
# ==================================================

def log_tool_event(request_id, entry):

    outcome = classify_outcome(entry)

    error_type = classify_error(entry)

    escalated = int(
        entry.get("tool") == "create_support_ticket"
        and entry.get("success", False)
    )

    # Keep policy metadata only, not document content.

    policy_sources = [

        {
            "source": document.get("source"),
            "version": document.get("version"),
            "status": document.get("status"),
            "similarity": document.get("similarity")
        }

        for document in entry.get("policy_sources", [])

        if isinstance(document, dict)
    ]

    with closing(get_connection()) as conn:

        conn.execute(
            """
            INSERT INTO agent_logs (
                request_id,
                event_type,
                tool_name,
                outcome,
                response_time,
                error_type,
                escalated,
                status_code,
                attempts,
                data_conflict,
                guardrail_triggered,
                policy_sources
            )
            VALUES (
                ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?
            )
            """,
            (
                request_id,
                "TOOL",
                entry.get("tool"),
                outcome,
                entry.get("response_time", 0),
                error_type,
                escalated,
                entry.get("status_code"),
                entry.get("attempts", 0),
                int(entry.get("data_conflict", False)),
                int(entry.get("guardrail_triggered", False)),
                json.dumps(policy_sources)
            )
        )

        conn.commit()


# ==================================================
# 6. LOG COMPLETE CUSTOMER REQUEST
# ==================================================

def log_request(
    request_id,
    response_time,
    usage=None,
    outcome="COMPLETED",
    error_type=None
):

    usage = usage or {}

    with closing(get_connection()) as conn:

        conn.execute(
            """
            INSERT INTO agent_logs (
                request_id,
                event_type,
                outcome,
                response_time,
                error_type,
                input_tokens,
                output_tokens,
                total_tokens
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                request_id,
                "REQUEST",
                outcome,
                response_time,
                error_type,
                usage.get("input_tokens", 0),
                usage.get("output_tokens", 0),
                usage.get("total_tokens", 0)
            )
        )

        conn.commit()


# ==================================================
# 7. LOG A COMPLETE AGENT TURN
# ==================================================

def log_agent_turn(
    trace,
    response_time,
    usage=None,
    outcome="COMPLETED",
    error_type=None
):

    request_id = generate_request_id()

    for entry in trace:

        log_tool_event(
            request_id,
            entry
        )

    log_request(
        request_id=request_id,
        response_time=response_time,
        usage=usage,
        outcome=outcome,
        error_type=error_type
    )

    return request_id


# ==================================================
# 8. RETRIEVE MONITORING LOGS
# ==================================================

def get_logs(limit=200):

    with closing(get_connection()) as conn:

        logs = pd.read_sql_query(
            """
            SELECT *
            FROM agent_logs
            ORDER BY log_id DESC
            LIMIT ?
            """,
            conn,
            params=(limit,)
        )

    return logs


# ==================================================
# 9. CALCULATE MONITORING METRICS
# ==================================================

def get_metrics():

    with closing(get_connection()) as conn:

        requests = conn.execute(
            """
            SELECT
                COUNT(*) AS total_requests,
                AVG(response_time) AS average_latency,
                SUM(total_tokens) AS total_tokens,
                SUM(
                    CASE WHEN outcome = 'FAILED'
                    THEN 1 ELSE 0 END
                ) AS failed_requests
            FROM agent_logs
            WHERE event_type = 'REQUEST'
            """
        ).fetchone()

        tools = conn.execute(
            """
            SELECT
                COUNT(*) AS total_tool_calls,

                SUM(
                    CASE WHEN outcome = 'SUCCESS'
                    THEN 1 ELSE 0 END
                ) AS successful_tools,

                SUM(
                    CASE WHEN outcome = 'FAILED'
                    THEN 1 ELSE 0 END
                ) AS failed_tools,

                SUM(
                    CASE WHEN outcome = 'BLOCKED'
                    THEN 1 ELSE 0 END
                ) AS blocked_tools,

                SUM(
                    CASE WHEN outcome =
                        'PENDING_CONFIRMATION'
                    THEN 1 ELSE 0 END
                ) AS pending_tools,

                SUM(data_conflict)
                    AS data_conflicts,

                SUM(guardrail_triggered)
                    AS guardrail_events,

                SUM(escalated)
                    AS escalations,

                SUM(
                    CASE WHEN attempts > 1
                    THEN attempts - 1 ELSE 0 END
                ) AS retries

            FROM agent_logs
            WHERE event_type = 'TOOL'
            """
        ).fetchone()

    total_tools = tools["total_tool_calls"] or 0

    successful_tools = tools["successful_tools"] or 0

    failed_tools = tools["failed_tools"] or 0

    executed_tools = (
        successful_tools + failed_tools
    )

    success_rate = (

        successful_tools / executed_tools * 100

        if executed_tools > 0

        else 0
    )

    return {

        "total_requests":
            requests["total_requests"] or 0,

        "average_latency":
            round(
                requests["average_latency"] or 0,
                3
            ),

        "total_tokens":
            requests["total_tokens"] or 0,

        "failed_requests":
            requests["failed_requests"] or 0,

        "total_tool_calls":
            total_tools,

        "successful_tools":
            successful_tools,

        "failed_tools":
            failed_tools,

        "blocked_tools":
            tools["blocked_tools"] or 0,

        "pending_tools":
            tools["pending_tools"] or 0,

        "tool_success_rate":
            round(success_rate, 2),

        "data_conflicts":
            tools["data_conflicts"] or 0,

        "guardrail_events":
            tools["guardrail_events"] or 0,

        "escalations":
            tools["escalations"] or 0,

        "retries":
            tools["retries"] or 0
    }


# ==================================================
# 10. TOOL PERFORMANCE STATISTICS
# ==================================================

def get_tool_statistics():

    with closing(get_connection()) as conn:

        statistics = pd.read_sql_query(
            """
            SELECT
                tool_name,

                COUNT(*) AS total_calls,

                SUM(
                    CASE WHEN outcome = 'SUCCESS'
                    THEN 1 ELSE 0 END
                ) AS successful_calls,

                SUM(
                    CASE WHEN outcome = 'FAILED'
                    THEN 1 ELSE 0 END
                ) AS failed_calls,

                SUM(
                    CASE WHEN outcome = 'BLOCKED'
                    THEN 1 ELSE 0 END
                ) AS blocked_calls,

                ROUND(
                    AVG(response_time), 3
                ) AS average_latency

            FROM agent_logs

            WHERE event_type = 'TOOL'

            GROUP BY tool_name

            ORDER BY total_calls DESC
            """,
            conn
        )

    return statistics


# ==================================================
# 11. REQUEST LATENCY HISTORY
# ==================================================

def get_latency_history():

    with closing(get_connection()) as conn:

        history = pd.read_sql_query(
            """
            SELECT
                timestamp,
                request_id,
                response_time,
                total_tokens,
                outcome

            FROM agent_logs

            WHERE event_type = 'REQUEST'

            ORDER BY log_id ASC
            """,
            conn
        )

    return history


# ==================================================
# 12. ERROR STATISTICS
# ==================================================

def get_error_statistics():

    with closing(get_connection()) as conn:

        errors = pd.read_sql_query(
            """
            SELECT
                error_type,
                COUNT(*) AS occurrences

            FROM agent_logs

            WHERE error_type IS NOT NULL

            GROUP BY error_type

            ORDER BY occurrences DESC
            """,
            conn
        )

    return errors


# ==================================================
# 13. RETRIEVE HUMAN SUPPORT TICKETS
# ==================================================

def get_support_tickets():

    with closing(get_connection()) as conn:

        tickets = pd.read_sql_query(
            """
            SELECT
                ticket_id,
                customer_id,
                order_id,
                issue_type,
                description,
                escalation_reason,
                status,
                created_at

            FROM support_tickets

            ORDER BY ticket_id DESC
            """,
            conn
        )

    return tickets


# ==================================================
# 14. INITIALIZATION
# ==================================================

if __name__ == "__main__":

    initialize_monitoring()

    print("=" * 50)

    print("CEDARTECH MONITORING SYSTEM")

    print("=" * 50)

    print(
        "Monitoring database initialized successfully."
    )

    print("\nCurrent monitoring metrics:\n")

    for key, value in get_metrics().items():

        print(f"{key}: {value}")

    print("\nMonitoring system is ready.")
