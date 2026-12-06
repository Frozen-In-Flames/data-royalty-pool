"""Consent registry: participants, grants, volumes.

The registry is the platform's record of consent. Consent
here is a license, never a waiver: a grant authorizes
licensed access to one category for one purpose from its
grant month forward, and a revocation ends that
authorization prospectively. Revocation never reaches
anything already accrued; units and earnings recorded while
a license stood are permanent (see quantize.py and
distribute.py).

Every grant carries the consumer-directed instruction the
participant affirmed: the instruction text version and the
purpose scope. Every revocation carries its source (the
channel it arrived through: dashboard, gpc, drop, or
direct). Grants and revocations are signed, timestamped
records; signatures are HMAC-SHA256 over the canonical
record, keyed by the registry secret, so a record altered
after signing fails verification. Timestamps are logical
months on the scenario clock, never wall-clock time, so
every run is deterministic.

Registration is age gated. A participant must attest an age
of 16 or older; a registration below that is rejected before
any data is recorded, because under-16 data is sensitive
personal information by rule and Category L is out of scope
for v1 (see catalog.py).

Registered volume is a set of content-hashed items per
participant and category. Registering the same item twice
credits zero additional volume: volume is counted in
distinct items, never in submissions. Each volume also
carries the logical month it was last refreshed and whether
its provenance is attested; only attested volume earns
units (see quantize.effective_volume).

The registry supports canary participants: synthetic
participants, flagged in the registry only, whose ledger
commitments are indistinguishable from anyone else's. They
exist so that misuse of licensed access can be detected
from the platform's own records (see reporting.py).

The registry also holds surplus declarations, the second
contribution source (see ladder.py). A participant declares
an annual surplus: the cash left after expenses. The
declaration follows the same provenance pattern as
registered volume: it carries an attestation flag and an
attestation month, it can be attested after declaration, and
its attestation can be revoked. Only attested surplus mints
units, and a revoked attestation stops surplus minting from
the revocation month forward, exactly as a revoked grant
stops data minting. What is already accrued is never
reached, on either source.

The registry also holds the epoch salts from which metering
ledger commitments are derived (see ledger.py). The salts
and the participant mapping never leave the registry; the
ledger stores commitments only.
"""

import hashlib
import hmac
import json
from dataclasses import dataclass, field
from decimal import Decimal

from . import catalog

#: Channels a revocation can arrive through.
REVOCATION_SOURCES = ("dashboard", "gpc", "drop", "direct")

#: Minimum registration age, in years.
MINIMUM_AGE = 16


class RegistryError(Exception):
    """Raised when a registry operation violates consent rules."""


def _canonical(record):
    return json.dumps(record, sort_keys=True, separators=(",", ":"))


@dataclass
class Grant:
    participant_id: str
    category: str
    purpose: str
    granted_month: int
    instruction_version: str
    instruction_scope: str
    signature: str
    revoked_month: int = None
    revocation_source: str = None
    revocation_signature: str = None

    def active_at(self, month):
        """True if this grant authorizes access in the month."""
        if month < self.granted_month:
            return False
        if self.revoked_month is not None and month >= self.revoked_month:
            return False
        return True

    def grant_record(self):
        return {
            "kind": "grant",
            "participant_id": self.participant_id,
            "category": self.category,
            "purpose": self.purpose,
            "granted_month": self.granted_month,
            "instruction_version": self.instruction_version,
            "instruction_scope": self.instruction_scope,
        }

    def revocation_record(self):
        return {
            "kind": "revocation",
            "participant_id": self.participant_id,
            "category": self.category,
            "purpose": self.purpose,
            "granted_month": self.granted_month,
            "revoked_month": self.revoked_month,
            "revocation_source": self.revocation_source,
        }


@dataclass
class Volume:
    items: set = field(default_factory=set)
    last_refreshed_month: int = 0
    attested: bool = False
    attested_month: int = None

    @property
    def records(self):
        """Distinct registered items. Duplicates never count."""
        return len(self.items)


@dataclass
class SurplusProfile:
    """A participant's declared annual surplus: the cash
    left after expenses, in money units per logical year.

    Provenance follows the volume pattern: the declaration
    carries an attestation flag and the month attestation
    was given, and the attestation can be revoked, with the
    revocation month recorded. Only an attested, unrevoked
    declaration supports surplus contributions that mint
    (see engine.Engine.contribute_surplus).
    """

    annual_surplus: Decimal
    declared_month: int
    attested: bool = False
    attested_month: int = None
    attestation_revoked_month: int = None

    def attested_at(self, month):
        """True if the declaration's attestation stands in
        the month: attested no later than the month, and not
        revoked at or before it."""
        if not self.attested or self.attested_month is None:
            return False
        if self.attested_month > month:
            return False
        if (
            self.attestation_revoked_month is not None
            and month >= self.attestation_revoked_month
        ):
            return False
        return True


@dataclass
class Participant:
    participant_id: str
    display_name: str
    age_years: int
    verified_for_payout: bool = False
    canary: bool = False
    exited_month: int = None


@dataclass
class Buyer:
    buyer_id: str
    display_name: str


