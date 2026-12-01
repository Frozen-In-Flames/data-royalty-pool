"""Platform sweat equity: the platform paid in units.

Two forms of capital build this system. Participants
contribute the asset: the data itself. The platform
contributes the labor: the engineering, the licensing
operation, the metering, the accounting. The trade-off is
settled in equity, not fees. The platform takes no cash skim
from collections; its compensation is a band fraction of
every unit mint, issued into the same unit ledger, under the
same rules, as every participant's units (see quantize.py).

The consequence is the alignment the design states: the
platform's units are worth something only when the fund
grows, and they are paid only when participants are paid,
in the same instrument and by the same arithmetic.

The band is a parameter. Its default, 0.15, is the middle of
the 10 to 20 percent band the design sheet establishes.
"""

from decimal import Decimal

from .quantize import PLATFORM_HOLDER_ID

#: The platform's holder id in the unit ledger.
HOLDER_ID = PLATFORM_HOLDER_ID

#: Default sweat equity band fraction of every mint.
DEFAULT_BAND = Decimal("0.15")


def split_mint(total_units_delta, band):
    """Split one event's mint into (platform_units,
    participant_pool_units) at the band fraction."""
    band = Decimal(band)
    if band < 0 or band > 1:
        raise ValueError("band must be between 0 and 1")
    platform_units = total_units_delta * band
    return platform_units, total_units_delta - platform_units
