from datetime import timedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged

from .common import RealEstateCommon


@tagged("post_install", "-at_install")
class TestLeasePayment(RealEstateCommon, TransactionCase):

    def setUp(self):
        super().setUp()
        self.property = self._create_property()
        self.tenant = self._create_tenant()
        self.lease = self._create_lease(self.property, self.tenant)

    def _create_payment(self, **values):
        today = fields.Date.today()
        defaults = {
            "lease_id": self.lease.id,
            "due_date": today,
            "amount": 100.0,
        }
        defaults.update(values)
        return self.payment_model.create(defaults)

    def test_sequence_by_payment_method(self):
        cash = self._create_payment(payment_method="cash")
        bank = self._create_payment(payment_method="bank_transfer")
        other = self._create_payment()
        self.assertTrue(cash.name.startswith("CASH/"), cash.name)
        self.assertTrue(bank.name.startswith("BANK/"), bank.name)
        self.assertTrue(other.name.startswith("OTHER/"), other.name)

    def test_related_fields(self):
        payment = self._create_payment(payment_method="cash")
        self.assertEqual(payment.tenant_id, self.tenant)
        self.assertEqual(payment.property_id, self.property)

    def test_payment_constraints(self):
        today = fields.Date.today()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._create_payment(amount=-1.0)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._create_payment(late_fee=-1.0)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._create_payment(payment_date=today - timedelta(days=1))
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._create_payment(state="paid")

    def test_state_actions_and_cron(self):
        payment = self._create_payment(payment_method="cash")
        self.assertEqual(payment.state, "draft")
        payment.action_mark_pending()
        self.assertEqual(payment.state, "pending")
        payment.action_mark_paid()
        self.assertEqual(payment.state, "paid")
        self.assertEqual(payment.payment_date, fields.Date.today())

        cron_payment = self._create_payment(
            payment_method="cash",
            payment_date=fields.Date.today(),
        )
        self.payment_model._cron_update_payment_states()
        self.assertEqual(cron_payment.state, "paid")
