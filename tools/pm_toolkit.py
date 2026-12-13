"""
Project-management calculations for function points, COCOMO, PERT, CPM, and risk.

Usage:
  python tools/pm_toolkit.py fp docs/planning/function_points.json
  python tools/pm_toolkit.py cocomo <KLOC> [organic|semi-detached|embedded]
  python tools/pm_toolkit.py pert docs/planning/pert.csv
  python tools/pm_toolkit.py cpm docs/planning/schedule.csv
  python tools/pm_toolkit.py risk docs/planning/risks.csv

CSV columns:
  PERT: task,o,m,p
  CPM: id,task,days,predecessors
  Risk: id,risk,category,probability,impact,probability_pct,cost_hours
Predecessors are separated by ';'. Probability and impact are rated 1 to 5.
"""

from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path
from typing import Any


FP_WEIGHTS = {
    "EI": {"simple": 3, "average": 4, "complex": 6},
    "EO": {"simple": 4, "average": 5, "complex": 7},
    "EQ": {"simple": 3, "average": 4, "complex": 6},
    "ILF": {"simple": 7, "average": 10, "complex": 15},
    "EIF": {"simple": 5, "average": 7, "complex": 10},
}
COCOMO = {
    "organic": (2.4, 1.05, 2.5, 0.38),
    "semi-detached": (3.0, 1.12, 2.5, 0.35),
    "embedded": (3.6, 1.20, 2.5, 0.32),
}


def read_csv(path: str) -> list[dict[str, str]]:
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        return [
            {
                (key or "").strip(): (value or "").strip()
                for key, value in row.items()
            }
            for row in csv.DictReader(handle)
        ]


def cmd_fp(path: str) -> None:
    with Path(path).open(encoding="utf-8") as handle:
        data: dict[str, Any] = json.load(handle)
    unadjusted_fp = 0
    per_type: dict[str, int] = {}
    for item in data["functions"]:
        kind = item["type"].upper()
        complexity = item["complexity"].lower()
        weight = FP_WEIGHTS[kind][complexity]
        per_type[kind] = per_type.get(kind, 0) + weight
        unadjusted_fp += weight

    general_system_characteristics = data["gsc"]
    if (
        len(general_system_characteristics) != 14
        or not all(0 <= value <= 5 for value in general_system_characteristics.values())
    ):
        raise ValueError("gsc must rate exactly 14 characteristics from 0 to 5")

    total_degree_influence = sum(general_system_characteristics.values())
    value_adjustment_factor = 0.65 + 0.01 * total_degree_influence
    for kind, count in per_type.items():
        print(f"{kind:<4}{count:>5} FP")
    adjusted_fp = unadjusted_fp * value_adjustment_factor
    print(
        f"UFP = {unadjusted_fp}, TDI = {total_degree_influence}, "
        f"VAF = {value_adjustment_factor:.2f}, AFP = {adjusted_fp:.1f}"
    )
    if "loc_per_fp" in data:
        lines_of_code = adjusted_fp * data["loc_per_fp"]
        print(
            f"Size at {data['loc_per_fp']} LOC/FP = {lines_of_code:,.0f} LOC "
            f"({lines_of_code / 1000:.2f} KLOC)"
        )


def cmd_cocomo(kloc: str, mode: str = "organic") -> None:
    if mode not in COCOMO:
        raise ValueError(
            f"unknown mode '{mode}'; use organic, semi-detached, or embedded"
        )
    size = float(kloc)
    if size <= 0:
        raise ValueError("KLOC must be greater than zero.")
    a, b, c, d = COCOMO[mode]
    effort = a * size**b
    duration = c * effort**d
    print(f"Basic COCOMO ({mode}), {size:.2f} KLOC")
    print(f"Effort   = {effort:.2f} person-months ({effort * 152:,.0f} hours)")
    print(f"Duration = {duration:.2f} months, average staff = {effort / duration:.1f}")


def cmd_pert(path: str) -> None:
    total = 0.0
    variance = 0.0
    for row in read_csv(path):
        optimistic = float(row["o"])
        most_likely = float(row["m"])
        pessimistic = float(row["p"])
        if not optimistic <= most_likely <= pessimistic:
            raise ValueError(f"{row['task']}: need o <= m <= p")
        expected = (optimistic + 4 * most_likely + pessimistic) / 6
        standard_deviation = (pessimistic - optimistic) / 6
        total += expected
        variance += standard_deviation**2
        print(f"{row['task']:<32} TE={expected:7.2f}  SD={standard_deviation:5.2f}")
    total_sd = math.sqrt(variance)
    print(
        f"Total TE = {total:.1f}, SD = {total_sd:.2f}, "
        f"about 95% within {total + 1.645 * total_sd:.1f}"
    )


