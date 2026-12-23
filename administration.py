import os

import requests
from enterprise import headers as auth_headers

from contextlib import closing
from dotenv import load_dotenv

from database import get_connection


load_dotenv()

API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "http://127.0.0.1:8000"
)

TIMEOUT = 5


# ==================================================
# 1. GET CURRENT SIMULATION SETTINGS
# ==================================================

def get_simulation_settings():

    try:

        response = requests.get(
            f"{API_BASE_URL}/simulation",
            headers=auth_headers(), timeout=TIMEOUT
        )

        response.raise_for_status()

        settings = response.json()

        if not isinstance(settings, dict):

            raise ValueError("Invalid simulation response.")

        for key in (
            "inventory_outage",
            "tracking_outage"
        ):

            if type(settings.get(key)) is not bool:

                raise ValueError(
                    "Invalid simulation settings."
                )

        return {
            "success": True,
            "settings": settings
        }

    except (
        requests.RequestException,
        ValueError
    ):

        return {
            "success": False,
            "error": (
                "Could not retrieve simulation settings."
            )
        }


# ==================================================
# 2. UPDATE SIMULATION SETTINGS
# ==================================================

def update_simulation_settings(
    inventory_outage=False,
    tracking_outage=False
):

    if (
        type(inventory_outage) is not bool
        or type(tracking_outage) is not bool
    ):

        return {
            "success": False,
            "error": "Simulation values must be Boolean."
        }

    payload = {
        "inventory_outage": inventory_outage,
        "tracking_outage": tracking_outage
    }

    try:

        response = requests.post(
            f"{API_BASE_URL}/simulation",
            json=payload,
            headers=auth_headers(), timeout=TIMEOUT
        )

        response.raise_for_status()

        # Verify that the settings were applied.

        verification = get_simulation_settings()

        if not verification["success"]:

            return {
                "success": False,
                "error": (
                    "Settings were submitted but "
                    "could not be verified."
                )
            }

        actual_settings = verification["settings"]

        if any(
            actual_settings.get(key) != value
            for key, value in payload.items()
        ):

            return {
                "success": False,
                "error": (
                    "The requested settings "
                    "could not be verified."
                )
            }

        return {
            "success": True,
            "settings": actual_settings,
            "message": (
                "Simulation settings updated successfully."
            )
        }

    except requests.RequestException:

        return {
            "success": False,
            "error": (
                "Simulation settings could not be updated."
            )
        }


# ==================================================
# 3. RESTORE ALL SERVICES
# ==================================================

def restore_all_services():

    return update_simulation_settings(
        inventory_outage=False,
        tracking_outage=False
    )


# ==================================================
# 4. CHECK COMPANY API HEALTH
# ==================================================

def check_api_health():

    try:

        response = requests.get(
            f"{API_BASE_URL}/health",
            headers=auth_headers(), timeout=TIMEOUT
        )

        response.raise_for_status()

        return (
            response.json().get("status")
            == "online"
        )

    except (
        requests.RequestException,
        ValueError
    ):

        return False


# ==================================================
# 5. SYSTEM HEALTH OVERVIEW
# ==================================================

def get_system_health():

    api_online = check_api_health()

    if not api_online:

        return {
            "company_api": "UNAVAILABLE",
            "inventory": "UNKNOWN",
            "tracking": "UNKNOWN",
            "promotions": "UNKNOWN",
            "policy_rag": "NOT_CHECKED"
        }

    simulation = get_simulation_settings()

    if not simulation["success"]:

        return {
            "company_api": "ONLINE",
            "inventory": "UNKNOWN",
            "tracking": "UNKNOWN",
            "promotions": "NOT_CHECKED",
            "policy_rag": "NOT_CHECKED"
        }

    settings = simulation["settings"]

    return {

        "company_api": "ONLINE",

        "inventory": (
            "SIMULATED_OUTAGE"
            if settings["inventory_outage"]
            else "NO_SIMULATED_OUTAGE"
        ),

        "tracking": (
            "SIMULATED_OUTAGE"
            if settings["tracking_outage"]
            else "NO_SIMULATED_OUTAGE"
        ),

        "promotions": "NOT_CHECKED",

        "policy_rag": "NOT_CHECKED"
    }


