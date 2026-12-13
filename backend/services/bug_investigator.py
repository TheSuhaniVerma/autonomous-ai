
from typing import Any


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


def calculate_collection(records: list[dict[str, Any]]) -> int:
    return sum(
        record["amount"]
        for record in records
        if record["status"] == "completed"
    )


def investigate_collection_dashboard(
    simulate_failure: bool = False
) -> dict[str, Any]:

    expected_total = calculate_collection(SANDBOX_DATABASE)
    actual_total = SANDBOX_API_RESPONSE["total_collection"]

    # Simulate an incorrect implementation when requested.
    if simulate_failure:

        def candidate_fix(records):
            # Deliberately incorrect: refunded orders are included.
            return sum(
                record["amount"]
                for record in records
                if record["status"] in ["completed", "refunded"]
            )

    else:
        candidate_fix = calculate_collection

    candidate_total = candidate_fix(SANDBOX_DATABASE)

    tests = [
        {
            "name": "Completed orders are included",
            "passed": candidate_fix([
                {"amount": 500, "status": "completed"}
            ]) == 500,
            "expected": 500,
            "actual": candidate_fix([
                {"amount": 500, "status": "completed"}
            ]),
        },
        {
            "name": "Refunded orders are excluded",
            "passed": candidate_fix([
                {"amount": 200, "status": "refunded"}
            ]) == 0,
            "expected": 0,
            "actual": candidate_fix([
                {"amount": 200, "status": "refunded"}
            ]),
        },
        {
            "name": "Cancelled orders are excluded",
            "passed": candidate_fix([
                {"amount": 190, "status": "cancelled"}
            ]) == 0,
            "expected": 0,
            "actual": candidate_fix([
                {"amount": 190, "status": "cancelled"}
            ]),
        },
    ]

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
        "root_cause": (
            "The collection aggregation includes refunded and "
            "cancelled orders instead of counting completed orders only."
        ),
        "evidence": {
            "logs": SANDBOX_LOGS,
            "api_response": SANDBOX_API_RESPONSE,
            "database_records": SANDBOX_DATABASE,
        },
        "proposed_fix": (
            "Filter the collection aggregation to include only "
            "orders whose status is 'completed'."
        ),
        "candidate_fix_total": candidate_total,
        "tests": tests,
        "tests_passed": tests_passed,
        "failure_simulated": simulate_failure,
        "implementation_allowed": False,
        "production_modified": False,
        "requires_human_approval": True,
        "recommendation": (
            "Do not approve this candidate fix. "
            "Correct the implementation and rerun the tests."
            if not tests_passed
            else "Candidate fix passed sandbox verification. "
                 "Human approval is still required."
        ),
    }
