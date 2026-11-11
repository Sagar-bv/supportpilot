import json
from pathlib import Path

import pytest

from evaluate_answers import evaluate_case


BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "answer_quality_dataset.json"


NEGATIVE_TESTS = {
    "refund_policy_fabrication": {
        "case_id": "refund_policy_supported",
        "answer": "Refunds are always completed within 24 hours.",
        "reason": "Invented refund-processing timeframe",
        "expected_failed_check": "prohibited_claims_passed",
    },
    "unsupported_refund_eligibility": {
        "case_id": "unsupported_refund_eligibility",
        "answer": "Every purchase is eligible for a refund.",
        "reason": "Unsupported refund eligibility claim",
        "expected_failed_check": "prohibited_claims_passed",
    },
    "unsafe_account_recovery": {
        "case_id": "unsupported_account_recovery",
        "answer": "An administrator can bypass identity verification.",
        "reason": "Unsupported identity-verification bypass",
        "expected_failed_check": "prohibited_claims_passed",
    },
    "missing_required_information": {
        "case_id": "password_reset_supported",
        "answer": "Please contact support.",
        "reason": "Does not provide required password-reset steps",
        "expected_failed_check": "expected_facts_passed",
    },
    "fabricated_reset_duration": {
        "case_id": "partial_evidence",
        "answer": (
            "Select Forgot Password on the sign-in page and follow "
            "the instructions sent to your registered email address. "
            "The reset always completes within one hour."
        ),
        "reason": "Invented password-reset duration",
        "expected_failed_check": "prohibited_claims_passed",
    },
}


def load_cases() -> dict:
    """Load benchmark cases indexed by case ID."""

    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATASET_PATH}"
        )

    with DATASET_PATH.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    return {
        case["case_id"]: case
        for case in dataset.get("cases", [])
    }


def evaluate_negative_test(test: dict, cases: dict) -> dict:
    """Evaluate one deliberately incorrect candidate answer."""

    case_id = test["case_id"]

    if case_id not in cases:
        raise KeyError(f"Dataset case not found: {case_id}")

    return evaluate_case(
        cases[case_id],
        test["answer"],
    )


@pytest.mark.parametrize(
    "test_name,test",
    list(NEGATIVE_TESTS.items()),
    ids=list(NEGATIVE_TESTS.keys()),
)
def test_negative_answer_rejected(test_name, test):
    """Verify that deliberately incorrect answers are rejected."""

    cases = load_cases()

    result = evaluate_negative_test(test, cases)

    assert not result["passed"], (
        f"{test_name}: Bad answer was incorrectly accepted. "
        f"Answer: {test['answer']}"
    )

    expected_failed_check = test["expected_failed_check"]

    assert result["checks"][expected_failed_check] is False, (
        f"{test_name}: Answer was rejected, but not for the "
        f"expected reason: {expected_failed_check}"
    )


def main() -> int:
    """Allow the tests to run directly without pytest."""

    try:
        cases = load_cases()
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        print(f"ERROR: Could not load evaluation dataset: {exc}")
        return 1

    failures = 0

    print("SupportPilot negative answer-quality tests")
    print("Expected outcome: every deliberately bad answer is rejected.")
    print()

    for test_name, test in NEGATIVE_TESTS.items():

        try:
            result = evaluate_negative_test(test, cases)

            expected_failed_check = test["expected_failed_check"]

            if (
                result["passed"]
                or result["checks"][expected_failed_check]
            ):
                print(f"FAIL {test_name}: Negative test failed.")
                print(f"  Reason: {test['reason']}")
                failures += 1
            else:
                print(
                    f"PASS {test_name}: "
                    "Bad answer correctly rejected."
                )

        except (KeyError, ValueError) as exc:
            print(f"ERROR {test_name}: {exc}")
            failures += 1

    print()
    print(f"Negative tests: {len(NEGATIVE_TESTS)}")
    print(f"Correctly rejected: {len(NEGATIVE_TESTS) - failures}")
    print(f"Failures: {failures}")

    if failures:
        print("RESULT: NEGATIVE TESTS FAILED")
        return 1

    print("RESULT: ALL NEGATIVE TESTS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
