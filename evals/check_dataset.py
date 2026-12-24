import json
from pathlib import Path
from collections import Counter


path = Path(__file__).parent / "dataset.json"

with path.open(encoding="utf-8") as file:
    dataset = json.load(file)

assert len(dataset) == 30
assert len({case["id"] for case in dataset}) == 30

for case in dataset:
    assert case["messages"]
    assert case["expected"]
    assert all(
        isinstance(message, str)
        for message in case["messages"]
    )

print("Total scenarios:", len(dataset))

print("\nCATEGORY STATISTICS")

for category, count in Counter(
    case["category"] for case in dataset
).items():
    print(f"{category}: {count}")

print("\nRuns per scenario: 3")
print("Agent modes: 2")
print("Total planned runs:", len(dataset) * 3 * 2)

print("\nDATASET CHECK COMPLETED")