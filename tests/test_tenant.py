from datetime import date

from dateutil.relativedelta import relativedelta
from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger
from psycopg2 import IntegrityError

from .common import RealEstateCommon


@tagged("post_install", "-at_install")
class TestRealEstateTenant(RealEstateCommon, TransactionCase):

    def test_age_computation_and_minor_constraint(self):
        adult = self._create_tenant(date_of_birth=date(1990, 1, 1))
        self.assertGreaterEqual(adult.age, 18)

        no_dob = self._create_tenant()
        self.assertEqual(no_dob.age, 0)

        minor_dob = fields.Date.today() - relativedelta(years=17)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._create_tenant(date_of_birth=minor_dob)

    def test_unique_email(self):
        self._create_tenant(email="unique_tenant@example.com")
        with (
            self.assertRaises(IntegrityError),
            self.env.cr.savepoint(),
            mute_logger("odoo.sql_db"),
        ):
            self._create_tenant(email="unique_tenant@example.com")

    def test_create_portal_user(self):
        tenant = self._create_tenant(email="portal_tenant@example.com")
        result = tenant.action_create_portal_user()
        self.assertEqual(result["tag"], "display_notification")
        self.assertTrue(tenant.user_id)
        self.assertEqual(tenant.user_id.login, tenant.email)
        self.assertTrue(tenant.user_id.has_group("base.group_portal"))
        with self.assertRaises(UserError):
            tenant.action_create_portal_user()

    def test_create_portal_user_rejects_existing_internal_user(self):
        user = self._create_user("existing_portal", ["base.group_user"])
        tenant = self._create_tenant(email=user.login)
        with self.assertRaises(UserError):
            tenant.action_create_portal_user()
        self.assertFalse(tenant.user_id)

    def test_create_portal_user_links_existing_portal_user(self):
        user = self._create_user("existing_portal_user", ["base.group_portal"])
        tenant = self._create_tenant(email=user.login)
        tenant.action_create_portal_user()
        self.assertEqual(tenant.user_id, user)

    def test_lease_count_and_view_leases(self):
        tenant = self._create_tenant()
        self._create_lease(tenant_record=tenant)
        self.assertEqual(tenant.lease_count, 1)
        action = tenant.action_view_leases()
        self.assertIsInstance(action["name"], str)
        self.assertEqual(action["name"], f"Leases for {tenant.name}")
        self.assertEqual(action["res_model"], "real_estate.lease")
        self.assertEqual(action["view_mode"], "tree,form")
        self.assertEqual(action["domain"], [("tenant_id", "=", tenant.id)])
        self.assertEqual(action["context"], {"default_tenant_id": tenant.id})