def cmd_cpm(path: str) -> None:
    rows = read_csv(path)
    tasks = {
        row["id"]: (
            row["task"],
            float(row["days"]),
            [pred.strip() for pred in row["predecessors"].split(";") if pred.strip()],
        )
        for row in rows
    }
    if len(tasks) != len(rows):
        raise ValueError("task IDs must be unique.")
    for task_id, (_, _, predecessors) in tasks.items():
        for predecessor in predecessors:
            if predecessor not in tasks:
                raise ValueError(
                    f"task {task_id}: unknown predecessor {predecessor}"
                )

    order: list[str] = []
    placed: set[str] = set()
    while len(order) < len(tasks):
        ready = [
            task_id
            for task_id in tasks
            if task_id not in placed
            and all(pred in placed for pred in tasks[task_id][2])
        ]
        if not ready:
            raise ValueError(
                "dependency cycle among: "
                + ", ".join(task_id for task_id in tasks if task_id not in placed)
            )
        order.extend(ready)
        placed.update(ready)

    early_start: dict[str, float] = {}
    early_finish: dict[str, float] = {}
    for task_id in order:
        early_start[task_id] = max(
            (early_finish[pred] for pred in tasks[task_id][2]), default=0.0
        )
        early_finish[task_id] = early_start[task_id] + tasks[task_id][1]

    end = max(early_finish.values(), default=0.0)
    late_start: dict[str, float] = {}
    late_finish: dict[str, float] = {}
    for task_id in reversed(order):
        successors = [
            successor
            for successor in tasks
            if task_id in tasks[successor][2]
        ]
        late_finish[task_id] = min(
            (late_start[successor] for successor in successors), default=end
        )
        late_start[task_id] = late_finish[task_id] - tasks[task_id][1]

    print(
        f"{'ID':<5}{'Task':<30}{'Days':>5}{'ES':>6}{'EF':>6}"
        f"{'LS':>6}{'LF':>6}{'Slack':>7}"
    )
    for task_id in order:
        slack = late_start[task_id] - early_start[task_id]
        marker = "  *" if abs(slack) < 1e-9 else ""
        print(
            f"{task_id:<5}{tasks[task_id][0]:<30}{tasks[task_id][1]:>5g}"
            f"{early_start[task_id]:>6g}{early_finish[task_id]:>6g}"
            f"{late_start[task_id]:>6g}{late_finish[task_id]:>6g}"
            f"{slack:>7g}{marker}"
        )
    critical = [
        task_id for task_id in order
        if abs(late_start[task_id] - early_start[task_id]) < 1e-9
    ]
    print(f"Critical path: {' -> '.join(critical)}; duration {end:g} days")


def cmd_risk(path: str) -> None:
    risks = read_csv(path)
    for risk in risks:
        probability = int(risk["probability"])
        impact = int(risk["impact"])
        if not (1 <= probability <= 5 and 1 <= impact <= 5):
            raise ValueError(
                f"{risk['id']}: probability and impact must be 1 to 5"
            )
        risk["p"] = str(probability)
        risk["i"] = str(impact)
        risk["re"] = str(
            float(risk["probability_pct"]) / 100 * float(risk["cost_hours"])
        )

    risks.sort(
        key=lambda risk: (
            -int(risk["p"]) * int(risk["i"]),
            -float(risk["re"]),
        )
    )
    print(f"{'ID':<5}{'Score':>6}{'RE(h)':>8}  Risk")
    for risk in risks:
        score = int(risk["p"]) * int(risk["i"])
        print(
            f"{risk['id']:<5}{score:>6}{float(risk['re']):>8.1f}  "
            f"{risk['risk']} [{risk['category']}]"
        )
    print("\nHeat map (rows: probability 5..1, columns: impact 1..5)")
    for probability in range(5, 0, -1):
        cells = [
            ",".join(
                risk["id"]
                for risk in risks
                if int(risk["p"]) == probability and int(risk["i"]) == impact
            )
            or "."
            for impact in range(1, 6)
        ]
        print(f"  P{probability} |" + "|".join(f"{cell:^7}" for cell in cells) + "|")
    top = sorted(risks, key=lambda risk: -float(risk["re"]))[:5]
    reserve = sum(float(risk["re"]) for risk in top)
    print(
        f"\nContingency reserve (top {len(top)} by exposure): "
        f"{reserve:.1f} hours"
    )


def main(argv: list[str]) -> int:
    commands = {
        "fp": cmd_fp,
        "cocomo": cmd_cocomo,
        "pert": cmd_pert,
        "cpm": cmd_cpm,
        "risk": cmd_risk,
    }
    if len(argv) < 3 or argv[1] not in commands:
        print(__doc__)
        return 2
    try:
        commands[argv[1]](*argv[2:])
    except (KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as error:
        print(f"ERROR: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
