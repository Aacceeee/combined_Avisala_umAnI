from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class ComparisonRecord:
    id: str
    crop: str
    quantity_kg: int
    location: str
    compared_on: date
    top_buyer: str

    @property
    def quantity_label(self) -> str:
        return f"{self.quantity_kg:,} kg"

    @property
    def date_label(self) -> str:
        return self.compared_on.strftime("%b %d, %Y").replace(" 0", " ")


IS_SAMPLE_DATA = True

SAMPLE_COMPARISONS = (
    ComparisonRecord(
        id="comparison-2026-11-10",
        crop="Palay",
        quantity_kg=500,
        location="Pili, Camarines Sur",
        compared_on=date(2026, 11, 10),
        top_buyer="ABC Traders",
    ),
    ComparisonRecord(
        id="comparison-2026-11-13",
        crop="Palay",
        quantity_kg=900,
        location="Pili, Camarines Sur",
        compared_on=date(2026, 11, 13),
        top_buyer="ABC Traders",
    ),
    ComparisonRecord(
        id="comparison-2026-11-17",
        crop="Palay",
        quantity_kg=1200,
        location="Pili, Camarines Sur",
        compared_on=date(2026, 11, 17),
        top_buyer="ABC Traders",
    ),
    ComparisonRecord(
        id="comparison-2026-11-20",
        crop="Palay",
        quantity_kg=1500,
        location="Nabua, Camarines Sur",
        compared_on=date(2026, 11, 20),
        top_buyer="DEF Traders",
    ),
)


def newest_first(
    records: tuple[ComparisonRecord, ...] = SAMPLE_COMPARISONS,
) -> tuple[ComparisonRecord, ...]:
    return tuple(
        sorted(records, key=lambda record: record.compared_on, reverse=True)
    )
