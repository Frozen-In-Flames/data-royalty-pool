"""Consent registry: age gate, category scope, signed
records, revocation sources, volume deduplication."""

import unittest

from data_royalty_pool.registry import Registry, RegistryError
from tests.helpers import SALT, SECRET


def make_registry():
    return Registry(secret=SECRET, master_salt=SALT)


class TestAgeGate(unittest.TestCase):
    def test_under_16_rejected_before_any_record(self):
        registry = make_registry()
        with self.assertRaises(RegistryError):
            registry.add_participant("KID", "Synthetic Kid", age_years=15)
        self.assertNotIn("KID", registry.participants)
        self.assertEqual(registry.grants, [])
        self.assertEqual(registry.volumes, {})

    def test_age_16_registers(self):
        registry = make_registry()
        registry.add_participant("OK", "Synthetic OK", age_years=16)
        self.assertIn("OK", registry.participants)


class TestCategoryScope(unittest.TestCase):
    def setUp(self):
        self.registry = make_registry()
        self.registry.add_participant("P", "Synthetic P", age_years=30)

    def test_grant_category_c_refused(self):
        with self.assertRaises(RegistryError):
            self.registry.grant("P", "C", "ads", 0)

    def test_grant_category_l_refused(self):
        with self.assertRaises(RegistryError):
            self.registry.grant("P", "L", "ads", 0)

    def test_grant_unknown_category_refused(self):
        with self.assertRaises(RegistryError):
            self.registry.grant("P", "Z", "ads", 0)

    def test_licensable_categories_grant(self):
        for code in ("A", "B", "F", "I"):
            grant = self.registry.grant("P", code, "ads", 0)
            self.assertTrue(self.registry.verify_grant(grant))


class TestSignedRecords(unittest.TestCase):
    def setUp(self):
        self.registry = make_registry()
        self.registry.add_participant("P", "Synthetic P", age_years=30)

    def test_grant_carries_consumer_instruction(self):
        grant = self.registry.grant(
            "P", "A", "ads", 0,
            instruction_version="v3", instruction_scope="ads only",
        )
        record = grant.grant_record()
        self.assertEqual(record["instruction_version"], "v3")
        self.assertEqual(record["instruction_scope"], "ads only")
        self.assertTrue(self.registry.verify_grant(grant))

    def test_tampered_grant_fails_verification(self):
        grant = self.registry.grant("P", "A", "ads", 0)
        self.assertTrue(self.registry.verify_grant(grant))
        grant.instruction_scope = "everything"
        self.assertFalse(self.registry.verify_grant(grant))

    def test_revocation_records_source_and_verifies(self):
        grant = self.registry.grant("P", "A", "ads", 0)
        self.registry.revoke("P", "A", "ads", 2, source="gpc")
        self.assertEqual(grant.revocation_source, "gpc")
        self.assertEqual(grant.revoked_month, 2)
        self.assertTrue(self.registry.verify_grant(grant))
        self.assertFalse(self.registry.has_active_grant("P", "A", "ads", 2))
        self.assertTrue(self.registry.has_active_grant("P", "A", "ads", 1))

    def test_revocation_unknown_source_rejected(self):
        self.registry.grant("P", "A", "ads", 0)
        with self.assertRaises(RegistryError):
            self.registry.revoke("P", "A", "ads", 2, source="carrier-pigeon")


class TestVolumeDeduplication(unittest.TestCase):
    def setUp(self):
        self.registry = make_registry()
        self.registry.add_participant("P", "Synthetic P", age_years=30)

    def test_same_item_twice_credits_zero_additional(self):
        first = self.registry.register_items(
            "P", "A", ["h1", "h2", "h3"], 0
        )
        self.assertEqual(first, 3)
        second = self.registry.register_items(
            "P", "A", ["h1", "h2", "h3"], 1
        )
        self.assertEqual(second, 0)
        self.assertEqual(self.registry.volume("P", "A").records, 3)

    def test_partial_overlap_credits_only_new_items(self):
        self.registry.register_items("P", "A", ["h1", "h2"], 0)
        credited = self.registry.register_items(
            "P", "A", ["h2", "h3"], 1
        )
        self.assertEqual(credited, 1)
        self.assertEqual(self.registry.volume("P", "A").records, 3)

    def test_same_hash_under_another_participant_is_distinct(self):
        self.registry.add_participant("Q", "Synthetic Q", age_years=44)
        self.registry.register_items("P", "A", ["shared"], 0)
        credited = self.registry.register_items("Q", "A", ["shared"], 0)
        self.assertEqual(credited, 1)


if __name__ == "__main__":
    unittest.main()
