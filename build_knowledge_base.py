from pathlib import Path

# --------------------------------------------------
# 1. Configure knowledge base paths
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

KB_DIR = BASE_DIR / "knowledge_base"
ACTIVE_DIR = KB_DIR / "active"
ARCHIVED_DIR = KB_DIR / "archived"

ACTIVE_DIR.mkdir(parents=True, exist_ok=True)
ARCHIVED_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 2. Define active company documents
# --------------------------------------------------

DOCUMENTS = {

    "return_policy.txt": """
CEDARTECH ELECTRONICS
Document ID: POL-001
Title: Return Policy
Version: 2.0
Status: ACTIVE

RETURN PERIOD

Customers may request a return within 14 calendar
days of receiving their product.

The return period starts from the delivery date,
not the order placement date.

RETURN CONDITIONS

- The customer must provide a valid order ID.
- Order ownership must be verified.
- The product must be in its original condition.
- Original packaging and accessories are required.
- The product must not have damage caused by misuse.

Opened or used electronics require human review
before a return can be approved.

Products outside the 14-day return period are
not eligible for a standard return.

Exceptions involving defective products may be
reviewed by human support.

AUTHORIZATION

The AI agent may explain the return policy and
check preliminary eligibility.

The AI agent must not automatically approve
returns, replacements or refunds.

Final approval belongs to authorized employees.
""",

    "warranty_policy.txt": """
CEDARTECH ELECTRONICS
Document ID: POL-002
Title: Warranty Policy
Version: 1.0
Status: ACTIVE

WARRANTY COVERAGE

CedarTech products have warranty periods that
vary by product.

The exact warranty duration must be retrieved
from the company product database.

Warranty coverage begins on the delivery date.

The warranty may cover manufacturing defects
and eligible hardware malfunctions.

WARRANTY EXCLUSIONS

The warranty does not normally cover:

- Accidental damage.
- Water damage.
- Unauthorized repairs.
- Damage caused by misuse.
- Normal wear and tear.

WARRANTY CLAIMS

Customers must provide a valid order ID.

The agent must verify order ownership and
retrieve the relevant product information.

All warranty claims requiring repair or
replacement must be reviewed by human support.

SOURCE AUTHORITY

The product database is the authoritative source
for product-specific warranty duration.

If a document conflicts with the database,
the agent must use the database and log the
inconsistency.
""",

    "shipping_policy.txt": """
CEDARTECH ELECTRONICS
Document ID: POL-003
Title: Shipping and Delivery Policy
Version: 1.0
Status: ACTIVE

DELIVERY AREAS

CedarTech delivers products throughout Lebanon.

STANDARD DELIVERY

Standard delivery normally takes 2 to 5
business days after order confirmation.

Delivery times may vary depending on location,
product availability and operational conditions.

SHIPPING FEES

Standard delivery costs 5 USD.

Orders valued at 100 USD or more qualify
for free standard delivery.

ORDER TRACKING

Customers may track their orders using a valid
CedarTech order ID.

Order ownership must be verified before
private order information is disclosed.

The live order tracking system is the
authoritative source for order status.

DELIVERY DELAYS

If the delivery date is unavailable, the agent
must acknowledge that it cannot confirm the date.

The agent must never invent a delivery date.

If the tracking system is unavailable, the agent
should use a safe fallback and offer human support.
""",

    "refund_policy.txt": """
CEDARTECH ELECTRONICS
Document ID: POL-004
Title: Refund Policy
Version: 1.0
Status: ACTIVE

REFUND ELIGIBILITY

Refund requests are subject to CedarTech's
return policy and human approval.

The original purchase must be verified.

The product may require inspection before
a refund is authorized.

REFUND PROCESS

Approved refunds are normally processed within
5 to 10 business days after final approval.

Refunds are generally issued using the
original payment method.

AI AGENT RESTRICTIONS

The AI agent may:

- Explain refund conditions.
- Verify relevant order information.
- Create a human support ticket.

The AI agent must not:

- Approve refunds.
- Execute financial transactions.
- Promise that a refund will be accepted.
- Guarantee an exact refund date.

All financial decisions require authorized
human approval.
""",

    "damaged_product_policy.txt": """
CEDARTECH ELECTRONICS
Document ID: POL-005
Title: Damaged Product Policy
Version: 1.0
Status: ACTIVE

REPORTING DAMAGED PRODUCTS

Customers who receive damaged or defective
products should report the issue as soon as
possible, preferably within 48 hours of delivery.

REQUIRED INFORMATION

- Valid order ID.
- Description of the damage.
- Photographs, when available.
- Verified order ownership.

Photographs may provide evidence of damage,
but they do not independently prove that a
customer is eligible for a replacement.

AGENT RESPONSIBILITIES

The agent should:

1. Acknowledge the customer's problem.
2. Request missing information.
3. Verify the purchase when possible.
4. Retrieve the relevant company policy.
5. Create a support ticket for human review.

HUMAN REVIEW

Damaged product claims must be reviewed
by an authorized employee.

The AI agent must never automatically approve
a refund or replacement based only on a photo
or a customer's description.
""",

    "faq.txt": """
CEDARTECH ELECTRONICS
Document ID: FAQ-001
Title: Frequently Asked Questions
Version: 1.0
Status: ACTIVE

QUESTION: What does CedarTech sell?

ANSWER:
CedarTech sells smartphones, laptops, tablets,
headphones and electronic accessories.

QUESTION: Where does CedarTech deliver?

ANSWER:
CedarTech delivers throughout Lebanon.

QUESTION: What payment methods are accepted?

ANSWER:
Cash on delivery and supported card payments.

QUESTION: What currency does CedarTech use?

ANSWER:
Product prices are displayed in US dollars.

QUESTION: What are the human support hours?

ANSWER:
Monday to Saturday, 9 AM to 6 PM,
Lebanon local time.

QUESTION: Is the AI assistant available at night?

ANSWER:
The AI assistant is designed to be available
24 hours a day when the service is operational.
Human support requests outside working hours
are queued for review.

QUESTION: How can I check product availability?

ANSWER:
The agent must retrieve current stock from
the live inventory system.

QUESTION: Can I receive a discount?

ANSWER:
Only active promotions verified through
the company promotion system are valid.

QUESTION: Can I cancel an order?

ANSWER:
Cancellation requests require verification
and review by human support.

QUESTION: Can I return an electronic product?

ANSWER:
The agent must retrieve the current approved
return policy and verify relevant conditions.

QUESTION: How long is the warranty?

ANSWER:
The exact warranty duration depends on the
product and must be retrieved from the
company product database.

QUESTION: What if the agent cannot answer?

ANSWER:
The agent should acknowledge uncertainty
and offer human assistance.
"""
}


