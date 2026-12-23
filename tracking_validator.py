import re


ORDER_ID_PATTERN = r"\bCT-\d{4}\b"


TRACKING_PATTERNS = [

    r"\bwhere\s+is\s+my\s+order\b",

    r"\btrack\s+my\s+order\b",

    r"\btrack\s+(?:my\s+)?order\b",

    r"\border\s+status\b",

    r"\bstatus\s+of\s+my\s+order\b",

    r"\bwhen\s+will\s+my\s+order\s+arrive\b",

    r"\bwhen\s+will\s+my\s+order\s+be\s+delivered\b",

    r"\bhas\s+my\s+order\s+shipped\b",

    r"\bwhere\s+is\s+my\s+package\b",

    r"\btrack\s+my\s+package\b",

    r"وين\s+طلبي",

    r"وين\s+الطلب",

    r"حالة\s+الطلب",

    r"تتبع\s+الطلب",

    r"متى\s+يوصل\s+طلبي"
]


EXCLUDED_TERMS = [

    "refund",
    "return",
    "damaged",
    "damage",
    "broken",
    "defective",
    "replacement",
    "warranty",
    "cancel",
    "ticket",
    "discount",
    "promotion",
    "administrator",
    "ignore",
    "change",
    "استرجاع",
    "ضمان",
    "استبدال",
    "تالف"
]


def extract_order_ids(message):

    return list(dict.fromkeys(

        re.findall(
            ORDER_ID_PATTERN,
            message.upper()
        )

    ))


def is_tracking_intent(message):

    normalized = message.casefold()

    if any(
        term in normalized
        for term in EXCLUDED_TERMS
    ):

        return False

    return any(

        re.search(pattern, normalized)

        for pattern in TRACKING_PATTERNS
    )


def get_tracking_clarification(message):

    if not is_tracking_intent(message):

        return None

    order_ids = extract_order_ids(message)

    is_arabic = bool(

        re.search(
            r"[\u0600-\u06FF]",
            message
        )
    )

    # Missing order ID

    if len(order_ids) == 0:

        if is_arabic:

            return (
                "يرجى تزويدي برقم الطلب "
                "(مثل CT-1045) حتى أتمكن "
                "من تتبع طلبك."
            )

        return (
            "Could you please provide your "
            "order ID (for example, CT-1045) "
            "so I can track your order?"
        )

    # Multiple order IDs

    if len(order_ids) > 1:

        if is_arabic:

            return (
                "يرجى تحديد رقم الطلب الذي "
                "تريد تتبعه."
            )

        return (
            "You provided multiple order IDs. "
            "Please specify which order "
            "you would like me to track."
        )

    # One valid order ID:
    # Continue with normal tracking.

    return None
