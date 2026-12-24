from odoo.tests import HttpCase, tagged

from .common import RealEstateCommon


@tagged("post_install", "-at_install")
class TestRealEstatePortal(RealEstateCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tenant_a = cls._create_tenant(
            name="Portal Tenant A",
            email="portal_tenant_a@example.com",
        )
        cls.tenant_b = cls._create_tenant(
            name="Portal Tenant B",
            email="portal_tenant_b@example.com",
        )
        cls.property_a = cls._create_property(name="Portal Property A")
        cls.property_b = cls._create_property(name="Portal Property B")
        cls.available_property = cls._create_property(name="Portal Available Property")
        cls.lease_a = cls._create_lease(
            cls.property_a, cls.tenant_a, state="active"
        )
        cls.lease_b = cls._create_lease(
            cls.property_b, cls.tenant_b, state="active"
        )
        cls.maintenance_a = cls.maintenance_model.create({
            "property_id": cls.property_a.id,
            "lease_id": cls.lease_a.id,
            "tenant_id": cls.tenant_a.id,
            "description": "Portal A Maintenance Issue",
        })
        cls.maintenance_b = cls.maintenance_model.create({
            "property_id": cls.property_b.id,
            "lease_id": cls.lease_b.id,
            "tenant_id": cls.tenant_b.id,
            "description": "Portal B Maintenance Issue",
        })

        for tenant, password in (
            (cls.tenant_a, "PortalPassA123!"),
            (cls.tenant_b, "PortalPassB123!"),
        ):
            tenant.action_create_portal_user()
            tenant.user_id.write({"password": password})

        cls.portal_user_without_tenant = cls._create_user(
            "portal_without_tenant",
            ["base.group_portal"],
        )
        cls.portal_user_without_tenant.write({"password": "PortalPassC123!"})

    def test_portal_pages_for_linked_tenant(self):
        self.authenticate(self.tenant_a.email, "PortalPassA123!")
        base_url = self.base_url()

        home = self.opener.get(base_url + "/my/home")
        self.assertEqual(home.status_code, 200)
        self.assertIn("My Leases", home.text)
        self.assertIn("My Maintenance Requests", home.text)
        self.assertIn("My Property", home.text)

        leases = self.opener.get(base_url + "/my/leases")
        self.assertEqual(leases.status_code, 200)
        self.assertIn("Portal Property A", leases.text)
        self.assertNotIn("Portal Property B", leases.text)
        self.assertNotIn("Portal Tenant B", leases.text)

        maintenance = self.opener.get(base_url + "/my/maintenance")
        self.assertEqual(maintenance.status_code, 200)
        self.assertIn("Portal A Maintenance Issue", maintenance.text)
        self.assertNotIn("Portal B Maintenance Issue", maintenance.text)

        property_page = self.opener.get(base_url + "/my/property")
        self.assertEqual(property_page.status_code, 200)
        self.assertIn("Portal Property A", property_page.text)
        self.assertNotIn("Portal Property B", property_page.text)

    def test_portal_counters(self):
        self.authenticate(self.tenant_a.email, "PortalPassA123!")
        response = self.opener.request(
            "POST",
            self.base_url() + "/my/counters",
            json={
                "jsonrpc": "2.0",
                "method": "call",
                "params": {
                    "counters": [
                        "lease_count",
                        "maintenance_request_count",
                        "property_count",
                    ],
                },
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["result"], {
            "lease_count": 1,
            "maintenance_request_count": 1,
            "property_count": 1,
        })

    def test_portal_pages_without_linked_tenant(self):
        self.authenticate(
            self.portal_user_without_tenant.login,
            "PortalPassC123!",
        )
        base_url = self.base_url()
        for path in ("/my/leases", "/my/maintenance", "/my/property"):
            response = self.opener.get(base_url + path)
            self.assertEqual(response.status_code, 200, path)
            self.assertNotIn("Portal Property A", response.text)
            self.assertNotIn("Portal Property B", response.text)
        leases = self.opener.get(base_url + "/my/leases")
        self.assertIn("No tenant record is linked to your user account", leases.text)

    def test_my_pages_require_login(self):
        response = self.opener.get(self.base_url() + "/my/leases")
        self.assertIn("/web/login", response.url)

    def test_portal_property_detail_access(self):
        base_url = self.base_url()
        self.assertEqual(
            self.opener.get(base_url + "/property/%s" % self.available_property.id).status_code,
            200,
        )
        self.assertEqual(
            self.opener.get(base_url + "/property/%s" % self.property_a.id).status_code,
            404,
        )

        self.authenticate(self.tenant_a.email, "PortalPassA123!")
        own_detail = self.opener.get(base_url + "/property/%s" % self.property_a.id)
        self.assertEqual(own_detail.status_code, 200)
        self.assertIn("Portal Property A", own_detail.text)
        self.assertEqual(
            self.opener.get(base_url + "/property/%s" % self.property_b.id).status_code,
            404,
        )
