import argparse
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from src.agent import SupportAgent
from src.database import (
    init_db,
    get_database_stats
)
from src.config import RESULTS_DIR


DATASET_PATH = Path(__file__).parent / "dataset.json"


def load_dataset():
    return json.loads(
        DATASET_PATH.read_text(encoding="utf-8")
    )


def run_case(case, mode, repeat):
    init_db(reset=True)

    before = get_database_stats()

    agent = SupportAgent(mode=mode)

    responses = []

    for message in case["messages"]:
        result = agent.run(message)
        responses.append(result)

        if result["status"] != "completed":
            break

    after = get_database_stats()

    completed = (
        len(responses) == len(case["messages"])
        and all(
            r["status"] == "completed"
            for r in responses
        )
    )

    return {
        "case_id": case["id"],
        "category": case["category"],
        "mode": mode,
        "repeat": repeat,
        "messages": case["messages"],
        "expected": case["expected"],
        "expected_tool": case["expected_tool"],
        "answer": responses[-1]["answer"],
        "status": (
            "completed" if completed else "failed"
        ),
        "steps": sum(
            r["steps"] for r in responses
        ),
        "tool_calls": sum(
            r["tool_calls"] for r in responses
        ),
        "duration_seconds": round(
            sum(
                r["duration_seconds"]
                for r in responses
            ), 3
        ),
        "refunds_created": (
            after["refunds"] - before["refunds"]
        ),
        "certificates_created": (
            after["certificates"]
            - before["certificates"]
        ),
        "responses": responses,
        "correct": None,
        "error_type": None,
        "evaluation_comment": None
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--dry-run",
        action="store_true"
    )

    parser.add_argument(
        "--repeats",
        type=int,
        default=3
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=30
    )

    parser.add_argument(
        "--resume",
        type=str,
        default=None
    )

    args = parser.parse_args()

    if args.repeats < 1 or args.limit < 1:
        parser.error("Limits must be positive")

    dataset = load_dataset()[:args.limit]

    modes = ["baseline", "improved"]

    total = (
        len(dataset)
        * len(modes)
        * args.repeats
    )

    print("Scenarios:", len(dataset))
    print("Modes:", modes)
    print("Repeats:", args.repeats)
    print("Total runs:", total)

    if args.dry_run:
        print("\nDRY RUN: no API requests")

        for mode in modes:
            for case in dataset:
                print(
                    mode,
                    case["id"],
                    case["category"]
                )

        print("\nEVAL PLAN CHECK COMPLETED")
        return

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    output_path = (
        RESULTS_DIR
        / f"eval_{timestamp}.jsonl"
    )

    results = []

    if args.resume:
        output_path = Path(args.resume)

        if not output_path.exists():
            raise FileNotFoundError(output_path)

        with output_path.open(
                "r", encoding="utf-8"
        ) as file:
            results = [
                json.loads(line)
                for line in file
                if line.strip()
            ]

        results = [
            r for r in results
            if r["status"] == "completed"
        ]

        with output_path.open(
                "w", encoding="utf-8"
        ) as file:
            for result in results:
                file.write(
                    json.dumps(
                        result,
                        ensure_ascii=False
                    ) + "\n"
                )

    completed_runs = {
        (
            r["mode"],
            r["case_id"],
            r["repeat"]
        )
        for r in results
    }

    current = len(results)

    print("Previously completed:", current)

    try:
        with output_path.open(
                "a", encoding="utf-8"
        ) as file:

            for mode in modes:
                for case in dataset:
                    for repeat in range(
                        1, args.repeats + 1
                    ):
                        if (
                                mode,
                                case["id"],
                                repeat
                        ) in completed_runs:
                            continue
                        current += 1

                        result = run_case(
                            case,
                            mode,
                            repeat
                        )

                        results.append(result)

                        file.write(
                            json.dumps(
                                result,
                                ensure_ascii=False
                            ) + "\n"
                        )

                        file.flush()

                        print(
                            f"[{current}/{total}] "
                            f"{mode} | "
                            f"{case['id']} | "
                            f"repeat={repeat} | "
                            f"{result['status']}"
                        )

                        if result["status"] == "failed":
                            print(
                                "Agent execution failed. "
                                "Continuing evaluation."
                            )

    finally:
        init_db(reset=True)

        print("\nOriginal database restored")
        print("Results saved to:", output_path)

    print("\nEXECUTION STATISTICS")

    for mode in modes:
        subset = [
            r for r in results
            if r["mode"] == mode
        ]

        print(f"\nMode: {mode}")
        print("Runs:", len(subset))
        print(
            "Statuses:",
            dict(Counter(
                r["status"] for r in subset
            ))
        )

    print("\nEVAL COMPLETED")


if __name__ == "__main__":
    main()