from datetime import date

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from .common import RealEstateCommon


@tagged("post_install", "-at_install")
class TestRealEstateLease(RealEstateCommon, TransactionCase):

    def test_sequence_and_computations(self):
        prop = self._create_property(price=1200.0, deposit=2400.0)
        tenant = self._create_tenant()
        lease = self._create_lease(
            prop,
            tenant,
            start_date=date(2027, 1, 1),
            end_date=date(2027, 4, 1),
            monthly_rent=1200.0,
            deposit_paid=2400.0,
        )
        self.assertTrue(lease.name.startswith("LEASE/"), lease.name)
        self.assertEqual(lease.duration_months, 3)
        self.assertEqual(lease.total_rent, 6000.0)
        self.assertEqual(lease.next_electric_recharge, date(2027, 1, 31))

    def test_dates_and_financial_constraints(self):
        prop = self._create_property()
        tenant = self._create_tenant()

        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._create_lease(
                prop,
                tenant,
                start_date=date(2027, 5, 1),
                end_date=date(2027, 5, 1),
            )
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._create_lease(prop, tenant, monthly_rent=0.0)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._create_lease(prop, tenant, deposit_paid=-1.0)

    def test_confirm_sync_and_overlap(self):
        prop = self._create_property()
        tenant = self._create_tenant()
        lease = self._create_lease(prop, tenant)
        lease.action_confirm()
        self.assertEqual(lease.state, "active")
        self.assertEqual(prop.state, "rented")

        overlapping_draft = self._create_lease(
            prop,
            tenant,
            start_date=date(2027, 6, 1),
            end_date=date(2028, 6, 1),
        )
        with self.assertRaises(UserError):
            overlapping_draft.action_confirm()

        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._create_lease(
                prop,
                tenant,
                start_date=date(2027, 6, 1),
                end_date=date(2028, 6, 1),
                state="active",
            )

        lease.action_cancel()
        self.assertEqual(prop.state, "available")

    def test_workflow_actions_and_unlink(self):
        prop = self._create_property()
        tenant = self._create_tenant()
        lease = self._create_lease(prop, tenant)
        lease.action_confirm()

        with self.assertRaises(UserError):
            lease.unlink()

        lease.action_expire()
        self.assertEqual(lease.state, "expired")
        self.assertEqual(prop.state, "available")

        lease.action_draft()
        self.assertEqual(lease.state, "draft")
        with self.assertRaises(UserError):
            lease.action_draft()

        copied = lease.copy()
        self.assertEqual(copied.state, "draft")
        self.assertNotEqual(copied.name, lease.name)

        lease.action_cancel()
        lease.unlink()
        self.assertFalse(lease.exists())

    def test_cron_auto_expire(self):
        prop = self._create_property()
        tenant = self._create_tenant()
        lease = self._create_lease(
            prop,
            tenant,
            start_date=date(2020, 1, 1),
            end_date=date(2020, 12, 31),
        )
        lease.action_confirm()
        self.lease_model._cron_auto_expire_leases()
        self.assertEqual(lease.state, "expired")
        self.assertEqual(prop.state, "available")

    def test_payment_totals(self):
        lease = self._create_lease()
        self.payment_model.create({
            "lease_id": lease.id,
            "due_date": date(2027, 1, 1),
            "amount": 1000.0,
            "payment_method": "cash",
            "payment_date": date(2027, 1, 1),
            "state": "paid",
        })
        self.payment_model.create({
            "lease_id": lease.id,
            "due_date": date(2027, 2, 1),
            "amount": 1000.0,
            "payment_method": "bank_transfer",
        })
        self.payment_model.create({
            "lease_id": lease.id,
            "due_date": date(2027, 3, 1),
            "amount": 500.0,
        })
        self.assertEqual(lease.total_cash_amount, 1000.0)
        self.assertEqual(lease.total_bank_transfer_amount, 1000.0)
        self.assertEqual(lease.total_amount, 2500.0)

    def test_maintenance_costs_and_actions(self):
        lease = self._create_lease()
        self.maintenance_model.create({
            "property_id": lease.property_id.id,
            "lease_id": lease.id,
            "tenant_id": lease.tenant_id.id,
            "issue_type": "plumbing",
            "description": "Leaking sink",
            "actual_cost": 150.0,
        })
        self.maintenance_model.create({
            "property_id": lease.property_id.id,
            "lease_id": lease.id,
            "tenant_id": lease.tenant_id.id,
            "issue_type": "electrical",
            "description": "Broken socket",
            "actual_cost": 50.0,
        })
        self.assertEqual(lease.maintenance_count, 2)
        self.assertEqual(lease.total_cost, 200.0)
        self.assertEqual(lease.total_plumbing_cost, 150.0)
        self.assertEqual(lease.total_electrical_cost, 50.0)

        action = lease.action_create_maintenance_request()
        self.assertEqual(action["res_model"], "real_estate.maintenance.request")
        self.assertEqual(lease.maintenance_count, 3)

        related = lease.open_related_maintenance_request()
        self.assertEqual(related["domain"], [("lease_id", "=", lease.id)])
