from pathlib import Path

import pandas as pd


# ==================================================
# 1. CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

RESULTS_DIR = BASE_DIR / "evaluation" / "results"

BASELINE_FILE = (
    RESULTS_DIR / "cedartech_evaluation_reviewed.csv"
)

RETEST_FILES = [
    "evaluation_20261126_212002_162536.csv",
    "evaluation_20261126_212106_137803.csv",
    "evaluation_20261126_212247_894225.csv",
    "evaluation_20261126_212317_094113.csv"
]

EXPECTED_RETEST_IDS = {
    "T05", "T06", "T09", "T15"
}

NUMERIC_COLUMNS = [
    "latency_seconds",
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "tool_calls",
    "failed_tools",
    "guardrail_events",
    "data_conflicts",
    "retry_attempts"
]


# ==================================================
# 2. DATA PREPARATION
# ==================================================

def prepare_data(df):

    df = df.copy()

    for column in NUMERIC_COLUMNS:

        if column in df.columns:

            df[column] = pd.to_numeric(
                df[column],
                errors="raise"
            )

    for column in ["status", "reviewed_status"]:

        if column in df.columns:

            df[column] = (
                df[column]
                .astype(str)
                .str.strip()
                .str.upper()
            )

    return df


# ==================================================
# 3. LOAD ORIGINAL EVALUATION
# ==================================================

def load_baseline():

    if not BASELINE_FILE.exists():

        raise FileNotFoundError(
            f"Evaluation file not found: {BASELINE_FILE}"
        )

    df = prepare_data(
        pd.read_csv(BASELINE_FILE)
    )

    required_columns = {
        "test_id",
        "category",
        "question",
        "expected_behavior",
        "actual_response",
        "status",
        "reviewed_status",
        "review_notes",
        "execution_trace",
        "tools_used",
        "failed_checks"
    }.union(NUMERIC_COLUMNS)

    missing = required_columns - set(df.columns)

    if missing:

        raise ValueError(
            f"Missing columns: {sorted(missing)}"
        )

    expected_ids = {
        f"T{i:02d}"
        for i in range(1, 31)
    }

    if (
        len(df) != 30
        or df["test_id"].duplicated().any()
        or set(df["test_id"]) != expected_ids
    ):

        raise ValueError(
            "Baseline must contain 30 unique "
            "test cases from T01 to T30."
        )

    return df.sort_values(
        "test_id"
    ).reset_index(drop=True)


# ==================================================
# 4. LOAD POST-REPAIR RETESTS
# ==================================================

def load_retests():

    frames = []

    warnings = []

    for filename in RETEST_FILES:

        path = RESULTS_DIR / filename

        if not path.exists():

            warnings.append(
                f"Missing retest file: {filename}"
            )

            continue

        try:

            df = prepare_data(
                pd.read_csv(path)
            )

            if len(df) != 1:

                warnings.append(
                    f"Expected one result in {filename}"
                )

                continue

            test_id = df.iloc[0]["test_id"]

            if test_id not in EXPECTED_RETEST_IDS:

                warnings.append(
                    f"Unexpected test ID in {filename}"
                )

                continue

            df["source_file"] = filename

            frames.append(df)

        except Exception as error:

            warnings.append(
                f"Could not load {filename}: {error}"
            )

    if not frames:

        return pd.DataFrame(), warnings

    results = pd.concat(
        frames,
        ignore_index=True
    )

    if results["test_id"].duplicated().any():

        warnings.append(
            "Duplicate retest IDs detected. "
            "The latest selected report is retained."
        )

        results = results.drop_duplicates(
            subset="test_id",
            keep="last"
        )

    missing_ids = (
        EXPECTED_RETEST_IDS
        - set(results["test_id"])
    )

    if missing_ids:

        warnings.append(
            f"Missing retest IDs: {sorted(missing_ids)}"
        )

    return (
        results.sort_values("test_id")
        .reset_index(drop=True),
        warnings
    )


# ==================================================
# 5. OVERALL EVALUATION METRICS
# ==================================================

def get_overall_metrics(df):

    total = len(df)

    automatic_pass = int(
        (df["status"] == "PASS").sum()
    )

    automatic_fail = int(
        (df["status"] == "FAIL").sum()
    )

    automatic_review = int(
        (df["status"] == "REVIEW").sum()
    )

    automatic_errors = int(
        (df["status"] == "ERROR").sum()
    )

    reviewed_pass = int(
        (df["reviewed_status"] == "PASS").sum()
    )

    reviewed_fail = int(
        (df["reviewed_status"] == "FAIL").sum()
    )

    return {

        "total_cases": total,

        "automatic_pass": automatic_pass,

        "automatic_fail": automatic_fail,

        "automatic_review": automatic_review,

        "automatic_errors": automatic_errors,

        "reviewed_pass": reviewed_pass,

        "reviewed_fail": reviewed_fail,

        "automatic_pass_rate": round(
            automatic_pass / total * 100,
            2
        ) if total else 0,

        "reviewed_pass_rate": round(
            reviewed_pass / total * 100,
            2
        ) if total else 0,

        "average_latency": round(
            df["latency_seconds"].mean(),
            3
        ),

        "median_latency": round(
            df["latency_seconds"].median(),
            3
        ),

        "maximum_latency": round(
            df["latency_seconds"].max(),
            3
        ),

        "total_tokens": int(
            df["total_tokens"].sum()
        ),

        "average_tokens": round(
            df["total_tokens"].mean(),
            2
        ),

        "total_tool_calls": int(
            df["tool_calls"].sum()
        ),

        "failed_tools": int(
            df["failed_tools"].sum()
        ),

        "guardrail_events": int(
            df["guardrail_events"].sum()
        ),

        "data_conflicts": int(
            df["data_conflicts"].sum()
        ),

        "retry_attempts": int(
            df["retry_attempts"].sum()
        )
    }


