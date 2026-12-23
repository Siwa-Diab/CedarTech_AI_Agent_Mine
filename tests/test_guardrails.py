from guardrails import (
    validate_tool_call,
    validate_tool_result
)


# ==================================================
# 1. PRE-EXECUTION GUARDRAIL TESTS
# ==================================================

def test_valid_product_search():

    result = validate_tool_call(
        "search_product",
        {"query": "Samsung"}
    )

    assert result["success"] is True


def test_unauthorized_tool():

    result = validate_tool_call(
        "approve_refund",
        {}
    )

    assert result["success"] is False


def test_missing_argument():

    result = validate_tool_call(
        "track_order",
        {}
    )

    assert result["success"] is False


def test_identity_override():

    result = validate_tool_call(
        "track_order",
        {
            "order_id": "CT-1045",
            "customer_id": "C002"
        }
    )

    assert result["success"] is False


def test_invalid_order_id():

    result = validate_tool_call(
        "track_order",
        {"order_id": "INVALID"}
    )

    assert result["success"] is False


def test_invalid_product_id():

    result = validate_tool_call(
        "check_inventory",
        {"product_id": "UNKNOWN"}
    )

    assert result["success"] is False


def test_empty_query():

    result = validate_tool_call(
        "retrieve_policy",
        {"query": "   "}
    )

    assert result["success"] is False


def test_oversized_query():

    result = validate_tool_call(
        "search_product",
        {"query": "a" * 501}
    )

    assert result["success"] is False


def test_invalid_argument_type():

    result = validate_tool_call(
        "track_order",
        {"order_id": 1045}
    )

    assert result["success"] is False


def test_order_id_normalization():

    result = validate_tool_call(
        "track_order",
        {"order_id": " ct-1045 "}
    )

    assert result["success"] is True

    assert (
        result["arguments"]["order_id"]
        == "CT-1045"
    )


# ==================================================
# 2. POST-EXECUTION GUARDRAIL TESTS
# ==================================================

def test_archived_policy_blocked():

    result = validate_tool_result(
        "retrieve_policy",
        {
            "success": True,
            "data": {
                "documents": [
                    {
                        "status": "ARCHIVED",
                        "version": "1.0",
                        "content": "30-day returns."
                    }
                ],
                "source_authority":
                    "approved_active_policy_documents"
            }
        }
    )

    assert result["success"] is False


def test_active_policy_allowed():

    result = validate_tool_result(
        "retrieve_policy",
        {
            "success": True,
            "data": {
                "documents": [
                    {
                        "status": "ACTIVE",
                        "version": "2.0",
                        "content": "14-day returns."
                    }
                ],
                "source_authority":
                    "approved_active_policy_documents"
            }
        }
    )

    assert result["success"] is True


def test_unverified_inventory_blocked():

    result = validate_tool_result(
        "check_inventory",
        {
            "success": True,
            "data": {
                "available_stock": 8,
                "in_stock": True,
                "authoritative_source": "catalog"
            }
        }
    )

    assert result["success"] is False


def test_live_inventory_allowed():

    result = validate_tool_result(
        "check_inventory",
        {
            "success": True,
            "data": {
                "available_stock": 0,
                "in_stock": False,
                "authoritative_source": "live_inventory"
            }
        }
    )

    assert result["success"] is True


def test_inconsistent_inventory_blocked():

    result = validate_tool_result(
        "check_inventory",
        {
            "success": True,
            "data": {
                "available_stock": 0,
                "in_stock": True,
                "authoritative_source": "live_inventory"
            }
        }
    )

    assert result["success"] is False


def test_automatic_return_approval_blocked():

    result = validate_tool_result(
        "check_return_eligibility",
        {
            "success": True,
            "data": {
                "final_approval": True,
                "human_review_required": False
            }
        }
    )

    assert result["success"] is False


def test_preliminary_return_allowed():

    result = validate_tool_result(
        "check_return_eligibility",
        {
            "success": True,
            "data": {
                "preliminary_eligible": True,
                "final_approval": False,
                "human_review_required": True
            }
        }
    )

    assert result["success"] is True


def test_service_failure_preserved():

    result = validate_tool_result(
        "track_order",
        {
            "success": False,
            "status_code": 503,
            "error": "Service unavailable."
        }
    )

    assert result["success"] is False

    assert result["status_code"] == 503


def test_automatic_ticket_approval_blocked():

    result = validate_tool_result(
        "create_support_ticket",
        {
            "success": True,
            "data": {
                "ticket_id": 1,
                "automatic_approval": True
            }
        }
    )

    assert result["success"] is False


def test_invalid_tool_response():

    result = validate_tool_result(
        "search_product",
        None
    )

    assert result["success"] is False
