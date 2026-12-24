from odoo.exceptions import UserError, ValidationError
from odoo.tests import Form, TransactionCase, tagged

from .common import RealEstateCommon


@tagged("post_install", "-at_install")
class TestRealEstateProperty(RealEstateCommon, TransactionCase):

    def test_defaults_and_computations(self):
        prop = self.property_model.create({
            "name": "Draft Apartment",
            "price": 900.0,
            "living_area": 60,
        })
        self.assertEqual(prop.state, "draft")
        self.assertFalse(prop.available)
        self.assertEqual(prop.total_area, 60)

        prop.write({
            "state": "available",
            "garden": True,
            "garden_area": 15,
        })
        self.assertTrue(prop.available)
        self.assertEqual(prop.total_area, 75)

        prop.write({"garden": False})
        self.assertEqual(prop.total_area, 60)

    def test_onchange_garden_and_price(self):
        form = Form(self.property_model)
        form.name = "Form Property"
        form.price = 1000.0
        self.assertEqual(form.deposit, 100.0)

        form.garden = True
        self.assertEqual(form.garden_area, 10)
        self.assertEqual(form.garden_orientation, "north")

        form.garden = False
        self.assertEqual(form.garden_area, 0)
        self.assertFalse(form.garden_orientation)

    def test_negative_dimensions_rejected(self):
        for values in (
            {"bedrooms": -1},
            {"living_area": -5},
            {"garden_area": -1},
            {"deposit": -1.0},
        ):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                self._create_property(**values)

    def test_state_actions_and_lease_sync(self):
        prop = self._create_property()
        tenant = self._create_tenant()
        lease = self._create_lease(prop, tenant)
        lease.action_confirm()
        self.assertEqual(lease.state, "active")
        self.assertEqual(prop.state, "rented")

        for action in (prop.action_set_available, prop.action_set_sold, prop.action_set_cancelled):
            with self.assertRaises(UserError):
                action()

        lease.action_cancel()
        self.assertEqual(prop.state, "available")

        prop.action_set_sold()
        self.assertEqual(prop.state, "sold")
        with self.assertRaises(UserError):
            prop.action_set_cancelled()

        prop.action_reset_draft()
        self.assertEqual(prop.state, "draft")
        prop.action_set_available()
        self.assertEqual(prop.state, "available")
        prop.action_set_cancelled()
        self.assertEqual(prop.state, "cancelled")
        with self.assertRaises(UserError):
            prop.action_set_available()

    def test_unlink_guards(self):
        prop = self._create_property()
        prop.action_set_sold()
        with self.assertRaises(UserError):
            prop.unlink()

        draft = self.property_model.create({"name": "Deletable", "price": 500.0})
        draft.unlink()
        self.assertFalse(draft.exists())

    def test_smart_button_actions(self):
        prop = self._create_property()
        lease_action = prop.action_view_leases()
        self.assertEqual(lease_action["res_model"], "real_estate.lease")
        self.assertEqual(lease_action["domain"], [("property_id", "=", prop.id)])

        maintenance_action = prop.action_view_maintenances()
        self.assertEqual(maintenance_action["res_model"], "real_estate.maintenance.request")
        self.assertEqual(maintenance_action["domain"], [("property_id", "=", prop.id)])