@dataclass
class Registry:
    secret: bytes
    master_salt: bytes
    participants: dict = field(default_factory=dict)
    buyers: dict = field(default_factory=dict)
    grants: list = field(default_factory=list)
    volumes: dict = field(default_factory=dict)
    surplus_profiles: dict = field(default_factory=dict)

    # -- signing -------------------------------------------------

    def _sign(self, record):
        return hmac.new(
            self.secret, _canonical(record).encode("utf-8"), hashlib.sha256
        ).hexdigest()

    def verify_grant(self, grant):
        """True if the grant record and any revocation verify."""
        if not hmac.compare_digest(
            grant.signature, self._sign(grant.grant_record())
        ):
            return False
        if grant.revoked_month is not None:
            return hmac.compare_digest(
                grant.revocation_signature,
                self._sign(grant.revocation_record()),
            )
        return True

    # -- participants and buyers ---------------------------------

    def add_participant(self, participant_id, display_name, age_years,
                        verified_for_payout=False, canary=False):
        """Register a participant. The age gate runs first: an
        attested age below 16 is rejected before any record of
        the participant exists."""
        if age_years is None or age_years < MINIMUM_AGE:
            raise RegistryError(
                "registration requires an attested age of %d or older"
                % MINIMUM_AGE
            )
        if participant_id in self.participants:
            raise RegistryError(
                "participant already registered: %s" % participant_id
            )
        participant = Participant(
            participant_id=participant_id,
            display_name=display_name,
            age_years=age_years,
            verified_for_payout=verified_for_payout,
            canary=canary,
        )
        self.participants[participant_id] = participant
        return participant

    def add_buyer(self, buyer_id, display_name):
        if buyer_id in self.buyers:
            raise RegistryError("buyer already registered: %s" % buyer_id)
        buyer = Buyer(buyer_id=buyer_id, display_name=display_name)
        self.buyers[buyer_id] = buyer
        return buyer

    # -- grants and revocations -----------------------------------

    def grant(self, participant_id, category, purpose, month,
              instruction_version="v1", instruction_scope=None):
        """Record a signed grant of one category for one purpose.

        The grant carries the consumer-directed instruction the
        participant affirmed: its text version and the purpose
        scope it covers. Categories C and L are not licensable
        in v1 and are refused here, at the only place grants
        are created.
        """
        if participant_id not in self.participants:
            raise RegistryError("unknown participant: %s" % participant_id)
        try:
            entry = catalog.get(category)
        except KeyError:
            raise RegistryError("unknown category: %s" % category)
        if not entry.licensable:
            raise RegistryError(
                "category %s is not licensable in v1" % category
            )
        for existing in self.grants:
            if (
                existing.participant_id == participant_id
                and existing.category == category
                and existing.purpose == purpose
                and existing.revoked_month is None
            ):
                raise RegistryError(
                    "active grant already exists for %s/%s/%s"
                    % (participant_id, category, purpose)
                )
        if instruction_scope is None:
            instruction_scope = purpose
        grant = Grant(
            participant_id=participant_id,
            category=category,
            purpose=purpose,
            granted_month=month,
            instruction_version=instruction_version,
            instruction_scope=instruction_scope,
            signature="",
        )
        grant.signature = self._sign(grant.grant_record())
        self.grants.append(grant)
        return grant

    def revoke(self, participant_id, category, purpose, month,
               source="direct"):
        """Revoke one active grant, effective from the month given.

        The revocation is itself a signed record and carries
        its source channel. It has prospective effect only.
        """
        if source not in REVOCATION_SOURCES:
            raise RegistryError("unknown revocation source: %s" % source)
        for grant in self.grants:
            if (
                grant.participant_id == participant_id
                and grant.category == category
                and grant.purpose == purpose
                and grant.revoked_month is None
            ):
                grant.revoked_month = month
                grant.revocation_source = source
                grant.revocation_signature = self._sign(
                    grant.revocation_record()
                )
                return grant
        raise RegistryError(
            "no active grant for %s/%s/%s"
            % (participant_id, category, purpose)
        )

    def revoke_all(self, participant_id, month, source="direct"):
        """Revoke every active grant of a participant (full exit)."""
        if source not in REVOCATION_SOURCES:
            raise RegistryError("unknown revocation source: %s" % source)
        revoked = []
        for grant in list(self.grants):
            if (
                grant.participant_id == participant_id
                and grant.revoked_month is None
            ):
                revoked.append(
                    self.revoke(
                        participant_id, grant.category, grant.purpose,
                        month, source=source,
                    )
                )
        participant = self.participants[participant_id]
        if participant.exited_month is None:
            participant.exited_month = month
        return revoked

    def revocations(self):
        """All grants that carry a revocation, in record order."""
        return [g for g in self.grants if g.revoked_month is not None]

    def has_active_grant(self, participant_id, category, purpose, month):
        return any(
            grant.participant_id == participant_id
            and grant.category == category
            and grant.purpose == purpose
            and grant.active_at(month)
            for grant in self.grants
        )

    def exited(self, participant_id):
        """True if the participant has fully exited (revoked all)."""
        participant = self.participants.get(participant_id)
        return participant is not None and participant.exited_month is not None

    def canaries(self):
        """Participant ids flagged as canaries (registry only)."""
        return sorted(
            pid for pid, p in self.participants.items() if p.canary
        )

    # -- registered volume -----------------------------------------

    def register_items(self, participant_id, category, item_hashes, month,
                       attested=None):
        """Register content-hashed volume items.

        Returns the number of items newly credited. An item
        whose hash is already registered for this participant
        and category credits zero additional volume. Registering
        items counts as a refresh: the volume's last-refreshed
        month moves to the month given.
        """
        if participant_id not in self.participants:
            raise RegistryError("unknown participant: %s" % participant_id)
        try:
            catalog.get(category)
        except KeyError:
            raise RegistryError("unknown category: %s" % category)
        volume = self.volumes.get((participant_id, category))
        if volume is None:
            volume = Volume(last_refreshed_month=month)
            self.volumes[(participant_id, category)] = volume
        before = len(volume.items)
        volume.items.update(item_hashes)
        volume.last_refreshed_month = month
        if attested is not None:
            if attested and not volume.attested:
                volume.attested_month = month
            volume.attested = attested
        return len(volume.items) - before

    def refresh_volume(self, participant_id, category, month,
                       item_hashes=None):
        """Mark a volume current as of the month, optionally
        registering additional items. Refreshing is what keeps
        effective volume from decaying (see quantize.py)."""
        volume = self.volumes.get((participant_id, category))
        if volume is None:
            raise RegistryError(
                "no registered volume for %s/%s" % (participant_id, category)
            )
        if item_hashes:
            volume.items.update(item_hashes)
        volume.last_refreshed_month = month
        return volume

    def attest_volume(self, participant_id, category, month):
        """Mark a volume's provenance as verified, as of the
        month given. Only attested volume is credited by the
        quantization engine, and the attestation month starts
        the volume's full-weight freshness window (see
        quantize.py)."""
        volume = self.volumes.get((participant_id, category))
        if volume is None:
            raise RegistryError(
                "no registered volume for %s/%s" % (participant_id, category)
            )
        if not volume.attested:
            volume.attested_month = month
        volume.attested = True
        return volume

    def volume(self, participant_id, category):
        return self.volumes.get((participant_id, category))

    # -- surplus declarations ---------------------------------------

    def declare_surplus(self, participant_id, annual_surplus, month,
                        attested=False):
        """Record a participant's declared annual surplus.

        The declaration is the second contribution source's
        provenance record: the amount claimed, the month it
        was declared, and whether its provenance is attested.
        Declaring replaces any prior declaration wholesale,
        including its attestation state; a fresh declaration
        after a revocation must be attested again before it
        mints.
        """
        if participant_id not in self.participants:
            raise RegistryError("unknown participant: %s" % participant_id)
        annual_surplus = Decimal(annual_surplus)
        if annual_surplus < 0:
            raise RegistryError("declared surplus cannot be negative")
        profile = SurplusProfile(
            annual_surplus=annual_surplus,
            declared_month=month,
            attested=bool(attested),
            attested_month=month if attested else None,
        )
        self.surplus_profiles[participant_id] = profile
        return profile

    def attest_surplus(self, participant_id, month):
        """Mark a surplus declaration's provenance as verified,
        as of the month given. Only attested surplus supports
        contributions that mint."""
        profile = self.surplus_profiles.get(participant_id)
        if profile is None:
            raise RegistryError(
                "no surplus declaration for %s" % participant_id
            )
        if not profile.attested:
            profile.attested_month = month
        profile.attested = True
        profile.attestation_revoked_month = None
        return profile

    def revoke_surplus_attestation(self, participant_id, month):
        """Revoke a surplus declaration's attestation,
        effective from the month given. Surplus minting stops
        from that month forward; units and earnings already
        accrued are untouched, on this source as on the data
        source."""
        profile = self.surplus_profiles.get(participant_id)
        if profile is None:
            raise RegistryError(
                "no surplus declaration for %s" % participant_id
            )
        profile.attestation_revoked_month = month
        return profile

    def surplus_profile(self, participant_id):
        return self.surplus_profiles.get(participant_id)

    # -- ledger commitments -----------------------------------------

    def _epoch_salt(self, epoch):
        return hashlib.sha256(
            self.master_salt + b"|" + str(epoch).encode("utf-8")
        ).digest()

    def commitment(self, participant_id, epoch):
        """The commitment under which a participant appears in a
        metering ledger row for the epoch (a logical month).
        A salted hash; it identifies the participant to anyone
        holding the registry's salt and to no one else."""
        return hashlib.sha256(
            self._epoch_salt(epoch)
            + b"|"
            + participant_id.encode("utf-8")
        ).hexdigest()

    def verify_commitment(self, participant_id, epoch, commitment):
        """Recompute a commitment and compare. Succeeds only for
        the participant's own id and epoch."""
        return hmac.compare_digest(
            commitment, self.commitment(participant_id, epoch)
        )
