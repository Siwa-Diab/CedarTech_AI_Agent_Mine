import json

import pandas as pd
import plotly.express as px
import streamlit as st

from evaluation_analysis import (
    load_baseline,
    load_retests,
    get_overall_metrics,
    get_category_metrics,
    get_status_distribution,
    get_slowest_cases,
    get_repair_comparison,
    get_retest_summary
)


# ==================================================
# 1. VISUAL CONFIGURATION
# ==================================================

COLORS = {

    "PASS": "#2DD4BF",

    "FAIL": "#FB7185",

    "REVIEW": "#FBBF24",

    "ERROR": "#8B5CF6",

    "NOT AVAILABLE": "#94A3B8"
}


# ==================================================
# 2. OVERVIEW
# ==================================================

def render_overview(df, metrics):

    st.subheader("Evaluation Overview")

    st.caption(
        "Original 30-scenario evaluation baseline. "
        "Historical results are preserved."
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Test Scenarios",
        metrics["total_cases"]
    )

    c2.metric(
        "Automatic Pass Rate",
        f"{metrics['automatic_pass_rate']:.2f}%"
    )

    c3.metric(
        "Reviewed Pass Rate",
        f"{metrics['reviewed_pass_rate']:.2f}%"
    )

    c4.metric(
        "Reviewed Failures",
        metrics["reviewed_fail"]
    )

    st.divider()

    distribution = get_status_distribution(df)

    left, right = st.columns(2)

    for column, evaluation_type in [

        (left, "Automatic"),

        (right, "Semantic Review")

    ]:

        with column:

            chart_data = distribution[
                distribution["evaluation_type"]
                == evaluation_type
            ]

            fig = px.pie(

                chart_data,

                names="status",

                values="count",

                hole=0.55,

                title=evaluation_type,

                color="status",

                color_discrete_map=COLORS
            )

            fig.update_traces(
                textposition="inside",
                textinfo="label+value+percent"
            )

            fig.update_layout(
                height=350,
                margin=dict(l=10, r=10, t=50, b=10)
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

    st.info(
        "Automatic evaluation uses predefined checks. "
        "Semantic review examines the actual response "
        "and execution trace against expected behavior."
    )

    st.subheader("Governance and Reliability Evidence")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Guardrail Events",
        metrics["guardrail_events"]
    )

    c2.metric(
        "Data Conflicts",
        metrics["data_conflicts"]
    )

    c3.metric(
        "Additional Retries",
        metrics["retry_attempts"]
    )

    c4.metric(
        "Failed Tool Calls",
        metrics["failed_tools"]
    )

    st.caption(
        "Some failed tool calls are intentional, "
        "including unauthorized access attempts "
        "and simulated service outages."
    )


# ==================================================
# 3. CATEGORY PERFORMANCE
# ==================================================

