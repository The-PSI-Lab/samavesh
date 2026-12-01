"""Compare already normalized predictions and independent observations."""

import csv
from math import isfinite
from pathlib import Path


REQUIRED = (
    "record_id", "case_family", "equipment_type", "dataset_kind", "split", "source", "observed_on",
    "location", "currency", "cost_year", "specification", "conditions", "scope",
    "exclusions", "confidentiality", "permitted_use", "quality", "verification", "metric",
    "normalization", "prediction_basis", "observation_basis", "unit", "predicted", "observed",
)
METRICS = ("sizing", "utility use", "purchase cost", "installed cost", "annual OPEX", "financial")


def compare(records):
    records = list(records)
    seen = {}
    output = []
    for row in records:
        if any(not str(row.get(key) or "").strip() and row.get(key) != 0 for key in REQUIRED):
            raise ValueError("Complete the observation metadata before comparison.")
        if row["dataset_kind"] not in ("synthetic", "independent industrial"):
            raise ValueError("Label synthetic and independent industrial records separately.")
        if row["split"] not in ("calibration", "validation") or row["metric"] not in METRICS:
            raise ValueError("Select an eligible dataset split and metric.")
        if row["prediction_basis"] != row["observation_basis"]:
            raise ValueError("Align cost year, currency, size, materials and scope before scoring.")
        family = row["case_family"]
        if family in seen and seen[family] != row["split"]:
            raise ValueError(f"{family}: a case family cannot appear in both splits.")
        seen[family] = row["split"]
        predicted, observed = float(row["predicted"]), float(row["observed"])
        error = predicted - observed
        if not all(isfinite(value) for value in (predicted, observed, error)):
            raise ValueError("Predictions, observations and deviations must be finite.")
        output.append(dict(record_id=row["record_id"], dataset_kind=row["dataset_kind"],
                           split=row["split"], metric=row["metric"], unit=row["unit"],
                           signed_deviation=error, absolute_deviation=abs(error),
                           absolute_percent=100 * abs(error) / abs(observed) if observed else None))
    return output


if __name__ == "__main__":
    import argparse
    import json

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("csv", type=Path)
    args = cli.parse_args()
    with args.csv.open(encoding="utf-8-sig", newline="") as source:
        print(json.dumps(compare(csv.DictReader(source)), indent=2, allow_nan=False))
