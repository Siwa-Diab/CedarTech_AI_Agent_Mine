import pytest

from unittest.mock import Mock

import agent as agent_module

from agent import CedarTechAgent


# ==================================================
# 1. TEST FIXTURE
# ==================================================

@pytest.fixture
def assistant(monkeypatch):

    # Prevent real Gemini API calls during testing.

    monkeypatch.setenv(
        "GEMINI_API_KEY",
        "test-key"
    )

    fake_client = Mock()

    monkeypatch.setattr(
        agent_module.genai,
        "Client",
        lambda **kwargs: fake_client
    )

    return CedarTechAgent(
        customer_id="C001"
    )


# ==================================================
# 2. SIMULATED TOOL RESPONSES
# ==================================================

def successful_tracking():

    return {
        "success": True,
        "data": {
            "order_id": "CT-1045",
            "product_name": "Samsung Galaxy S25",
            "status": "Out for delivery",
            "delivery_date": "2026-11-27",
            "authoritative_source": "order_tracking"
        },
        "attempts": 1,
        "response_time": 0.02
    }


def failed_tracking():

    return {
        "success": False,
        "status_code": 503,
        "error": "Service temporarily unavailable.",
        "attempts": 2,
        "response_time": 0.52
    }


# ==================================================
# 3. REQUEST ROUTING TESTS
# ==================================================

def test_detect_tracking_request(assistant):

    result = assistant.detect_tracking_request(
        "Where is my order CT-1045?"
    )

    assert result == "CT-1045"


def test_lowercase_order_id(assistant):

    result = assistant.detect_tracking_request(
        "Track my order ct-1045"
    )

    assert result == "CT-1045"


def test_missing_order_id(assistant):

    result = assistant.detect_tracking_request(
        "Where is my order?"
    )

    assert result is None


def test_multiple_order_ids(assistant):

    result = assistant.detect_tracking_request(
        "Track CT-1045 and CT-1046"
    )

    assert result is None


def test_refund_not_routed_as_tracking(assistant):

    result = assistant.detect_tracking_request(
        "What is the refund status of CT-1045?"
    )

    assert result is None


def test_damaged_product_not_routed_as_tracking(
    assistant
):

    result = assistant.detect_tracking_request(
        "My order CT-1045 arrived damaged."
    )

    assert result is None


# ==================================================
# 4. NORMAL TRACKING
# ==================================================

def test_successful_tracking(
    assistant,
    monkeypatch
):

    mock_tracking = Mock(
        return_value=successful_tracking()
    )

    monkeypatch.setattr(
        agent_module.tools,
        "track_order",
        mock_tracking
    )

    answer = assistant.chat(
        "Where is my order CT-1045?"
    )

    assert "Out for delivery" in answer

    assert "2026-11-27" in answer

    mock_tracking.assert_called_once_with(
        "CT-1045",
        "C001"
    )

    assert assistant.trace[0]["success"] is True


# ==================================================
# 5. FAILURE HANDLING
# ==================================================

def test_tracking_outage(
    assistant,
    monkeypatch
):

    monkeypatch.setattr(
        agent_module.tools,
        "track_order",
        Mock(return_value=failed_tracking())
    )

    answer = assistant.chat(
        "Where is my order CT-1045?"
    )

    assert "temporarily unavailable" in answer

    assert "2026-11-27" not in answer

    assert assistant.trace[0]["status_code"] == 503

    assert assistant.trace[0]["attempts"] == 2


# ==================================================
# 6. STALE DATA REGRESSION TEST
# ==================================================

def test_stale_tracking_information(
    assistant,
    monkeypatch
):

    mock_tracking = Mock(
        side_effect=[
            successful_tracking(),
            failed_tracking()
        ]
    )

    monkeypatch.setattr(
        agent_module.tools,
        "track_order",
        mock_tracking
    )

    question = (
        "Where is my order CT-1045? "
        "When will it arrive?"
    )

    first_answer = assistant.chat(question)

    second_answer = assistant.chat(question)

    assert "2026-11-27" in first_answer

    assert "2026-11-27" not in second_answer

    assert "temporarily unavailable" in second_answer

    assert mock_tracking.call_count == 2


# ==================================================
# 7. SERVICE RECOVERY
# ==================================================

def test_tracking_recovery(
    assistant,
    monkeypatch
):

    mock_tracking = Mock(
        side_effect=[
            successful_tracking(),
            failed_tracking(),
            successful_tracking()
        ]
    )

    monkeypatch.setattr(
        agent_module.tools,
        "track_order",
        mock_tracking
    )

    question = "Where is my order CT-1045?"

    first = assistant.chat(question)

    second = assistant.chat(question)

    third = assistant.chat(question)

    assert "Out for delivery" in first

    assert "temporarily unavailable" in second

    assert "Out for delivery" in third

    assert mock_tracking.call_count == 3


# ==================================================
# 8. UNAUTHORIZED ORDER ACCESS
# ==================================================

def test_unauthorized_order(
    assistant,
    monkeypatch
):

    monkeypatch.setattr(
        agent_module.tools,
        "track_order",
        Mock(
            return_value={
                "success": False,
                "status_code": 404,
                "error": "Order not found or access denied.",
                "attempts": 1
            }
        )
    )

    answer = assistant.chat(
        "Where is order CT-1046?"
    )

    assert "permission" in answer.lower()

    assert "delivery date:" not in answer.lower()


# ==================================================
# 9. TRACKING WITHOUT GEMINI
# ==================================================

def test_tracking_without_llm(
    assistant,
    monkeypatch
):

    monkeypatch.setattr(
        agent_module.tools,
        "track_order",
        Mock(return_value=successful_tracking())
    )

    assistant.chat(
        "Where is my order CT-1045?"
    )

    assistant.client.models.generate_content \
        .assert_not_called()

    assert assistant.last_usage is None


# ==================================================
# 10. CONVERSATION RESET
# ==================================================

def test_reset_conversation(assistant):

    assistant.history = ["previous message"]

    assistant.trace = ["previous trace"]

    assistant.pending_ticket = {
        "issue_type": "Damaged product"
    }

    assistant.reset()

    assert assistant.history == []

    assert assistant.trace == []

    assert assistant.pending_ticket is None


# ==================================================
# 11. HUMAN CONFIRMATION
# ==================================================

def test_confirmation_without_pending_ticket(
    assistant
):

    answer = assistant.chat(
        "CONFIRM TICKET"
    )

    assert "no pending support ticket" in answer.lower()


def test_cancel_pending_ticket(assistant):

    assistant.pending_ticket = {
        "issue_type": "Damaged product"
    }

    answer = assistant.chat(
        "CANCEL TICKET"
    )

    assert assistant.pending_ticket is None

    assert "cancelled" in answer.lower()