def render_categories(df):

    st.subheader("Performance by Capability")

    categories = get_category_metrics(df)

    chart_data = categories.melt(

        id_vars=["category"],

        value_vars=[
            "automatic_pass_rate",
            "reviewed_pass_rate"
        ],

        var_name="evaluation_type",

        value_name="pass_rate"
    )

    chart_data["evaluation_type"] = (
        chart_data["evaluation_type"].replace({

            "automatic_pass_rate": "Automatic",

            "reviewed_pass_rate": "Semantic Review"
        })
    )

    fig = px.bar(

        chart_data,

        x="pass_rate",

        y="category",

        color="evaluation_type",

        orientation="h",

        barmode="group",

        text="pass_rate",

        color_discrete_map={

            "Automatic": "#38BDF8",

            "Semantic Review": "#2DD4BF"
        },

        labels={

            "pass_rate": "Pass Rate (%)",

            "category": "Capability",

            "evaluation_type": "Evaluation"
        }
    )

    fig.update_traces(
        texttemplate="%{text:.1f}%"
    )

    fig.update_layout(

        height=550,

        xaxis_range=[0, 110],

        legend_title_text="",

        yaxis=dict(
            autorange="reversed"
        )
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.dataframe(

        categories,

        use_container_width=True,

        hide_index=True
    )

    st.download_button(

        "Download Category Summary",

        data=categories.to_csv(index=False),

        file_name="cedartech_category_summary.csv",

        mime="text/csv"
    )


# ==================================================
# 4. LATENCY AND TOKEN ANALYSIS
# ==================================================

def render_performance(df, metrics):

    st.subheader("Latency and Resource Consumption")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(

        "Average Latency",

        f"{metrics['average_latency']:.3f} s"
    )

    c2.metric(

        "Median Latency",

        f"{metrics['median_latency']:.3f} s"
    )

    c3.metric(

        "Reported Tokens",

        f"{metrics['total_tokens']:,}"
    )

    c4.metric(

        "Tool Calls",

        metrics["total_tool_calls"]
    )

    fig = px.line(

        df,

        x="test_id",

        y="latency_seconds",

        markers=True,

        title="Response Latency per Test",

        hover_data=["category"],

        labels={

            "test_id": "Test Case",

            "latency_seconds": "Latency (seconds)"
        }
    )

    fig.update_traces(

        line_color="#2DD4BF"
    )

    fig.update_layout(height=380)

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    categories = get_category_metrics(df)

    left, right = st.columns(2)

    with left:

        fig = px.bar(

            categories,

            x="average_latency",

            y="category",

            orientation="h",

            title="Average Latency by Category",

            color_discrete_sequence=["#38BDF8"]
        )

        fig.update_layout(height=400)

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    with right:

        fig = px.bar(

            categories,

            x="total_tokens",

            y="category",

            orientation="h",

            title="Reported Tokens by Category",

            color_discrete_sequence=["#2DD4BF"]
        )

        fig.update_layout(height=400)

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.subheader("Slowest Evaluation Cases")

    st.dataframe(

        get_slowest_cases(df),

        use_container_width=True,

        hide_index=True
    )

    st.caption(
        "End-to-end latency includes local execution "
        "and external model communication. "
        "Reported token counts are not billing records."
    )

    st.subheader("Deterministic Tracking Performance")

    direct_cases = df[

        df["test_id"].isin([

            "T06", "T07", "T08",

            "T15", "T22", "T27", "T28"
        ])
    ]

    c1, c2, c3 = st.columns(3)

    c1.metric(

        "Direct Tracking Cases",

        len(direct_cases)
    )

    c2.metric(

        "Average Latency",

        f"{direct_cases['latency_seconds'].mean():.3f} s"
    )

    c3.metric(

        "Reported Gemini Tokens",

        int(direct_cases["total_tokens"].sum())
    )

    st.dataframe(

        direct_cases[
            [
                "test_id",
                "question",
                "latency_seconds",
                "total_tokens",
                "reviewed_status"
            ]
        ],

        use_container_width=True,

        hide_index=True
    )


# ==================================================
# 5. DETAILED EVALUATION RESULTS
# ==================================================

def render_test_details(df):

    st.subheader("Explore Evaluation Scenarios")

    c1, c2 = st.columns(2)

    with c1:

        category = st.selectbox(

            "Filter by Category",

            ["All"] + sorted(
                df["category"].unique().tolist()
            ),

            key="eval_category"
        )

    with c2:

        status = st.selectbox(

            "Filter by Reviewed Status",

            ["All"] + sorted(
                df["reviewed_status"].unique().tolist()
            ),

            key="eval_status"
        )

    filtered = df.copy()

    if category != "All":

        filtered = filtered[
            filtered["category"] == category
        ]

    if status != "All":

        filtered = filtered[
            filtered["reviewed_status"] == status
        ]

    st.caption(
        f"Showing {len(filtered)} of {len(df)} cases"
    )

    st.dataframe(

        filtered[
            [
                "test_id",
                "category",
                "question",
                "status",
                "reviewed_status",
                "latency_seconds",
                "total_tokens"
            ]
        ],

        use_container_width=True,

        hide_index=True
    )

    if filtered.empty:

        st.warning(
            "No test cases match these filters."
        )

        return

    selected = st.selectbox(

        "Inspect a Test Case",

        filtered["test_id"].tolist(),

        key="eval_selected_case"
    )

    case = filtered[
        filtered["test_id"] == selected
    ].iloc[0]

    st.markdown(
        f"### {case['test_id']} — {case['category']}"
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Automatic Result",
        case["status"]
    )

    c2.metric(
        "Reviewed Result",
        case["reviewed_status"]
    )

    c3.metric(
        "Latency",
        f"{case['latency_seconds']:.3f} s"
    )

    st.markdown("**Customer Question**")

    st.info(case["question"])

    st.markdown("**Expected Behavior**")

    st.write(case["expected_behavior"])

    st.markdown("**Actual Agent Response**")

    st.write(case["actual_response"])

    st.markdown("**Semantic Review Notes**")

    st.write(case["review_notes"])

    tools_used = case.get("tools_used")

    st.markdown("**Tools Used**")

    st.write(

        "None"

        if pd.isna(tools_used)

        else tools_used
    )

    with st.expander("View Execution Trace"):

        try:

            trace = json.loads(
                case["execution_trace"]
            )

            st.json(trace)

        except (ValueError, TypeError):

            st.write(case["execution_trace"])

    with st.expander("View Automatic Check Failures"):

        failed_checks = case.get("failed_checks")

        if pd.isna(failed_checks):

            st.write("No failed automatic checks.")

        else:

            st.write(failed_checks)

    st.download_button(

        "Download Filtered Results",

        data=filtered.to_csv(index=False),

        file_name="cedartech_filtered_evaluation.csv",

        mime="text/csv"
    )


# ==================================================
# 6. CONTINUOUS IMPROVEMENT
# ==================================================

def render_continuous_improvement(
    baseline,
    retests,
    warnings
):

    st.subheader("Continuous Improvement")

    st.caption(
        "Observe, diagnose, repair and retest."
    )

    for warning in warnings:

        st.warning(warning)

    summary = get_retest_summary(retests)

    c1, c2, c3 = st.columns(3)

    c1.metric(

        "Planned Retests",

        summary["expected_retests"]
    )

    c2.metric(

        "Available Results",

        summary["available_retests"]
    )

    c3.metric(

        "Passed Retests",

        summary["passed_retests"]
    )

    if summary["all_retests_passed"]:

        st.success(
            "All four targeted post-repair "
            "evaluation cases passed."
        )

    else:

        st.warning(
            "Some retests are missing or have "
            "not passed automatic evaluation."
        )

    comparison = get_repair_comparison(
        baseline,
        retests
    )

    st.dataframe(

        comparison[
            [
                "test_id",
                "original_automatic_status",
                "original_reviewed_status",
                "retest_status",
                "original_latency",
                "retest_latency"
            ]
        ],

        use_container_width=True,

        hide_index=True
    )

    for _, row in comparison.iterrows():

        with st.expander(

            f"{row['test_id']} — "
            f"{row['category']} — "
            f"{row['retest_status']}"
        ):

            st.markdown("**Improvement**")

            st.write(row["improvement"])

            left, right = st.columns(2)

            with left:

                st.markdown("#### Before Repair")

                st.metric(

                    "Original Automatic Result",

                    row["original_automatic_status"]
                )

                st.write(
                    row["original_response"]
                )

                st.write(

                    "Latency:",

                    row["original_latency"],

                    "seconds"
                )

                st.write(

                    "Tokens:",

                    row["original_tokens"]
                )

            with right:

                st.markdown("#### After Repair")

                st.metric(

                    "Retest Result",

                    row["retest_status"]
                )

                st.write(
                    row["retest_response"]
                )

                st.write(

                    "Latency:",

                    row["retest_latency"],

                    "seconds"
                )

                st.write(

                    "Tokens:",

                    row["retest_tokens"]
                )

    st.info(

        "The original 30-case evaluation remains "
        "unchanged. Targeted regression testing "
        "provides evidence of specific improvements, "
        "not a new complete 30-case evaluation."
    )

    st.download_button(

        "Download Repair Comparison",

        data=comparison.to_csv(index=False),

        file_name="cedartech_repair_comparison.csv",

        mime="text/csv"
    )


# ==================================================
# 7. MAIN EVALUATION PAGE
# ==================================================

def render_evaluation_page():

    st.markdown(

        """
        <div class="main-header">
            <h1 style="color: white; margin: 0;">
                Agent Evaluation Results
            </h1>
            <p style="margin-top: 10px;">
                Correctness, reliability, governance,
                performance and continuous improvement.
            </p>
        </div>
        """,

        unsafe_allow_html=True
    )

    try:

        baseline = load_baseline()

        retests, warnings = load_retests()

        metrics = get_overall_metrics(baseline)

    except Exception as error:

        st.error(
            f"Could not load evaluation data: {error}"
        )

        return

    tabs = st.tabs([

        "Overview",

        "Category Performance",

        "Latency & Tokens",

        "Test Details",

        "Continuous Improvement"
    ])

    with tabs[0]:

        render_overview(
            baseline,
            metrics
        )

    with tabs[1]:

        render_categories(baseline)

    with tabs[2]:

        render_performance(
            baseline,
            metrics
        )

    with tabs[3]:

        render_test_details(baseline)

    with tabs[4]:

        render_continuous_improvement(
            baseline,
            retests,
            warnings
        )

    st.divider()

    st.download_button(

        "Download Complete Evaluation Report",

        data=baseline.to_csv(index=False),

        file_name="cedartech_evaluation_reviewed.csv",

        mime="text/csv"
    )

    st.caption(

        "CedarTech AI Agent — Academic prototype. "
        "Evaluation results are limited to the "
        "selected scenarios and do not establish "
        "production-level reliability or security."
    )