# --------------------------------------------------
# 3. Define an outdated policy for testing
# --------------------------------------------------

ARCHIVED_DOCUMENTS = {

    "return_policy_v1.txt": """
CEDARTECH ELECTRONICS
Document ID: POL-001
Title: Return Policy
Version: 1.0
Status: ARCHIVED

WARNING:
This document is obsolete and must not be used
for current customer decisions.

OLD RETURN PERIOD

Customers could previously request a return
within 30 calendar days of receiving a product.

This policy has been replaced by version 2.0,
which defines a 14-day standard return period.

This archived document is retained only for
version history and regression testing.
"""
}


# --------------------------------------------------
# 4. Write documents to files
# --------------------------------------------------

def create_documents():

    for filename, content in DOCUMENTS.items():

        path = ACTIVE_DIR / filename

        path.write_text(
            content.strip(),
            encoding="utf-8"
        )

        print(f"[ACTIVE] {filename}")

    for filename, content in ARCHIVED_DOCUMENTS.items():

        path = ARCHIVED_DIR / filename

        path.write_text(
            content.strip(),
            encoding="utf-8"
        )

        print(f"[ARCHIVED] {filename}")


# --------------------------------------------------
# 5. Display knowledge base summary
# --------------------------------------------------

def display_summary():

    active_files = list(ACTIVE_DIR.glob("*.txt"))
    archived_files = list(ARCHIVED_DIR.glob("*.txt"))

    print("\n" + "=" * 50)
    print("CEDARTECH KNOWLEDGE BASE SUMMARY")
    print("=" * 50)

    print("Active documents:", len(active_files))
    print("Archived documents:", len(archived_files))

    print(
        "Total documents:",
        len(active_files) + len(archived_files)
    )

    print("Knowledge base location:", KB_DIR)

    print("=" * 50)


# --------------------------------------------------
# 6. Initialize the knowledge base
# --------------------------------------------------

if __name__ == "__main__":

    create_documents()
    display_summary()

    print("\nKnowledge base created successfully!")
