"""Metering ledger: the append-only record of licensed access.

Every licensed access event is written here exactly once and
never altered. The ledger is the evidentiary basis for every
downstream calculation: pricing, quantization, and audit all
recompute from these rows.

Two protections are structural:

- Hash chain. Each row carries the hash of the previous row
  and its own hash over a canonical serialization. Altering
  any recorded field of any row breaks verification of the
  chain from that row forward.

- Pseudonymity. Rows never contain a raw participant
  identifier. A participant appears as a commitment: a salted
  hash of the participant id under the epoch (logical month)
  salt, derived by the registry (see registry.commitment).
  A participant can verify their own presence in a row; no
  reader of the ledger alone can enumerate who was reached.

Money is Decimal throughout. Prices are stored as strings in
serialized rows so the decimal value survives a round trip
exactly.
"""

import hashlib
import json
from decimal import Decimal

GENESIS_HASH = "0" * 64


def _canonical(row_without_hash):
    return json.dumps(
        row_without_hash, sort_keys=True, separators=(",", ":")
    )


def _row_hash(prev_hash, row_without_hash):
    return hashlib.sha256(
        (prev_hash + _canonical(row_without_hash)).encode("utf-8")
    ).hexdigest()


class Ledger:
    """An append-only, hash-chained list of access event rows."""

    def __init__(self):
        self.rows = []
        self._by_key = {}

    def __len__(self):
        return len(self.rows)

    def append(self, month, buyer_id, purpose, entries, base_fee,
               reach_fee, price, idempotency_key, lease_ttl_hours):
        """Append one access event row and return it.

        entries: a list of dicts, one per participant reached,
        each {"commitment": str, "categories": {code: volume}}.
        The categories map records the registered volume the
        buyer reached in that category, which is the input the
        price was computed from, so any reader can recompute
        the price from the row alone.

        idempotency_key identifies the event for the buyer:
        the engine checks it before appending, so a replayed
        submission never produces a second row. lease_ttl_hours
        records the output lease the access was granted under
        (metadata in v1; no outputs exist to expire).
        """
        row = {
            "seq": len(self.rows),
            "month": month,
            "buyer_id": buyer_id,
            "purpose": purpose,
            "idempotency_key": idempotency_key,
            "lease_ttl_hours": lease_ttl_hours,
            "entries": entries,
            "base_fee": str(base_fee),
            "reach_fee": str(reach_fee),
            "price": str(price),
            "prev_hash": self.rows[-1]["hash"] if self.rows else GENESIS_HASH,
        }
        row["hash"] = _row_hash(row["prev_hash"], row)
        self.rows.append(row)
        self._by_key[idempotency_key] = row
        return row

    def find_by_key(self, idempotency_key):
        """The row recorded under an idempotency key, or None."""
        return self._by_key.get(idempotency_key)

    def buyer_event_count(self, buyer_id, month):
        """Events a buyer has recorded in one epoch (month)."""
        return sum(
            1
            for row in self.rows
            if row["buyer_id"] == buyer_id and row["month"] == month
        )

    def verify_chain(self):
        """Recompute every hash. False if any row was altered."""
        prev_hash = GENESIS_HASH
        for row in self.rows:
            if row["prev_hash"] != prev_hash:
                return False
            body = {k: v for k, v in row.items() if k != "hash"}
            if row["hash"] != _row_hash(prev_hash, body):
                return False
            prev_hash = row["hash"]
        return True

    def find_commitment(self, commitment):
        """All rows in which a commitment appears."""
        return [
            row
            for row in self.rows
            if any(
                entry["commitment"] == commitment for entry in row["entries"]
            )
        ]

    def rows_for_buyer(self, buyer_id):
        return [row for row in self.rows if row["buyer_id"] == buyer_id]

    def invoice_total(self, buyer_id):
        """The buyer's invoice: the exact sum of its rows' prices."""
        total = Decimal("0")
        for row in self.rows_for_buyer(buyer_id):
            total += Decimal(row["price"])
        return total

    def serialized(self):
        """The rows as plain JSON-safe data (the stored form)."""
        return json.loads(json.dumps(self.rows))
