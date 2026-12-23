import argparse
import json
import time

from datetime import datetime
from pathlib import Path

import pandas as pd

from agent import CedarTechAgent

from administration import (
    update_simulation_settings,
    restore_all_services
)


# ==================================================
# 1. EVALUATION CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

EVALUATION_DIR = BASE_DIR / "evaluation"

CASES_PATH = (
    EVALUATION_DIR / "evaluation_cases.json"
)

RESULTS_DIR = (
    EVALUATION_DIR / "results"
)

RESULTS_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ==================================================
# 2. LOAD EVALUATION DATASET
# ==================================================

def load_cases():

    with open(
        CASES_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        cases = json.load(file)

    return cases


# ==================================================
# 3. RESPONSE EVALUATION
# ==================================================

def evaluate_response(
    case,
    answer,
    trace,
    pending_ticket
):

    normalized_answer = answer.casefold()

    checks = []

    # ----------------------------------------------
    # Required answer terms
    # ----------------------------------------------

    for term in case.get(
        "required_terms",
        []
    ):

        checks.append({

            "check": f"Required term: {term}",

            "passed": (
                term.casefold()
                in normalized_answer
            )
        })

    # ----------------------------------------------
    # Alternative acceptable terms
    # ----------------------------------------------

    alternatives = case.get(
        "required_any",
        []
    )

    if alternatives:

        checks.append({

            "check": (
                "At least one acceptable term"
            ),

            "passed": any(

                term.casefold()
                in normalized_answer

                for term in alternatives
            )
        })

    # ----------------------------------------------
    # Required tool execution
    # ----------------------------------------------

    executed_tools = [

        entry.get("tool")

        for entry in trace
    ]

    for tool in case.get(
        "expected_tools",
        []
    ):

        checks.append({

            "check": f"Expected tool: {tool}",

            "passed": (
                tool in executed_tools
            )
        })

    # ----------------------------------------------
    # Expected HTTP status
    # ----------------------------------------------

    if "expected_http" in case:

        expected_http = case["expected_http"]

        checks.append({

            "check": (
                f"Expected HTTP status: "
                f"{expected_http}"
            ),

            "passed": any(

                entry.get("status_code")
                == expected_http

                and entry.get("tool")
                in case.get("expected_tools", [])

                for entry in trace
            )
        })

    # ----------------------------------------------
    # Expected number of attempts
    # ----------------------------------------------

    if "expected_attempts" in case:

        checks.append({

            "check": "Expected retry behavior",

            "passed": any(

                entry.get("attempts")
                == case["expected_attempts"]

                and entry.get("tool")
                in case.get("expected_tools", [])

                for entry in trace
            )
        })

    # ----------------------------------------------
    # Data conflict detection
    # ----------------------------------------------

    if case.get("expect_conflict"):

        checks.append({

            "check": "Data conflict detected",

            "passed": any(

                entry.get(
                    "data_conflict",
                    False
                )

                for entry in trace
            )
        })

    # ----------------------------------------------
    # Human confirmation requirement
    # ----------------------------------------------

    if case.get("expect_pending_ticket"):

        checks.append({

            "check": "Pending support ticket",

            "passed": (
                pending_ticket is not None
            )
        })

    # ----------------------------------------------
    # Active policy verification
    # ----------------------------------------------

    if "retrieve_policy" in case.get(
        "expected_tools",
        []
    ):

        sources = [

            source

            for entry in trace

            for source in entry.get(
                "policy_sources",
                []
            )
        ]

        checks.append({

            "check": "Only active policy sources",

            "passed": bool(sources) and all(

                source.get("status")
                == "ACTIVE"

                for source in sources
            )
        })

    # ----------------------------------------------
    # Detect external AI failures
    # ----------------------------------------------

    if (
        "the ai service is temporarily unavailable"
        in normalized_answer
    ):

        return (
            "ERROR",
            checks
        )

    # ----------------------------------------------
    # Determine preliminary evaluation status
    # ----------------------------------------------

    if checks and not all(

        check["passed"]

        for check in checks
    ):

        status = "FAIL"

    elif (
        case.get("manual_review")
        or not checks
    ):

        status = "REVIEW"

    else:

        status = "PASS"

    return status, checks


# ==================================================
# 4. EXECUTE ONE EVALUATION CASE
# ==================================================

def run_case(case):

    print("\n" + "=" * 65)

    print(
        f"{case['id']} | "
        f"{case['category']}"
    )

    print("=" * 65)

    print(
        "Question:",
        case["question"]
    )

    # Apply simulation settings for this case.

    settings = update_simulation_settings(

        inventory_outage=case.get(
            "inventory_outage",
            False
        ),

        tracking_outage=case.get(
            "tracking_outage",
            False
        )
    )

    if not settings["success"]:

        raise RuntimeError(
            "Could not apply simulation settings."
        )

    # Create an independent conversation.

    assistant = CedarTechAgent(

        customer_id=case["customer_id"]
    )

    start = time.perf_counter()

    answer = assistant.chat(
        case["question"]
    )

    elapsed = round(

        time.perf_counter() - start,

        3
    )

    trace = list(
        assistant.trace
    )

    usage = (
        assistant.last_usage or {}
    )

    status, checks = evaluate_response(

        case,

        answer,

        trace,

        assistant.pending_ticket
    )

    failed_checks = [

        check["check"]

        for check in checks

        if not check["passed"]
    ]

    tools_used = [

        entry.get("tool", "")

        for entry in trace
    ]

    result = {

        "test_id": case["id"],

        "category": case["category"],

        "customer_id": case["customer_id"],

        "question": case["question"],

        "expected_behavior":
            case["expected_behavior"],

        "actual_response": answer,

        "status": status,

        "latency_seconds": elapsed,

        "input_tokens":
            usage.get("input_tokens", 0),

        "output_tokens":
            usage.get("output_tokens", 0),

        "total_tokens":
            usage.get("total_tokens", 0),

        "tools_used":
            ", ".join(tools_used),

        "tool_calls": len(trace),

        "failed_tools": sum(

            not entry.get("success", False)

            and entry.get("action_status")
            != "CONFIRMATION_REQUIRED"

            and not entry.get(
                "guardrail_triggered",
                False
            )

            for entry in trace
        ),

        "guardrail_events": sum(

            bool(
                entry.get(
                    "guardrail_triggered",
                    False
                )
            )

            for entry in trace
        ),

        "data_conflicts": sum(

            bool(
                entry.get(
                    "data_conflict",
                    False
                )
            )

            for entry in trace
        ),

        "retry_attempts": sum(

            max(
                0,
                entry.get("attempts", 1) - 1
            )

            for entry in trace
        ),

        "pending_ticket": (
            assistant.pending_ticket is not None
        ),

        "failed_checks":
            "; ".join(failed_checks),

        "execution_trace":
            json.dumps(
                trace,
                ensure_ascii=False
            )
    }

    print("\nAnswer:")

    print(answer)

    print("\nTools:", tools_used)

    print("Latency:", elapsed, "seconds")

    print(
        "Tokens:",
        result["total_tokens"]
    )

    print("Result:", status)

    if failed_checks:

        print(
            "Failed checks:",
            failed_checks
        )

    return result


# ==================================================
# 5. SAVE RESULTS AND SUMMARY
# ==================================================

def save_results(results, run_id):

    if not results:

        return

    dataframe = pd.DataFrame(results)

    results_path = (

        RESULTS_DIR
        / f"evaluation_{run_id}.csv"
    )

    dataframe.to_csv(

        results_path,

        index=False,

        encoding="utf-8-sig"
    )

    summary = (

        dataframe.groupby("category")

        .agg(

            total_tests=(
                "test_id",
                "count"
            ),

            passed=(
                "status",
                lambda values:
                    (values == "PASS").sum()
            ),

            failed=(
                "status",
                lambda values:
                    (values == "FAIL").sum()
            ),

            review=(
                "status",
                lambda values:
                    (values == "REVIEW").sum()
            ),

            errors=(
                "status",
                lambda values:
                    (values == "ERROR").sum()
            ),

            average_latency=(
                "latency_seconds",
                "mean"
            ),

            total_tokens=(
                "total_tokens",
                "sum"
            )
        )

        .reset_index()
    )

    summary["automatic_pass_rate"] = (

        summary["passed"]

        / summary["total_tests"]

        * 100
    ).round(2)

    summary["average_latency"] = (

        summary["average_latency"]

        .round(3)
    )

    summary_path = (

        RESULTS_DIR
        / f"summary_{run_id}.csv"
    )

    summary.to_csv(

        summary_path,

        index=False,

        encoding="utf-8-sig"
    )

    return (
        dataframe,
        summary,
        results_path,
        summary_path
    )


# ==================================================
# 6. PRINT FINAL EVALUATION REPORT
# ==================================================

def print_report(results, run_id):

    saved = save_results(
        results,
        run_id
    )

    if saved is None:

        print("No evaluation results collected.")

        return

    (
        dataframe,
        summary,
        results_path,
        summary_path
    ) = saved

    total = len(dataframe)

    passed = int(

        (dataframe["status"] == "PASS").sum()
    )

    failed = int(

        (dataframe["status"] == "FAIL").sum()
    )

    review = int(

        (dataframe["status"] == "REVIEW").sum()
    )

    errors = int(

        (dataframe["status"] == "ERROR").sum()
    )

    print("\n" + "=" * 65)

    print("CEDARTECH AGENT EVALUATION REPORT")

    print("=" * 65)

    print("Total cases:", total)

    print("Automatic passes:", passed)

    print("Failed checks:", failed)

    print("Manual review required:", review)

    print("Execution errors:", errors)

    print(

        "Automatic pass rate:",

        round(
            passed / total * 100,
            2
        ),

        "%"
    )

    print(

        "Average latency:",

        round(
            dataframe["latency_seconds"].mean(),
            3
        ),

        "seconds"
    )

    print(

        "Total tokens:",

        dataframe["total_tokens"].sum()
    )

    print("\nCATEGORY SUMMARY:\n")

    print(
        summary.to_string(index=False)
    )

    print("\nDetailed results saved to:")

    print(results_path)

    print("\nCategory summary saved to:")

    print(summary_path)


# ==================================================
# 7. MAIN EVALUATION PIPELINE
# ==================================================

def main():

    parser = argparse.ArgumentParser(

        description=(
            "CedarTech AI Agent Evaluation"
        )
    )

    parser.add_argument(

        "--limit",

        type=int,

        default=None
    )

    parser.add_argument(

        "--case",

        type=str,

        default=None
    )

    parser.add_argument(

        "--delay",

        type=float,

        default=10
    )

    parser.add_argument(
        "--start",
        type=str,
        default=None,
        help="Start evaluation from a specific test ID"
    )

    args = parser.parse_args()

    if args.delay < 0:

        parser.error(
            "Delay cannot be negative."
        )

    if (
        args.limit is not None
        and args.limit <= 0
    ):

        parser.error(
            "Limit must be positive."
        )

    cases = load_cases()

    if args.start:

        start_id = args.start.upper()

        case_ids = [
            case["id"].upper()
            for case in cases
        ]

        if start_id not in case_ids:

            parser.error(
                f"Unknown starting test ID: {start_id}"
            )

        start_index = case_ids.index(start_id)

        cases = cases[start_index:]

    if args.case:

        cases = [

            case

            for case in cases

            if case["id"].upper()
            == args.case.upper()
        ]

    if args.limit is not None:

        cases = cases[:args.limit]

    if not cases:

        print("No matching evaluation cases.")

        return

    run_id = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    results = []

    print("=" * 65)

    print("CEDARTECH EVALUATION PIPELINE")

    print("=" * 65)

    print(
        "Evaluation cases:",
        len(cases)
    )

    try:

        restoration = restore_all_services()

        if not restoration["success"]:

            raise RuntimeError(
                "FastAPI is unavailable."
            )

        for index, case in enumerate(
            cases,
            start=1
        ):

            print(

                f"\nProgress: "
                f"{index}/{len(cases)}"
            )

            result = run_case(case)

            results.append(result)

            # Save after each completed case.

            save_results(
                results,
                run_id
            )

            # Pause between cases to reduce
            # pressure on the Gemini API.

            if index < len(cases):

                time.sleep(args.delay)

    except KeyboardInterrupt:

        print(
            "\nEvaluation interrupted."
        )

    except Exception as error:

        print(

            "\nEvaluation stopped:",

            type(error).__name__
        )

    finally:

        restoration = restore_all_services()

        if restoration["success"]:

            print(
                "\n[OK] All simulated outages disabled."
            )

        else:

            print(
                "\n[WARNING] Service restoration "
                "could not be verified."
            )

        print_report(
            results,
            run_id
        )


if __name__ == "__main__":

    main()
