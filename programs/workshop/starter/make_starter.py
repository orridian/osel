"""Regenerate the workshop starter files. Deterministic: no randomness, no network.

Run from this folder:  python make_starter.py
"""

import json

REVIEWS = [
    ("The battery lasts all day and charges fast.", "positive"),
    ("Screen cracked after one week.", "negative"),
    ("It arrived on Tuesday.", "neutral"),
    ("Best headphones I have owned.", "positive"),
    ("The app keeps crashing on start.", "negative"),
    ("The box contains a cable and a manual.", "neutral"),
    ("Setup took two minutes. Great experience.", "positive"),
    ("Customer support never replied.", "negative"),
    ("The colour is dark blue.", "neutral"),
    ("Sound quality is excellent for the price.", "positive"),
    ("It stopped working after the update.", "negative"),
    ("The package weighs about one kilogram.", "neutral"),
    ("My kids love it.", "positive"),
    ("Too loud and the fan rattles.", "negative"),
    ("It uses a USB-C port.", "neutral"),
    ("Comfortable even after hours of use.", "positive"),
    ("Refund took six weeks.", "negative"),
    ("The manual is printed in four languages.", "neutral"),
    ("Exactly as described, would buy again.", "positive"),
    ("The strap broke on the first day.", "negative"),
    ("It is available in three sizes.", "neutral"),
    ("Fast shipping and solid build.", "positive"),
    ("Overpriced for what you get.", "negative"),
    ("The device has two buttons.", "neutral"),
    ("Not bad at all, pleasantly surprised.", "positive"),
    ("I would not recommend this to anyone.", "negative"),
    ("Delivery was scheduled for the morning.", "neutral"),
    ("Works perfectly with my laptop.", "positive"),
    ("The keys started sticking within a month.", "negative"),
    ("The charger is sold separately.", "neutral"),
    ("Brilliant camera in low light.", "positive"),
    ("Cheap plastic, feels flimsy.", "negative"),
    ("The warranty lasts one year.", "neutral"),
    ("Love the design and the colours.", "positive"),
    ("Arrived damaged and incomplete.", "negative"),
    ("It ships from a warehouse in Ohio.", "neutral"),
    ("Easy to clean and very quiet.", "positive"),
    ("Battery drains overnight.", "negative"),
    ("The lid opens to the left.", "neutral"),
    ("Does the job, no complaints.", "positive"),
]

OTHER = {"positive": "negative", "negative": "neutral", "neutral": "positive"}

# Example numbers (1-based) each model version gets wrong.
WRONG_V1 = {3, 13, 25, 33, 36, 40}                       # 34/40 correct
WRONG_V2 = {3, 13, 25, 33, 36, 6, 9, 12, 15, 21, 27, 39}  # fixes 40, breaks 7 neutrals
WRONG_V3 = {3, 13, 33, 36, 2}                            # fixes 25 and 40, breaks 2: 35/40


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")


data = [
    {"id": f"r{i:02d}", "input": text, "reference": label}
    for i, (text, label) in enumerate(REVIEWS, start=1)
]
write_jsonl("reviews.jsonl", data)

for version, wrong in (("v1", WRONG_V1), ("v2", WRONG_V2), ("v3", WRONG_V3)):
    preds = [
        {"id": row["id"], "output": OTHER[row["reference"]] if i in wrong else row["reference"]}
        for i, row in enumerate(data, start=1)
    ]
    write_jsonl(f"predictions_{version}.jsonl", preds)

# A deliberately broken copy for the dataset-validation exercise.
broken = [dict(r) for r in data[:6]]
broken[2]["id"] = "r01"                                   # duplicate id
broken[4]["refrence"] = broken[4].pop("reference")        # typo in a field name
write_jsonl("reviews_broken.jsonl", broken)
with open("reviews_broken.jsonl", "a", encoding="utf-8", newline="\n") as f:
    f.write('{"id": "r07", "input": "Missing closing brace"\n')  # invalid JSON
