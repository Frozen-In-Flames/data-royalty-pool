"""Category catalog: the schema of record for a data asset.

The six categories are the personal information categories
that privacy policies across the data economy disclose as
sold to third parties. They are reproduced here as the
platform's schema, with two parameters per category:

- weight: the category's weight in the quantization formula
  (see quantize.py). It expresses how much a licensed use of
  this category counts as contribution.
- tier_multiplier: the category's multiplier in metered
  pricing (see engine.py). It expresses what a buyer pays,
  relative to the base per-record reach fee, to reach one
  record in this category.

Licensable scope for v1 is Categories A, B, F, and I.
Categories C and L are part of the schema, because they are
part of the disclosure the platform answers, but they are
not licensable in v1: the registry refuses grants for them
and the engine rejects any access event that names them.
They return in a later version as an isolated sub-pool.
"""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Category:
    code: str
    name: str
    weight: Decimal
    tier_multiplier: Decimal
    licensable: bool


_CATEGORIES = {
    "A": Category(
        code="A",
        name="Identifiers",
        weight=Decimal("1.00"),
        tier_multiplier=Decimal("1.00"),
        licensable=True,
    ),
    "B": Category(
        code="B",
        name="Personal information categories established by "
        "Applicable State Laws",
        weight=Decimal("1.50"),
        tier_multiplier=Decimal("1.40"),
        licensable=True,
    ),
    "C": Category(
        code="C",
        name="Protected classification characteristics under "
        "Applicable State Laws",
        weight=Decimal("2.00"),
        tier_multiplier=Decimal("2.00"),
        licensable=False,
    ),
    "F": Category(
        code="F",
        name="Internet or other similar network activities",
        weight=Decimal("0.80"),
        tier_multiplier=Decimal("0.60"),
        licensable=True,
    ),
    "I": Category(
        code="I",
        name="Professional or employment-related information",
        weight=Decimal("1.25"),
        tier_multiplier=Decimal("1.20"),
        licensable=True,
    ),
    "L": Category(
        code="L",
        name="Sensitive Personal Information",
        weight=Decimal("3.00"),
        tier_multiplier=Decimal("3.00"),
        licensable=False,
    ),
}

#: All category codes in the schema, in disclosure order.
ALL_CODES = ("A", "B", "C", "F", "I", "L")

#: Category codes a participant may license in v1.
LICENSABLE_CODES = tuple(
    code for code in ALL_CODES if _CATEGORIES[code].licensable
)


def get(code):
    """Return the Category for a code, or raise KeyError."""
    return _CATEGORIES[code]


def all_categories():
    """Return all Category records in disclosure order."""
    return [_CATEGORIES[code] for code in ALL_CODES]


def is_licensable(code):
    """True if the category may be granted and licensed in v1."""
    category = _CATEGORIES.get(code)
    return category is not None and category.licensable
