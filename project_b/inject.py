"""Inject the 12 assignment problem types into a clean batch, with a fixed seed."""

from __future__ import annotations

import copy
import random
from datetime import timedelta

from project_b.reference import OTHER_BOROUGH_ZIP

PROBLEMS = tuple("abcdefghijkl")


def inject(rows: list[dict], problem: str, *, seed: int = 311, rate: float = 0.08) -> dict:
    rng = random.Random(seed + ord(problem))
    batch = copy.deepcopy(rows)
    headers_override = None
    labeled: list[str] = []
    count = max(1, int(len(batch) * rate))
    chosen = rng.sample(range(len(batch)), min(count, len(batch)))

    if problem == "a":
        headers_override = {"rename": ("complaint_type", "complaint")}
    elif problem == "b":
        for index in chosen:
            batch[index]["latitude"] = f"{batch[index]['latitude']} deg"
            labeled.append(batch[index]["unique_key"])
    elif problem == "c":
        midpoint = len(batch) // 2
        for row in batch[midpoint:]:
            if row.get("created_dt"):
                row["created_date"] = row["created_dt"].strftime("%Y-%m-%dT%H:%M:%S")
                labeled.append(row["unique_key"])
    elif problem == "d":
        for index in chosen:
            row = batch[index]
            row["latitude"], row["longitude"] = row["longitude"], row["latitude"]
            labeled.append(row["unique_key"])
    elif problem == "e":
        for index in chosen:
            duplicate = copy.deepcopy(batch[index])
            duplicate["_injected_duplicate"] = True
            batch.append(duplicate)
            labeled.append(duplicate["unique_key"])
    elif problem == "f":
        for index in chosen:
            near = copy.deepcopy(batch[index])
            near["unique_key"] = f"{near['unique_key']}-NEAR"
            if near.get("created_dt"):
                near["created_dt"] = near["created_dt"] + timedelta(minutes=3)
                near["created_date"] = near["created_dt"].strftime("%m/%d/%Y %I:%M:%S %p")
            near["descriptor"] = near.get("descriptor") or ""
            batch.append(near)
            labeled.append(near["unique_key"])
    elif problem == "g":
        agency = batch[chosen[0]]["agency"]
        for row in batch:
            if row["agency"] == agency:
                row["descriptor"] = ""
                labeled.append(row["unique_key"])
    elif problem == "h":
        for index in chosen:
            row = batch[index]
            row["closed_dt"] = row["created_dt"] - timedelta(days=1)
            row["closed_date"] = row["closed_dt"].strftime("%m/%d/%Y %I:%M:%S %p")
            labeled.append(row["unique_key"])
    elif problem == "i":
        for index in chosen:
            row = batch[index]
            row["incident_zip"] = OTHER_BOROUGH_ZIP.get((row.get("borough") or "").upper(), "10001")
            labeled.append(row["unique_key"])
    elif problem == "j":
        descriptors = {}
        for row in rows:
            descriptors.setdefault(row["complaint_type"], set()).add(row["descriptor"])
        types = [name for name, values in descriptors.items() if values]
        for index in chosen:
            row = batch[index]
            other = rng.choice([name for name in types if name != row["complaint_type"]] or types)
            row["descriptor"] = rng.choice(sorted(descriptors[other]))
            labeled.append(row["unique_key"])
    elif problem == "k":
        for index in chosen:
            row = batch[index]
            row["status"] = "Closed"
            row["resolution_description"] = "The complaint is still under investigation."
            labeled.append(row["unique_key"])
    elif problem == "l":
        for index in chosen:
            row = batch[index]
            row["resolution_description"] = (row.get("resolution_description") or "") + " Contact Jane Resident at resident@example.com or 212-555-0148."
            labeled.append(row["unique_key"])
    else:
        raise ValueError(f"Unknown problem {problem}")

    return {
        "problem": problem,
        "rows": batch,
        "labeled_ids": labeled,
        "batch_level": problem in {"a", "c", "g"},
        "headers_override": headers_override,
    }
