from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged

from .common import RealEstateCommon


@tagged("post_install", "-at_install")
class TestRealEstateSecurity(RealEstateCommon, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.agent = cls._create_user("security_agent", [
            "base.group_user",
            "real_estate.group_agent",
        ])
        cls.other_agent = cls._create_user("security_other_agent", [
            "base.group_user",
            "real_estate.group_agent",
        ])
        cls.manager = cls._create_user("security_manager", [
            "base.group_user",
            "real_estate.group_property_manager",
        ])

    def test_property_record_rules(self):
        own = self._create_property(agent_id=self.agent.id)
        unassigned = self._create_property(agent_id=False)
        other = self._create_property(agent_id=self.other_agent.id)

        visible = self.env["real_estate.property"].with_user(self.agent).search([])
        self.assertIn(own, visible)
        self.assertIn(unassigned, visible)
        self.assertNotIn(other, visible)

        manager_visible = self.env["real_estate.property"].with_user(self.manager).search([])
        self.assertIn(own, manager_visible)
        self.assertIn(unassigned, manager_visible)
        self.assertIn(other, manager_visible)

    def test_tenant_record_rules_and_acl(self):
        own = self._create_tenant(user_id=self.agent.id)
        unassigned = self._create_tenant()
        other = self._create_tenant(user_id=self.other_agent.id)

        visible = self.env["real_estate.tenant"].with_user(self.agent).search([])
        self.assertIn(own, visible)
        self.assertIn(unassigned, visible)
        self.assertNotIn(other, visible)

        manager_visible = self.env["real_estate.tenant"].with_user(self.manager).search([])
        self.assertIn(own, manager_visible)
        self.assertIn(other, manager_visible)

        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.env["real_estate.tenant"].with_user(self.agent).create({
                "name": "Forbidden Tenant",
                "email": "forbidden_tenant@example.com",
            })

    def test_lease_and_payment_record_rules(self):
        prop = self._create_property(agent_id=self.agent.id)
        tenant = self._create_tenant(user_id=self.agent.id)
        own_lease = self._create_lease(prop, tenant, user_id=self.agent.id)
        unassigned_lease = self._create_lease(prop, tenant, user_id=False)
        other_lease = self._create_lease(prop, tenant, user_id=self.other_agent.id)

        visible_leases = self.env["real_estate.lease"].with_user(self.agent).search([])
        self.assertIn(own_lease, visible_leases)
        self.assertIn(unassigned_lease, visible_leases)
        self.assertNotIn(other_lease, visible_leases)

        own_payment = self.payment_model.create({
            "lease_id": own_lease.id,
            "due_date": "2027-01-01",
            "amount": 100.0,
        })
        unassigned_payment = self.payment_model.create({
            "lease_id": unassigned_lease.id,
            "due_date": "2027-01-01",
            "amount": 100.0,
        })
        other_payment = self.payment_model.create({
            "lease_id": other_lease.id,
            "due_date": "2027-01-01",
            "amount": 100.0,
        })

        visible_payments = self.payment_model.with_user(self.agent).search([])
        self.assertIn(own_payment, visible_payments)
        self.assertIn(unassigned_payment, visible_payments)
        self.assertNotIn(other_payment, visible_payments)

        manager_payments = self.payment_model.with_user(self.manager).search([])
        self.assertIn(own_payment, manager_payments)
        self.assertIn(unassigned_payment, manager_payments)
        self.assertIn(other_payment, manager_payments)

    def test_maintenance_record_rules(self):
        prop = self._create_property(agent_id=self.agent.id)
        assigned = self.maintenance_model.create({
            "property_id": prop.id,
            "description": "Assigned issue",
            "assigned_to": self.agent.id,
        })
        unassigned = self.maintenance_model.create({
            "property_id": prop.id,
            "description": "Unassigned issue",
        })
        other = self.maintenance_model.create({
            "property_id": prop.id,
            "description": "Other issue",
            "assigned_to": self.other_agent.id,
        })

        visible = self.maintenance_model.with_user(self.agent).search([])
        self.assertIn(assigned, visible)
        self.assertNotIn(unassigned, visible)
        self.assertNotIn(other, visible)

        manager_visible = self.maintenance_model.with_user(self.manager).search([])
        self.assertIn(assigned, manager_visible)
        self.assertIn(unassigned, manager_visible)
        self.assertIn(other, manager_visible)

    def test_agent_acl_restrictions(self):
        prop = self._create_property(agent_id=self.agent.id)
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            prop.with_user(self.agent).unlink()
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.maintenance_model.with_user(self.agent).create({
                "property_id": prop.id,
                "description": "Forbidden maintenance",
            })
