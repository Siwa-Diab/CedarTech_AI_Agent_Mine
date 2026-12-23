import os
import time
import requests

from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "http://127.0.0.1:8000"
)

TIMEOUT = 5


# --------------------------------------------------
# 1. Generic API request function
# --------------------------------------------------

def call_api(
    method,
    endpoint,
    params=None,
    payload=None,
    customer_id=None
):

    url = f"{API_BASE_URL}{endpoint}"

    from enterprise import headers as auth_headers
    headers = auth_headers()

    if customer_id:
        headers["X-Customer-ID"] = customer_id

    # Retry read-only requests once.
    # Do not automatically retry POST requests.

    max_attempts = 2 if method == "GET" else 1

    start_time = time.perf_counter()

    for attempt in range(max_attempts):

        try:

            response = requests.request(
                method=method,
                url=url,
                params=params,
                json=payload,
                headers=headers,
                timeout=TIMEOUT
            )

            if response.status_code == 503:

                if attempt < max_attempts - 1:
                    time.sleep(0.5)
                    continue

            elapsed = round(
                time.perf_counter() - start_time,
                3
            )

            if response.ok:

                return {
                    "success": True,
                    "data": response.json(),
                    "attempts": attempt + 1,
                    "response_time": elapsed
                }

            try:
                detail = response.json().get(
                    "detail",
                    "API request failed."
                )
            except ValueError:
                detail = "API request failed."

            return {
                "success": False,
                "status_code": response.status_code,
                "error": detail,
                "attempts": attempt + 1,
                "response_time": elapsed
            }

        except (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError
        ):

            if attempt < max_attempts - 1:

                time.sleep(0.5)
                continue

            return {
                "success": False,
                "error": "Company service unavailable.",
                "error_type": "SERVICE_UNAVAILABLE",
                "attempts": attempt + 1,
                "response_time": round(
                    time.perf_counter() - start_time,
                    3
                )
            }

        except requests.exceptions.RequestException:

            return {
                "success": False,
                "error": "Company API request failed.",
                "error_type": "API_ERROR",
                "attempts": attempt + 1,
                "response_time": round(
                    time.perf_counter() - start_time,
                    3
                )
            }


# --------------------------------------------------
# 2. Product search tool
# --------------------------------------------------

def search_product(query):

    return call_api(
        "GET",
        "/products",
        params={"query": query}
    )


# --------------------------------------------------
# 3. Inventory tool
# --------------------------------------------------

def check_inventory(product_id):

    return call_api(
        "GET",
        f"/inventory/{product_id}"
    )


# --------------------------------------------------
# 4. Order tracking tool
# --------------------------------------------------

def track_order(order_id, customer_id):

    return call_api(
        "GET",
        f"/orders/{order_id}",
        customer_id=customer_id
    )


# --------------------------------------------------
# 5. Promotion tool
# --------------------------------------------------

def check_promotions(product_id):

    return call_api(
        "GET",
        f"/promotions/{product_id}"
    )


# --------------------------------------------------
# 6. Return eligibility tool
# --------------------------------------------------

def check_return_eligibility(
    order_id,
    customer_id
):

    return call_api(
        "GET",
        f"/returns/{order_id}",
        customer_id=customer_id
    )


# --------------------------------------------------
# 7. Human handoff tool
# --------------------------------------------------

def create_support_ticket(
    customer_id,
    issue_type,
    description,
    escalation_reason,
    order_id=None
):

    payload = {
        "order_id": order_id,
        "issue_type": issue_type,
        "description": description,
        "escalation_reason": escalation_reason
    }

    return call_api(
        "POST",
        "/support/tickets",
        payload=payload,
        customer_id=customer_id
    )