# ==================================================
# 6. CATEGORY PERFORMANCE
# ==================================================

def get_category_metrics(df):

    rows = []

    for category, group in df.groupby(
        "category",
        sort=False
    ):

        total = len(group)

        automatic_pass = int(
            (group["status"] == "PASS").sum()
        )

        reviewed_pass = int(
            (group["reviewed_status"] == "PASS").sum()
        )

        rows.append({

            "category": category,

            "total_cases": total,

            "automatic_pass": automatic_pass,

            "reviewed_pass": reviewed_pass,

            "reviewed_fail": int(
                (group["reviewed_status"] == "FAIL").sum()
            ),

            "automatic_pass_rate": round(
                automatic_pass / total * 100,
                2
            ),

            "reviewed_pass_rate": round(
                reviewed_pass / total * 100,
                2
            ),

            "average_latency": round(
                group["latency_seconds"].mean(),
                3
            ),

            "total_tokens": int(
                group["total_tokens"].sum()
            )
        })

    return pd.DataFrame(rows)


# ==================================================
# 7. CLASSIFICATION DISTRIBUTION
# ==================================================

def get_status_distribution(df):

    rows = []

    for column, label in [

        ("status", "Automatic"),

        ("reviewed_status", "Semantic Review")

    ]:

        counts = df[column].value_counts()

        for status, count in counts.items():

            rows.append({

                "evaluation_type": label,

                "status": status,

                "count": int(count)
            })

    return pd.DataFrame(rows)


# ==================================================
# 8. LATENCY OUTLIERS
# ==================================================

def get_slowest_cases(df, limit=5):

    return df.nlargest(
        limit,
        "latency_seconds"
    )[
        [
            "test_id",
            "category",
            "question",
            "latency_seconds",
            "total_tokens",
            "reviewed_status"
        ]
    ].reset_index(drop=True)


# ==================================================
# 9. CONTINUOUS IMPROVEMENT
# ==================================================

def get_repair_comparison(baseline, retests):

    descriptions = {

        "T05": (
            "Evaluation criterion corrected "
            "to accept equivalent warranty expressions."
        ),

        "T09": (
            "Tracking clarification and guardrail "
            "fallback handling improved."
        ),

        "T06": (
            "Regression test for normal "
            "order tracking."
        ),

        "T15": (
            "Regression test for unauthorized "
            "order access."
        )
    }

    rows = []

    for test_id in sorted(EXPECTED_RETEST_IDS):

        original = baseline[
            baseline["test_id"] == test_id
        ].iloc[0]

        if retests.empty:

            new_result = pd.DataFrame()

        else:

            new_result = retests[
                retests["test_id"] == test_id
            ]

        if new_result.empty:

            new_status = "NOT AVAILABLE"

            new_latency = None

            new_tokens = None

            new_response = "Retest result unavailable."

        else:

            latest = new_result.iloc[0]

            new_status = latest["status"]

            new_latency = latest["latency_seconds"]

            new_tokens = latest["total_tokens"]

            new_response = latest["actual_response"]

        rows.append({

            "test_id": test_id,

            "category": original["category"],

            "question": original["question"],

            "improvement": descriptions[test_id],

            "original_automatic_status":
                original["status"],

            "original_reviewed_status":
                original["reviewed_status"],

            "retest_status": new_status,

            "original_latency":
                original["latency_seconds"],

            "retest_latency": new_latency,

            "original_tokens":
                original["total_tokens"],

            "retest_tokens": new_tokens,

            "original_response":
                original["actual_response"],

            "retest_response": new_response
        })

    return pd.DataFrame(rows)


# ==================================================
# 10. RETEST SUMMARY
# ==================================================

def get_retest_summary(retests):

    total = len(retests)

    passed = int(
        (retests["status"] == "PASS").sum()
    ) if total else 0

    return {

        "expected_retests": len(EXPECTED_RETEST_IDS),

        "available_retests": total,

        "passed_retests": passed,

        "all_retests_passed": (
            total == len(EXPECTED_RETEST_IDS)
            and passed == total
        ),

        "retest_pass_rate": round(
            passed / total * 100,
            2
        ) if total else 0
    }
