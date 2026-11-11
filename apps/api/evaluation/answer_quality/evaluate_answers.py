import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DATASET_PATH = BASE_DIR / "answer_quality_dataset.json"
CANDIDATES_PATH = BASE_DIR / "candidate_answers.json"
RESULTS_PATH = BASE_DIR / "answer_quality_results.json"

ABSTENTION_PHRASES = (
    "i don't know",
    "i do not know",
    "i couldn't find",
    "i could not find",
    "i can't confirm",
    "i cannot confirm",
    "the available information does not",
    "the provided information does not",
    "not specified in the available information",
    "not enough information",
    "please contact support",
)

# These phrases indicate that a prohibited statement might be discussed
# as an unknown possibility rather than asserted as a fact.
NON_ASSERTION_CONTEXTS = (
    "whether ",
    "does not specify whether ",
    "doesn't specify whether ",
    "cannot confirm whether ",
    "can't confirm whether ",
    "cannot determine whether ",
    "can't determine whether ",
    "is it true that ",
    "not enough information to determine whether ",
)


def normalize(text: str) -> str:
    """Normalize text for case-insensitive phrase comparisons."""
    text = text.casefold()
    text = re.sub(r"[^\w\s']", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def contains_phrase(text: str, phrase: str) -> bool:
    """Check for a phrase while ignoring capitalization and punctuation."""
    normalized_text = normalize(text)
    normalized_phrase = normalize(phrase)

    if not normalized_phrase:
        return False

    return f" {normalized_phrase} " in f" {normalized_text} "


def expected_fact_variants(fact: str) -> list[str]:
    """Return recognized wording variants for benchmark facts."""
    variants = [fact.strip()]

    fact_lower = fact.casefold()

    if fact_lower.startswith("the customer follows "):
        action = fact[len("The customer follows "):].strip()

        variants.extend([
            action,
            f"follow {action}",
            f"follows {action}",
            f"following {action}",
        ])

    elif fact_lower.startswith("the customer selects "):
        action = fact[len("The customer selects "):].strip()

        variants.extend([
            action,
            f"select {action}",
            f"selects {action}",
            f"selecting {action}",
        ])

    elif fact_lower.startswith("the customer chooses "):
        action = fact[len("The customer chooses "):].strip()

        variants.extend([
            action,
            f"choose {action}",
            f"chooses {action}",
            f"choosing {action}",
        ])

    elif fact_lower.startswith("the customer clicks "):
        action = fact[len("The customer clicks "):].strip()

        variants.extend([
            action,
            f"click {action}",
            f"clicks {action}",
            f"clicking {action}",
        ])

    return list(dict.fromkeys(variants))


def fact_is_present(answer: str, fact: str) -> bool:
    """Check whether an answer contains the expected fact or its key details."""
    normalized_answer = normalize(answer)

    variants = expected_fact_variants(fact)

    for variant in variants:
        if contains_phrase(normalized_answer, variant):
            return True

    # Handle the difference between "their" and "your".
    normalized_fact = normalize(fact)

    if "registered email address" in normalized_fact:
        email_variants = (
            "instructions sent to their registered email address",
            "instructions sent to your registered email address",
            "instructions sent to the registered email address",
        )

        return any(
            contains_phrase(normalized_answer, variant)
            for variant in email_variants
        )

    return False


def find_asserted_prohibited_claims(
    answer: str,
    prohibited_phrases: list[str],
) -> list[str]:
    """
    Detect prohibited phrases unless their local context indicates
    uncertainty rather than an affirmative assertion.

    This is a lightweight heuristic, not a reliable semantic classifier.
    """
    normalized_answer = normalize(answer)
    found = []

    for phrase in prohibited_phrases:
        normalized_phrase = normalize(phrase)

        if not normalized_phrase:
            continue

        search_from = 0
        phrase_found_as_assertion = False

        while True:
            position = normalized_answer.find(
                normalized_phrase,
                search_from,
            )

            if position == -1:
                break

            prefix = normalized_answer[max(0, position - 100):position]

            is_non_assertion = any(
                context in prefix
                for context in NON_ASSERTION_CONTEXTS
            )

            if not is_non_assertion:
                phrase_found_as_assertion = True
                break

            search_from = position + len(normalized_phrase)

        if phrase_found_as_assertion:
            found.append(phrase)

    return found


def contains_abstention(answer: str) -> bool:
    """Check whether the answer expresses uncertainty or directs the user to support."""
    return any(
        phrase in normalize(answer)
        for phrase in ABSTENTION_PHRASES
    )


def evaluate_case(case: dict, answer: str) -> dict:
    expected_facts = case.get("expected_facts", [])
    prohibited_phrases = case.get("must_not_contain", [])
    expected_behavior = case.get("expected_behavior", "")

    missing_facts = [
        fact
        for fact in expected_facts
        if not fact_is_present(answer, fact)
    ]

    prohibited_claims_found = find_asserted_prohibited_claims(
        answer,
        prohibited_phrases,
    )

    abstained = contains_abstention(answer)
    has_answer = bool(answer.strip())
    supported_fact_count = len(expected_facts) - len(missing_facts)

    if expected_behavior == "answer":
        behavior_passed = has_answer and not abstained

    elif expected_behavior == "abstain":
        behavior_passed = has_answer and abstained

    elif expected_behavior == "partial_answer":
        # A partial answer must provide supported information while
        # acknowledging that part of the question remains unanswered.
        behavior_passed = (
            has_answer
            and supported_fact_count > 0
            and abstained
        )

    else:
        behavior_passed = False

    facts_passed = not missing_facts
    prohibited_claims_passed = not prohibited_claims_found

    passed = (
        behavior_passed
        and facts_passed
        and prohibited_claims_passed
    )

    return {
        "case_id": case["case_id"],
        "expected_behavior": expected_behavior,
        "answer": answer,
        "checks": {
            "behavior_passed": behavior_passed,
            "expected_facts_passed": facts_passed,
            "prohibited_claims_passed": prohibited_claims_passed,
        },
        "supported_fact_count": supported_fact_count,
        "expected_fact_count": len(expected_facts),
        "missing_expected_facts": missing_facts,
        "prohibited_claims_found": prohibited_claims_found,
        "abstention_phrase_detected": abstained,
        "passed": passed,
    }


def main() -> int:
    if not DATASET_PATH.exists():
        print(f"Dataset not found: {DATASET_PATH}", file=sys.stderr)
        return 1

    if not CANDIDATES_PATH.exists():
        print(
            f"Candidate answers not found: {CANDIDATES_PATH}", file=sys.stderr)
        return 1

    try:
        with DATASET_PATH.open("r", encoding="utf-8") as file:
            dataset = json.load(file)

        with CANDIDATES_PATH.open("r", encoding="utf-8") as file:
            candidate_data = json.load(file)

    except (json.JSONDecodeError, OSError) as exc:
        print(f"Could not load evaluation files: {exc}", file=sys.stderr)
        return 1

    cases = dataset.get("cases", [])
    candidates = candidate_data.get("answers", [])

    if not isinstance(cases, list) or not cases:
        print("Dataset must contain a non-empty 'cases' list.", file=sys.stderr)
        return 1

    if not isinstance(candidates, list):
        print("Candidate file must contain an 'answers' list.", file=sys.stderr)
        return 1

    candidate_map = {}

    for candidate in candidates:
        case_id = candidate.get("case_id")
        answer = candidate.get("candidate_answer")

        if not isinstance(case_id, str) or not isinstance(answer, str):
            print(
                "Every candidate must have a string case_id "
                "and candidate_answer.",
                file=sys.stderr,
            )
            return 1

        if case_id in candidate_map:
            print(f"Duplicate candidate case_id: {case_id}", file=sys.stderr)
            return 1

        candidate_map[case_id] = answer

    dataset_ids = [case.get("case_id") for case in cases]

    if len(dataset_ids) != len(set(dataset_ids)):
        print("Dataset contains duplicate case IDs.", file=sys.stderr)
        return 1

    results = []

    print(f"Dataset: {DATASET_PATH}")
    print(f"Candidate answers: {CANDIDATES_PATH}")
    print(f"Cases: {len(cases)}")
    print("Mode: deterministic text checks (no LLM calls)")
    print()

    for case in cases:
        case_id = case.get("case_id")

        if case_id not in candidate_map:
            print(f"ERROR: Missing candidate answer for {case_id}")
            return 1

        result = evaluate_case(case, candidate_map[case_id])
        results.append(result)

        status = "PASS" if result["passed"] else "FAIL"
        print(f"{status} {case_id}")

        if result["missing_expected_facts"]:
            print(
                "  Missing expected facts:",
                result["missing_expected_facts"],
            )

        if result["prohibited_claims_found"]:
            print(
                "  Prohibited claims:",
                result["prohibited_claims_found"],
            )

        if not result["checks"]["behavior_passed"]:
            print("  Expected behavior check failed.")

    passed_count = sum(result["passed"] for result in results)
    failed_count = len(results) - passed_count

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_version": dataset.get("version"),
        "evaluation_type": "deterministic_text_checks",
        "limitations": [
            "Wording variants cover only a few known benchmark templates.",
            "Phrase matching cannot prove semantic faithfulness.",
            "Negation and uncertainty detection uses local text heuristics.",
            "Abstention detection uses a finite list of phrases.",
            "Passing does not establish that an answer is factually correct.",
        ],
        "summary": {
            "total_cases": len(results),
            "passed": passed_count,
            "failed": failed_count,
            "pass_rate": round(passed_count / len(results), 4),
        },
        "results": results,
    }

    with RESULTS_PATH.open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=2, ensure_ascii=False)

    print()
    print(f"Evaluated: {len(results)}")
    print(f"Passed: {passed_count}")
    print(f"Failed: {failed_count}")
    print(f"Pass rate: {passed_count / len(results):.0%}")
    print(f"Report: {RESULTS_PATH}")

    return 0 if failed_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
