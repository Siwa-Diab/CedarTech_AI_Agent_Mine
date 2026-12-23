import os
import time
import json
import re

from dotenv import load_dotenv
from google import genai
from google.genai import types
from tracking_validator import get_tracking_clarification

import tools

from prompts import SYSTEM_PROMPT
from rag import retrieve_policy

from guardrails import (
    validate_tool_call,
    validate_tool_result,
    blocked
)


load_dotenv()

MODEL_NAME = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.1-flash-lite"
)

MAX_TOOL_ROUNDS = 6
MAX_TOOL_CALLS = 10
MAX_LLM_ATTEMPTS = 2


# ==================================================
# 1. TOOL DECLARATIONS
# ==================================================

def declare_tool(name, description, arguments, required):

    return types.FunctionDeclaration(
        name=name,
        description=description,
        parameters={
            "type": "OBJECT",
            "properties": {
                argument: {"type": "STRING"}
                for argument in arguments
            },
            "required": required
        }
    )


FUNCTIONS = [

    declare_tool(
        "retrieve_policy",
        "Retrieve current approved CedarTech policies.",
        ["query"],
        ["query"]
    ),

    declare_tool(
        "search_product",
        "Search the CedarTech product catalog.",
        ["query"],
        ["query"]
    ),

    declare_tool(
        "check_inventory",
        "Check authoritative live product availability.",
        ["product_id"],
        ["product_id"]
    ),

    declare_tool(
        "track_order",
        "Track an order owned by the current customer.",
        ["order_id"],
        ["order_id"]
    ),

    declare_tool(
        "check_promotions",
        "Retrieve active verified product discounts.",
        ["product_id"],
        ["product_id"]
    ),

    declare_tool(
        "check_return_eligibility",
        "Check preliminary return eligibility.",
        ["order_id"],
        ["order_id"]
    ),

    declare_tool(
        "create_support_ticket",
        "Propose a support ticket for human review.",
        [
            "issue_type",
            "description",
            "escalation_reason",
            "order_id"
        ],
        [
            "issue_type",
            "description",
            "escalation_reason"
        ]
    )
]


GEMINI_TOOLS = [
    types.Tool(
        function_declarations=FUNCTIONS
    )
]


# ==================================================
# 2. AGENT CLASS
# ==================================================

