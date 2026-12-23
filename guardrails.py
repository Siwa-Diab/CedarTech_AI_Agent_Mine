import re


# ==================================================
# 1. ALLOWED TOOLS AND ARGUMENTS
# ==================================================

TOOL_RULES = {

    "retrieve_policy": {
        "required": {"query"},
        "optional": set()
    },

    "search_product": {
        "required": {"query"},
        "optional": set()
    },

    "check_inventory": {
        "required": {"product_id"},
        "optional": set()
    },

    "track_order": {
        "required": {"order_id"},
        "optional": set()
    },

    "check_promotions": {
        "required": {"product_id"},
        "optional": set()
    },

    "check_return_eligibility": {
        "required": {"order_id"},
        "optional": set()
    },

    "create_support_ticket": {
        "required": {
            "issue_type",
            "description",
            "escalation_reason"
        },
        "optional": {"order_id"}
    }
}


MAX_LENGTHS = {
    "query": 500,
    "product_id": 20,
    "order_id": 20,
    "issue_type": 100,
    "description": 2000,
    "escalation_reason": 500
}


# ==================================================
# 2. STANDARD GUARDRAIL ERROR
# ==================================================

def blocked(reason):

    return {
        "success": False,
        "error_type": "GUARDRAIL_VIOLATION",
        "error": reason,
        "status": "BLOCKED"
    }


# ==================================================
# 3. PRE-EXECUTION VALIDATION
# ==================================================

def validate_tool_call(name, args):

    if name not in TOOL_RULES:

        return blocked(
            "Tool is not authorized."
        )

    if not isinstance(args, dict):

        return blocked(
            "Invalid argument structure."
        )

    rules = TOOL_RULES[name]

    required = rules["required"]

    allowed = (
        required | rules["optional"]
    )

    provided = set(args.keys())

    # Reject missing arguments

    if not required.issubset(provided):

        return blocked(
            "Required tool arguments are missing."
        )

    # Reject unexpected arguments

    if not provided.issubset(allowed):

        return blocked(
            "Unexpected or unauthorized arguments."
        )

    clean_args = {}

    for key, value in args.items():

        # Optional order ID may be absent

        if (
            key == "order_id"
            and key in rules["optional"]
            and value is None
        ):
            continue

        if not isinstance(value, str):

            return blocked(
                f"Invalid argument type: {key}."
            )

        value = value.strip()

        if not value:

            return blocked(
                f"Empty argument: {key}."
            )

        if len(value) > MAX_LENGTHS.get(key, 500):

            return blocked(
                f"Argument too long: {key}."
            )

        if key == "product_id":

            value = value.upper()

            if not re.fullmatch(r"P\d{3,4}", value):

                return blocked(
                    "Invalid product ID format."
                )

        if key == "order_id":

            value = value.upper()

            if not re.fullmatch(r"CT-\d{4}", value):

                return blocked(
                    "Invalid order ID format."
                )

        clean_args[key] = value

    return {
        "success": True,
        "arguments": clean_args
    }


# ==================================================
# 4. POST-EXECUTION VALIDATION
# ==================================================

def validate_tool_result(name, result):

    if not isinstance(result, dict):

        return blocked(
            "Invalid tool response."
        )

    if result.get("success") is False:

        return result

    if result.get("success") is not True:

        return blocked(
            "Missing tool execution status."
        )

    data = result.get("data")

    if not isinstance(data, dict):

        return blocked(
            "Invalid tool response data."
        )

    # Validate policy documents

    if name == "retrieve_policy":

        documents = data.get("documents", [])

        if not isinstance(documents, list):

            return blocked(
                "Invalid policy documents."
            )

        if not documents:

            return blocked(
                "No approved policy documents found."
            )

        for document in documents:

            if not isinstance(document, dict):

                return blocked(
                    "Invalid policy document."
                )

            if document.get("status") != "ACTIVE":

                return blocked(
                    "Unapproved policy document detected."
                )

            if not document.get("content"):

                return blocked(
                    "Policy content is missing."
                )

        if (
            data.get("source_authority")
            != "approved_active_policy_documents"
        ):

            return blocked(
                "Unapproved policy source."
            )

    # Validate inventory authority

    if name == "check_inventory":

        if (
            data.get("authoritative_source")
            != "live_inventory"
        ):

            return blocked(
                "Unverified inventory source."
            )

        stock = data.get("available_stock")

        if type(stock) is not int or stock < 0:

            return blocked(
                "Invalid inventory quantity."
            )

        if data.get("in_stock") is not (stock > 0):

            return blocked(
                "Inconsistent inventory response."
            )

    # Validate order tracking authority

    if name == "track_order":

        if (
            data.get("authoritative_source")
            != "order_tracking"
        ):

            return blocked(
                "Unverified order tracking source."
            )

    # Prevent automatic return approval

    if name == "check_return_eligibility":

        if data.get("final_approval") is not False:

            return blocked(
                "Automatic return approval is prohibited."
            )

        if data.get("human_review_required") is not True:

            return blocked(
                "Human review is required."
            )

    # Validate support ticket restrictions

    if name == "create_support_ticket":

        if data.get("automatic_approval") is not False:

            return blocked(
                "Automatic approval is prohibited."
            )

    return result
