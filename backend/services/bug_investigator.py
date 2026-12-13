
"""
Controlled bug investigation sandbox.

The investigator inspects seeded logs, API output and database
records, proposes a correction, and verifies it with tests.

It never modifies production data or source code.
"""

from typing import Any


# ------------------------------------------------------------
# SEEDED SANDBOX EVIDENCE
# ------------------------------------------------------------

SANDBOX_DATABASE = [
    {"order_id": 101, "amount": 500, "status": "completed"},
    {"order_id": 102, "amount": 350, "status": "completed"},
    {"order_id": 103, "amount": 200, "status": "refunded"},
    {"order_id": 104, "amount": 190, "status": "cancelled"},
    {"order_id": 105, "amount": 390, "status": "completed"},
]

SANDBOX_LOGS = [
    "INFO: Collection dashboard request received.",
    "INFO: Executing collection aggregation query.",
    "WARNING: Aggregation includes refunded and cancelled orders.",
    "INFO: Dashboard response generated successfully.",
]

SANDBOX_API_RESPONSE = {
    "total_collection": 1630,
    "orders_count": 5,
}


# ------------------------------------------------------------
# CORRECTED BUSINESS LOGIC
# ------------------------------------------------------------

def calculate_collection(records: list[dict[str, Any]]) -> int:
    """Calculate collection from completed orders only."""

    return sum(
        record["amount"]
        for record in records
        if record["status"] == "completed"
    )


# ------------------------------------------------------------
# INVESTIGATION
# ------------------------------------------------------------

def investigate_collection_dashboard() -> dict[str, Any]:

    expected_total = calculate_collection(SANDBOX_DATABASE)

    actual_total = SANDBOX_API_RESPONSE["total_collection"]

    evidence = {
        "logs": SANDBOX_LOGS,
        "api_response": SANDBOX_API_RESPONSE,
        "database_records": SANDBOX_DATABASE,
    }

    # Verify the suspected root cause.
    incorrect_records = [
        record
        for record in SANDBOX_DATABASE
        if record["status"] != "completed"
    ]

    root_cause = (
        "The collection aggregation includes refunded and "
        "cancelled orders instead of counting completed orders only."
    )

    # Run verification tests against the corrected logic.
    tests = []

    corrected_total = calculate_collection(SANDBOX_DATABASE)

    tests.append({
        "name": "Completed orders are included",
        "passed": corrected_total == 1240,
        "expected": 1240,
        "actual": corrected_total,
    })

    tests.append({
        "name": "Refunded orders are excluded",
        "passed": calculate_collection([
            {"amount": 200, "status": "refunded"}
        ]) == 0,
        "expected": 0,
        "actual": calculate_collection([
            {"amount": 200, "status": "refunded"}
        ]),
    })

    tests.append({
        "name": "Cancelled orders are excluded",
        "passed": calculate_collection([
            {"amount": 190, "status": "cancelled"}
        ]) == 0,
        "expected": 0,
        "actual": calculate_collection([
            {"amount": 190, "status": "cancelled"}
        ]),
    })

    tests_passed = all(test["passed"] for test in tests)

    return {
        "investigation_status": (
            "completed" if tests_passed else "tests_failed"
        ),
        "sandbox": "collection_dashboard",
        "summary": "Collection dashboard displays an incorrect total.",
        "actual_total": actual_total,
        "expected_total": expected_total,
        "difference": actual_total - expected_total,
        "root_cause": root_cause,
        "evidence": evidence,
        "affected_records": incorrect_records,
        "proposed_fix": (
            "Filter the collection aggregation to include only "
            "orders whose status is 'completed'."
        ),
        "tests": tests,
        "tests_passed": tests_passed,
        "production_modified": False,
        "requires_human_approval": True,
    }