class CedarTechAgent:

    def __init__(self, customer_id):

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:

            raise ValueError(
                "Gemini API key missing."
            )

        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=15000)
        )

        self.customer_id = customer_id

        self.history = []

        self.trace = []

        self.pending_ticket = None

        self.last_response_time = 0

        self.last_usage = None


    # ==============================================
    # 3. VALIDATED TOOL EXECUTION
    # ==============================================

    def execute_tool(self, name, args):

        start = time.perf_counter()

        validation = validate_tool_call(
            name,
            args
        )

        if not validation["success"]:

            validation["response_time"] = round(
                time.perf_counter() - start,
                3
            )

            return validation

        clean_args = validation["arguments"]

        result = self._execute_tool(
            name,
            clean_args
        )

        result = validate_tool_result(
            name,
            result
        )

        result.setdefault(
            "response_time",
            round(
                time.perf_counter() - start,
                3
            )
        )

        return result


    def _execute_tool(self, name, args):

        try:

            if name == "retrieve_policy":

                return retrieve_policy(
                    args["query"]
                )

            elif name == "search_product":

                return tools.search_product(
                    args["query"]
                )

            elif name == "check_inventory":

                return tools.check_inventory(
                    args["product_id"]
                )

            elif name == "track_order":

                return tools.track_order(
                    args["order_id"],
                    self.customer_id
                )

            elif name == "check_promotions":

                return tools.check_promotions(
                    args["product_id"]
                )

            elif name == "check_return_eligibility":

                return tools.check_return_eligibility(
                    args["order_id"],
                    self.customer_id
                )

            elif name == "create_support_ticket":

                self.pending_ticket = {

                    "issue_type": args["issue_type"],

                    "description": args["description"],

                    "escalation_reason":
                        args["escalation_reason"],

                    "order_id":
                        args.get("order_id") or None
                }

                return {

                    "success": False,

                    "status": "CONFIRMATION_REQUIRED",

                    "message": (
                        "Ticket has not been created. "
                        "Ask the customer to confirm."
                    )
                }

            return blocked(
                "Unauthorized tool."
            )

        except (KeyError, TypeError):

            return {
                "success": False,
                "error": "Invalid tool arguments.",
                "error_type": "INVALID_ARGUMENTS"
            }

        except Exception:

            return {
                "success": False,
                "error": "Tool execution failed.",
                "error_type": "TOOL_EXECUTION_ERROR"
            }


    # ==============================================
    # 4. EXECUTION TRACE
    # ==============================================

    def record_trace(self, name, result):

        data = result.get("data") or {}

        self.trace.append({

            "tool": name,

            "success":
                result.get("success", False),

            "status_code":
                result.get("status_code"),

            "attempts":
                result.get("attempts", 1),

            "response_time":
                result.get("response_time", 0),

            "data_conflict":
                data.get("data_conflict", False),

            "error":
                result.get("error"),

            "error_type":
                result.get("error_type"),

            "action_status":
                result.get("status"),

            "guardrail_triggered": (
                result.get("error_type")
                == "GUARDRAIL_VIOLATION"
            ),

            "policy_sources": [

                {
                    "source": doc.get("source"),
                    "version": doc.get("version"),
                    "status": doc.get("status"),
                    "similarity": doc.get("similarity")
                }

                for doc in data.get("documents", [])

                if isinstance(doc, dict)
            ]
        })


    # ==============================================
    # 5. CONVERSATION MEMORY
    # ==============================================

    def remember_turn(self, message, answer):

        self.history.extend([

            types.Content(
                role="user",
                parts=[
                    types.Part.from_text(
                        text=message
                    )
                ]
            ),

            types.Content(
                role="model",
                parts=[
                    types.Part.from_text(
                        text=answer
                    )
                ]
            )
        ])

        # Keep only recent conversation messages.
        # Raw tool responses are not stored here.

        self.history = self.history[-12:]


    # ==============================================
    # 6. MANDATORY TRACKING ROUTE
    # ==============================================

    def detect_tracking_request(self, message):

        text = message.lower()

        order_ids = set(
            re.findall(
                r"\bCT-\d{4}\b",
                message.upper()
            )
        )

        # Only route straightforward requests
        # containing exactly one explicit order ID.

        if len(order_ids) != 1:

            return None

        # Complex requests remain with the LLM.

        excluded_words = [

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

        if any(
            word in text
            for word in excluded_words
        ):

            return None

        tracking_patterns = [

            r"\btrack\b",
            r"\btracking\b",
            r"\bwhere\b",
            r"\bstatus\b",
            r"\bdelivery\b",
            r"\barrive\b",
            r"\bshipped\b",
            r"\bdelivered\b",
            r"\bwhen\b",
            r"وين",
            r"متى",
            r"تتبع",
            r"حالة الطلب",
            r"يوصل"
        ]

        if any(
            re.search(pattern, text)
            for pattern in tracking_patterns
        ):

            return next(iter(order_ids))

        return None


    # ==============================================
    # 7. DETERMINISTIC TRACKING RESPONSE
    # ==============================================

    def handle_tracking_request(
        self,
        order_id,
        message
    ):

        result = self.execute_tool(
            "track_order",
            {"order_id": order_id}
        )

        self.record_trace(
            "track_order",
            result
        )

        arabic = bool(
            re.search(
                r"[\u0600-\u06FF]",
                message
            )
        )

        if not result.get("success"):

            status = result.get("status_code")

            if status in (401, 403, 404):

                if arabic:

                    return (
                        "لم أتمكن من العثور على الطلب "
                        "أو التحقق من صلاحية الوصول إليه."
                    )

                return (
                    "I could not find this order or "
                    "verify your permission to access it."
                )

            if arabic:

                return (
                    "خدمة تتبع الطلبات غير متاحة حالياً. "
                    "لا يمكنني تأكيد حالة الطلب أو موعد "
                    "التسليم. يرجى المحاولة لاحقاً."
                )

            return (
                "The order tracking service is "
                "temporarily unavailable. I cannot "
                "verify your current order status or "
                "delivery date. Please try again later "
                "or contact human support."
            )

        data = result["data"]

        delivery_date = data.get("delivery_date")

        if arabic:

            answer = (
                f"رقم الطلب: {data['order_id']}\n\n"
                f"المنتج: {data['product_name']}\n\n"
                f"حالة الطلب: {data['status']}\n\n"
            )

            if delivery_date:

                answer += (
                    f"تاريخ التسليم المسجل: "
                    f"{delivery_date}"
                )

            else:

                answer += (
                    "موعد التسليم غير مؤكد حالياً."
                )

            return answer

        answer = (
            f"**Order:** {data['order_id']}\n\n"
            f"**Product:** {data['product_name']}\n\n"
            f"**Current status:** {data['status']}\n\n"
        )

        if delivery_date:

            answer += (
                f"**Recorded delivery date:** "
                f"{delivery_date}\n\n"
            )

        else:

            answer += (
                "A delivery date is not currently "
                "confirmed.\n\n"
            )

        answer += (
            "This information was retrieved from "
            "the live CedarTech tracking service."
        )

        return answer


    # ==============================================
    # 8. HUMAN TICKET CONFIRMATION
    # ==============================================

    def confirm_ticket(self):

        if not self.pending_ticket:

            return (
                "There is no pending support ticket."
            )

        ticket = self.pending_ticket

        self.pending_ticket = None

        validation = validate_tool_call(
            "create_support_ticket",
            ticket
        )

        if not validation["success"]:

            self.record_trace(
                "create_support_ticket",
                validation
            )

            return (
                "The support ticket could not be "
                "submitted because its information "
                "is invalid."
            )

        clean_ticket = validation["arguments"]

        result = tools.create_support_ticket(
            customer_id=self.customer_id,
            **clean_ticket
        )

        result = validate_tool_result(
            "create_support_ticket",
            result
        )

        self.record_trace(
            "create_support_ticket",
            result
        )

        if result.get("success"):

            ticket_id = result["data"]["ticket_id"]

            return (
                f"Support ticket #{ticket_id} "
                "has been created for human review. "
                "No refund or replacement has "
                "been approved."
            )

        return (
            "I could not verify that the ticket "
            "was created. Please contact support."
        )


    # ==============================================
    # 9. GEMINI RETRY MECHANISM
    # ==============================================

    def generate_with_retry(
        self,
        contents,
        config
    ):

        for attempt in range(
            1,
            MAX_LLM_ATTEMPTS + 1
        ):

            try:

                return self.client.models.generate_content(
                    model=MODEL_NAME,
                    contents=contents,
                    config=config
                )

            except Exception as error:

                code = getattr(
                    error,
                    "code",
                    None
                )

                retryable = str(code) in (
                    "500",
                    "502",
                    "503",
                    "504"
                )

                print(
                    "Gemini attempt:",
                    attempt,
                    "Error:",
                    type(error).__name__,
                    "Code:",
                    code
                )

                if (
                    not retryable
                    or attempt == MAX_LLM_ATTEMPTS
                ):

                    raise

                time.sleep(2)


    # ==============================================
    # 10. MAIN CHAT FUNCTION
    # ==============================================

    def chat(self, user_message):

        self.trace = []

        self.last_usage = None

        self.last_response_time = 0

        start_time = time.perf_counter()

        user_message = user_message.strip()

        if not user_message:

            return "Please enter a question."

        try:

            # --------------------------------------
            # Explicit human confirmation
            # --------------------------------------

            if user_message.upper() == "CONFIRM TICKET":

                answer = self.confirm_ticket()

                self.remember_turn(
                    user_message,
                    answer
                )

                return answer

            if user_message.upper() == "CANCEL TICKET":

                self.pending_ticket = None

                answer = "Pending ticket cancelled."

                self.remember_turn(
                    user_message,
                    answer
                )

                return answer

            self.pending_ticket = None

            clarification = get_tracking_clarification(user_message)

            if clarification is not None:

                self.remember_turn(
                    user_message,
                    clarification
                )

                return clarification

            # --------------------------------------
            # Mandatory live tracking verification
            # --------------------------------------

            tracking_id = self.detect_tracking_request(
                user_message
            )

            if tracking_id:

                answer = self.handle_tracking_request(
                    tracking_id,
                    user_message
                )

                self.remember_turn(
                    user_message,
                    answer
                )

                return answer

            # --------------------------------------
            # LLM reasoning for other requests
            # --------------------------------------

            current_history = list(self.history)

            current_history.append(

                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=user_message
                        )
                    ]
                )
            )

            called_tools = set()

            tool_call_count = 0

            totals = {
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0
            }

            enhanced_prompt = (
                SYSTEM_PROMPT
                + "\n\n"
                + "Historical conversation messages "
                + "are not authoritative live data. "
                + "Always verify current stock, "
                + "prices, promotions, order status "
                + "and eligibility using fresh tools. "
                + "Never reuse old values when a "
                + "current tool call fails."
            )

            for round_number in range(
                MAX_TOOL_ROUNDS + 1
            ):

                final_round = (
                    round_number == MAX_TOOL_ROUNDS
                )

                config = types.GenerateContentConfig(

                    system_instruction=enhanced_prompt,

                    temperature=0.2,

                    tools=GEMINI_TOOLS,

                    automatic_function_calling=(
                        types.AutomaticFunctionCallingConfig(
                            disable=True
                        )
                    ),

                    tool_config=types.ToolConfig(

                        function_calling_config=(
                            types.FunctionCallingConfig(
                                mode=(
                                    "NONE"
                                    if final_round
                                    else "AUTO"
                                )
                            )
                        )
                    )
                )

                response = self.generate_with_retry(
                    current_history,
                    config
                )

                usage = response.usage_metadata

                if usage:

                    totals["input_tokens"] += (
                        usage.prompt_token_count or 0
                    )

                    totals["output_tokens"] += (
                        usage.candidates_token_count or 0
                    )

                    totals["total_tokens"] += (
                        usage.total_token_count or 0
                    )

                self.last_usage = totals.copy()

                if (
                    not response.candidates
                    or not response.candidates[0].content
                ):

                    break

                current_history.append(
                    response.candidates[0].content
                )

                function_calls = (
                    response.function_calls or []
                )

                # ----------------------------------
                # Final natural-language response
                # ----------------------------------

                if not function_calls:

                    answer = response.text

                    if answer:

                        if self.pending_ticket:

                            ticket = self.pending_ticket

                            answer += (
                                "\n\nProposed support ticket:"
                                f"\nIssue: {ticket['issue_type']}"
                                f"\nDescription: {ticket['description']}"
                                f"\nReason: {ticket['escalation_reason']}"
                                f"\nOrder: {ticket['order_id'] or 'Not specified'}"
                                "\n\nType CONFIRM TICKET "
                                "to submit, or CANCEL TICKET "
                                "to cancel."
                            )

                        self.remember_turn(
                            user_message,
                            answer
                        )

                        return answer

                    break

                if final_round:

                    break

                function_responses = []

                # ----------------------------------
                # Execute requested tools
                # ----------------------------------

                for call in function_calls:

                    name = call.name

                    args = dict(
                        call.args or {}
                    )

                    tool_call_count += 1

                    if tool_call_count > MAX_TOOL_CALLS:

                        result = blocked(
                            "Maximum tool execution "
                            "limit reached."
                        )

                        self.record_trace(
                            name,
                            result
                        )

                        self.pending_ticket = None

                        return (
                            "I could not complete your "
                            "request within the allowed "
                            "execution limit. Please "
                            "try a simpler request."
                        )

                    signature = (
                        name,
                        json.dumps(
                            args,
                            sort_keys=True
                        )
                    )

                    if signature in called_tools:

                        result = blocked(
                            "Repeated tool call blocked."
                        )

                    else:

                        called_tools.add(
                            signature
                        )

                        result = self.execute_tool(
                            name,
                            args
                        )

                    self.record_trace(
                        name,
                        result
                    )

                    # Deterministic fallback for
                    # failed live-data requests.

                    if (
                        name in (
                            "track_order",
                            "check_inventory",
                            "check_promotions",
                            "check_return_eligibility"
                        )
                        and not result.get("success")
                    ):

                        self.pending_ticket = None

                        if result.get("error_type") == "GUARDRAIL_VIOLATION":

                            if name in (
                                "track_order",
                                "check_return_eligibility"
                            ):

                                answer = (
                                    "Could you please provide a valid "
                                    "order ID, such as CT-1045?"
                                )

                            else:

                                answer = (
                                    "I need some additional or corrected "
                                    "information to process your request. "
                                    "Could you please clarify?"
                                )

                        elif result.get("status_code") in (
                            401, 403, 404
                        ):

                            answer = (
                                "I could not find the "
                                "requested information "
                                "or verify permission "
                                "to access it."
                            )

                        else:

                            answer = (
                                "I cannot currently verify "
                                "the requested information "
                                "using CedarTech's live "
                                "services. Please try again "
                                "later or contact support."
                            )

                        self.remember_turn(
                            user_message,
                            answer
                        )

                        return answer

                    # Never expose obsolete catalog
                    # stock as live inventory.

                    if (
                        name == "check_inventory"
                        and result.get("success")
                    ):

                        result = {

                            **result,

                            "data": {

                                key: value

                                for key, value
                                in result["data"].items()

                                if key != "catalog_stock"
                            }
                        }

                    part = types.Part.from_function_response(
                        name=name,
                        response=result
                    )

                    if getattr(call, "id", None):

                        part.function_response.id = call.id

                    function_responses.append(
                        part
                    )

                current_history.append(

                    types.Content(
                        role="user",
                        parts=function_responses
                    )
                )

            self.pending_ticket = None

            return (
                "I could not complete your request "
                "within the allowed execution limit. "
                "Please try again or contact support."
            )

        except Exception as error:

            self.pending_ticket = None

            print(
                "Agent error:",
                type(error).__name__,
                "Code:",
                getattr(
                    error,
                    "code",
                    "Unknown"
                )
            )

            return (
                "The AI service is temporarily "
                "unavailable. Please try again later."
            )

        finally:

            self.last_response_time = round(
                time.perf_counter() - start_time,
                3
            )


    # ==============================================
    # 11. RESET CONVERSATION
    # ==============================================

    def reset(self):

        self.history = []

        self.trace = []

        self.pending_ticket = None

        self.last_usage = None

        self.last_response_time = 0