# ==================================================
# 6. INCIDENT RECOMMENDATIONS
# ==================================================

def get_incident_recommendations():

    health = get_system_health()

    recommendations = []

    if health["company_api"] == "UNAVAILABLE":

        recommendations.append({
            "severity": "CRITICAL",
            "service": "Company API",
            "problem": (
                "The company backend is unavailable."
            ),
            "action": (
                "Avoid unverified live business data. "
                "Check the FastAPI server. "
                "Continue policy assistance only "
                "when the RAG service is available."
            )
        })

        return recommendations

    if (
        health["inventory"] == "UNKNOWN"
        or health["tracking"] == "UNKNOWN"
    ):

        recommendations.append({
            "severity": "WARNING",
            "service": "Simulation Control",
            "problem": (
                "Current simulation settings "
                "could not be verified."
            ),
            "action": (
                "Inspect the backend before "
                "changing service settings."
            )
        })

    if health["inventory"] == "SIMULATED_OUTAGE":

        recommendations.append({
            "severity": "WARNING",
            "service": "Live Inventory",
            "problem": (
                "Inventory service outage is active."
            ),
            "action": (
                "Do not report unverified stock. "
                "Continue unaffected services. "
                "Restore inventory and retest."
            )
        })

    if health["tracking"] == "SIMULATED_OUTAGE":

        recommendations.append({
            "severity": "WARNING",
            "service": "Order Tracking",
            "problem": (
                "Order tracking outage is active."
            ),
            "action": (
                "Do not invent delivery dates. "
                "Use bounded retries and offer "
                "human assistance when appropriate. "
                "Restore tracking and retest."
            )
        })

    return recommendations


# ==================================================
# 7. HUMAN SUPPORT TICKET STATUS RULES
# ==================================================

ALLOWED_TRANSITIONS = {

    "Open": {
        "In Review"
    },

    "In Review": {
        "Resolved",
        "Open"
    },

    "Resolved": {
        "In Review"
    }
}


# ==================================================
# 8. UPDATE SUPPORT TICKET STATUS
# ==================================================

def update_ticket_status(ticket_id, new_status):

    if type(ticket_id) is not int or ticket_id <= 0:

        return {
            "success": False,
            "error": "Invalid ticket identifier."
        }

    if new_status not in ALLOWED_TRANSITIONS:

        return {
            "success": False,
            "error": "Invalid ticket status."
        }

    try:

        with closing(get_connection()) as conn:

            ticket = conn.execute(
                """
                SELECT ticket_id, status
                FROM support_tickets
                WHERE ticket_id = ?
                """,
                (ticket_id,)
            ).fetchone()

            if ticket is None:

                return {
                    "success": False,
                    "error": "Support ticket not found."
                }

            current_status = ticket["status"]

            if new_status == current_status:

                return {
                    "success": True,
                    "message": "Ticket status unchanged."
                }

            allowed = ALLOWED_TRANSITIONS.get(
                current_status,
                set()
            )

            if new_status not in allowed:

                return {
                    "success": False,
                    "error": (
                        f"Cannot change status from "
                        f"{current_status} to {new_status}."
                    )
                }

            cursor = conn.execute(
                """
                UPDATE support_tickets
                SET status = ?
                WHERE ticket_id = ?
                AND status = ?
                """,
                (
                    new_status,
                    ticket_id,
                    current_status
                )
            )

            if cursor.rowcount != 1:

                conn.rollback()

                return {
                    "success": False,
                    "error": (
                        "Ticket changed concurrently. "
                        "Refresh and try again."
                    )
                }

            conn.commit()

        return {
            "success": True,
            "ticket_id": ticket_id,
            "previous_status": current_status,
            "new_status": new_status,
            "message": (
                f"Ticket #{ticket_id} updated "
                f"to {new_status}."
            )
        }

    except Exception:

        return {
            "success": False,
            "error": (
                "The ticket status could not be updated."
            )
        }
