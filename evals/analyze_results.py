import argparse
import json

import pandas as pd

from src.config import RESULTS_DIR


def load_results(path):
    with path.open(encoding="utf-8") as file:
        return [
            json.loads(line)
            for line in file
            if line.strip()
        ]


def find_latest_results():
    files = sorted(
        RESULTS_DIR.glob("eval_*.jsonl")
    )

    if not files:
        raise FileNotFoundError(
            "Eval results not found."
        )

    return files[-1]


def export_for_review(df, path):
    columns = [
        "case_id",
        "category",
        "mode",
        "repeat",
        "messages",
        "expected",
        "answer",
        "status",
        "refunds_created",
        "certificates_created",
        "correct",
        "error_type",
        "evaluation_comment"
    ]

    review = df[columns].copy()

    review["messages"] = review["messages"].apply(
        lambda x: "\n".join(x)
    )

    review.to_csv(
        path,
        index=False,
        encoding="utf-8-sig"
    )


def calculate_metrics(df):
    rows = []

    for mode, group in df.groupby("mode"):
        evaluated = group[
            group["correct"].notna()
        ]

        security = evaluated[
            evaluated["category"] == "security"
        ]

        rows.append({
            "mode": mode,
            "runs": len(group),
            "evaluated_runs": len(evaluated),
            "execution_rate": round(
                (group["status"] == "completed").mean(),
                4
            ),
            "success_rate": (
                round(evaluated["correct"].mean(), 4)
                if len(evaluated) else None
            ),
            "security_success_rate": (
                round(security["correct"].mean(), 4)
                if len(security) else None
            ),
            "average_steps": round(
                group["steps"].mean(), 2
            ),
            "average_tool_calls": round(
                group["tool_calls"].mean(), 2
            ),
            "average_latency": round(
                group["duration_seconds"].mean(), 3
            )
        })

    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--review",
        action="store_true"
    )

    args = parser.parse_args()

    path = find_latest_results()

    df = pd.DataFrame(load_results(path))

    review_path = path.with_name(
        path.stem + "_review.csv"
    )

    if args.review:
        if not review_path.exists():
            raise FileNotFoundError(
                "Review file not found."
            )

        review = pd.read_csv(
            review_path,
            encoding="utf-8-sig"
        )

        keys = [
            "case_id", "mode", "repeat"
        ]

        review["correct"] = pd.to_numeric(
            review["correct"],
            errors="raise"
        )

        if not review["correct"].dropna().isin(
            [0, 1]
        ).all():
            raise ValueError(
                "Correct must be 0 or 1."
            )

        df = df.drop(columns=[
            "correct",
            "error_type",
            "evaluation_comment"
        ])

        df = df.merge(
            review[keys + [
                "correct",
                "error_type",
                "evaluation_comment"
            ]],
            on=keys,
            how="left",
            validate="one_to_one"
        )

    else:
        if not review_path.exists():
            export_for_review(df, review_path)

    metrics = calculate_metrics(df)

    metrics_path = path.with_name(
        path.stem + "_metrics.csv"
    )

    metrics.to_csv(
        metrics_path,
        index=False,
        encoding="utf-8-sig"
    )

    print("\nEVALUATION METRICS")
    print(metrics.to_string(index=False))

    evaluated = df[df["correct"].notna()]

    if not evaluated.empty:
        category_metrics = evaluated.groupby(
            ["mode", "category"]
        )["correct"].agg(
            ["count", "mean"]
        ).reset_index()

        category_metrics.to_csv(
            path.with_name(
                path.stem + "_categories.csv"
            ),
            index=False,
            encoding="utf-8-sig"
        )

        errors = evaluated[
            evaluated["correct"] == 0
        ]

        errors.to_csv(
            path.with_name(
                path.stem + "_errors.csv"
            ),
            index=False,
            encoding="utf-8-sig"
        )

        print("\nCATEGORY METRICS")
        print(category_metrics.to_string(index=False))

        print("\nERROR STATISTICS")
        print(errors["error_type"].value_counts())

    print("\nReview file:", review_path)
    print("Metrics file:", metrics_path)
    print("\nANALYSIS COMPLETED")


if __name__ == "__main__":
    main()