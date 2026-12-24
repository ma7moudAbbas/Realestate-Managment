# -*- coding: utf-8 -*-

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestRealEstateApi(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        cls.manager = cls.env["res.users"].create({
            "name": "API Manager",
            "login": "api_manager",
            "email": "api_manager@example.com",
            "company_id": company.id,
            "company_ids": [(6, 0, [company.id])],
            "groups_id": [(6, 0, [
                cls.env.ref("base.group_user").id,
                cls.env.ref("real_estate.group_property_manager").id,
                cls.env.ref("sales_team.group_sale_salesman").id,
            ])],
        })
        cls.agent = cls.env["res.users"].create({
            "name": "API Agent",
            "login": "api_agent",
            "email": "api_agent@example.com",
            "company_id": company.id,
            "company_ids": [(6, 0, [company.id])],
            "groups_id": [(6, 0, [
                cls.env.ref("base.group_user").id,
                cls.env.ref("real_estate.group_agent").id,
            ])],
        })
        cls.manager_key = cls.env["res.users.apikeys"].with_user(
            cls.manager
        )._generate(None, "Manager Test Key")
        cls.agent_key = cls.env["res.users.apikeys"].with_user(
            cls.agent
        )._generate(None, "Agent Test Key")

    def _headers(self, key):
        return {"Authorization": f"Bearer {key}"}

    def _url(self, path):
        return f"{self.base_url()}{path}"

    def _request(self, method, path, key=None, payload=None, params=None):
        headers = self._headers(key) if key else {}
        url = self._url(path)
        if method == "GET":
            return self.opener.get(url, headers=headers, params=params)
        return self.opener.request(
            method, url, headers=headers, json=payload
        )

    def _create_property(self, **values):
        defaults = {"name": "Test Property", "price": 1000.0}
        defaults.update(values)
        return self.env["real_estate.property"].create(defaults)

    def _create_tenant(self, **values):
        defaults = {
            "name": "Test Tenant",
            "email": "test_tenant@example.com",
        }
        defaults.update(values)
        return self.env["real_estate.tenant"].create(defaults)

    def test_auth_check(self):
        response = self._request(
            "GET", "/api/v1/auth/check", key=self.manager_key
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "success")
        self.assertEqual(payload["data"]["uid"], self.manager.id)
        self.assertEqual(payload["data"]["login"], self.manager.login)

    def test_auth_rejects_missing_and_invalid_keys(self):
        missing = self._request("GET", "/api/v1/auth/check")
        self.assertEqual(missing.status_code, 401)
        self.assertEqual(
            missing.json(),
            {"status": "error", "message": "Unauthorized"},
        )

        invalid = self._request(
            "GET", "/api/v1/auth/check", key="not-a-valid-api-key"
        )
        self.assertEqual(invalid.status_code, 401)

    def test_property_crud(self):
        create = self._request(
            "POST",
            "/api/v1/properties",
            key=self.manager_key,
            payload={
                "name": "API Seafront Villa",
                "price": 2500,
                "deposit": 500,
                "bedrooms": 4,
                "bathrooms": 3,
                "property_type": "villa",
                "external_id": "ext-api-001",
                "date_availability": "2027-01-15",
            },
        )
        self.assertEqual(create.status_code, 201, create.text)
        created = create.json()["data"]
        property_id = created["id"]
        self.assertEqual(created["name"], "API Seafront Villa")
        self.assertEqual(created["state"], "draft")
        self.assertEqual(created["date_availability"], "2027-01-15")

        prop = self.env["real_estate.property"].browse(property_id)
        self.assertTrue(prop.exists())
        self.assertEqual(prop.price, 2500)

        read = self._request(
            "GET",
            f"/api/v1/properties/{property_id}",
            key=self.manager_key,
        )
        self.assertEqual(read.status_code, 200)
        self.assertEqual(read.json()["data"]["id"], property_id)

        update = self._request(
            "PUT",
            f"/api/v1/properties/{property_id}",
            key=self.manager_key,
            payload={"price": 2750, "state": "available"},
        )
        self.assertEqual(update.status_code, 200, update.text)
        self.assertEqual(update.json()["data"]["price"], 2750)
        self.assertEqual(update.json()["data"]["state"], "available")

        patch = self._request(
            "PATCH",
            f"/api/v1/properties/{property_id}",
            key=self.manager_key,
            payload={"description": "Updated via API"},
        )
        self.assertEqual(patch.status_code, 200, patch.text)
        self.assertEqual(
            patch.json()["data"]["description"], "Updated via API"
        )

        listing = self._request(
            "GET",
            "/api/v1/properties",
            key=self.manager_key,
            params={"state": "available", "limit": 100},
        )
        self.assertEqual(listing.status_code, 200)
        listing_payload = listing.json()
        self.assertEqual(listing_payload["status"], "success")
        self.assertEqual(listing_payload["limit"], 100)
        self.assertIn(
            property_id,
            [item["id"] for item in listing_payload["data"]],
        )

        missing = self._request(
            "GET",
            "/api/v1/properties/999999999",
            key=self.manager_key,
        )
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["message"], "Property not found")

        delete = self._request(
            "DELETE",
            f"/api/v1/properties/{property_id}",
            key=self.manager_key,
        )
        self.assertEqual(delete.status_code, 200, delete.text)
        self.assertTrue(delete.json()["data"]["deleted"])
        self.assertFalse(prop.exists())

    def test_property_delete_guards(self):
        prop = self._create_property(name="Leased Property", price=900)
        tenant = self._create_tenant(
            name="Lease Tenant", email="lease_tenant@example.com"
        )
        self.env["real_estate.lease"].create({
            "property_id": prop.id,
            "tenant_id": tenant.id,
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "monthly_rent": 900,
        })
        response = self._request(
            "DELETE",
            f"/api/v1/properties/{prop.id}",
            key=self.manager_key,
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.json()["message"],
            "Property has related leases or maintenance requests",
        )

    def test_property_validation_and_permissions(self):
        missing_price = self._request(
            "POST",
            "/api/v1/properties",
            key=self.manager_key,
            payload={"name": "No Price"},
        )
        self.assertEqual(missing_price.status_code, 400)

        unknown = self._request(
            "POST",
            "/api/v1/properties",
            key=self.manager_key,
            payload={"name": "X", "price": 10, "bogus": 1},
        )
        self.assertEqual(unknown.status_code, 400)
        self.assertIn("bogus", unknown.json()["message"])

        bad_type = self._request(
            "POST",
            "/api/v1/properties",
            key=self.manager_key,
            payload={"name": "X", "price": 10, "property_type": "castle"},
        )
        self.assertEqual(bad_type.status_code, 400)

        negative = self._request(
            "POST",
            "/api/v1/properties",
            key=self.manager_key,
            payload={"name": "X", "price": 10, "deposit": -1},
        )
        self.assertEqual(negative.status_code, 400)

        forbidden = self._request(
            "POST",
            "/api/v1/properties",
            key=self.agent_key,
            payload={"name": "Agent Property", "price": 10},
        )
        self.assertEqual(forbidden.status_code, 403)
        self.assertEqual(forbidden.json()["message"], "Forbidden")

        bad_limit = self._request(
            "GET",
            "/api/v1/properties",
            key=self.manager_key,
            params={"limit": "abc"},
        )
        self.assertEqual(bad_limit.status_code, 400)

        large_limit = self._request(
            "GET",
            "/api/v1/properties",
            key=self.manager_key,
            params={"limit": 500},
        )
        self.assertEqual(large_limit.status_code, 200)
        self.assertEqual(large_limit.json()["limit"], 100)

    def test_agent_can_read_assigned_property_but_cannot_write(self):
        prop = self._create_property(
            name="Agent Assigned Property",
            price=1100,
            agent_id=self.agent.id,
        )
        response = self._request(
            "GET",
            f"/api/v1/properties/{prop.id}",
            key=self.agent_key,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["id"], prop.id)

        listing = self._request(
            "GET", "/api/v1/properties", key=self.agent_key
        )
        self.assertEqual(listing.status_code, 200)

        forbidden = self._request(
            "PUT",
            f"/api/v1/properties/{prop.id}",
            key=self.agent_key,
            payload={"price": 1200},
        )
        self.assertEqual(forbidden.status_code, 403)

    def test_tenant_crud_and_validation(self):
        create = self._request(
            "POST",
            "/api/v1/tenants",
            key=self.manager_key,
            payload={
                "name": "API Tenant",
                "email": "api_tenant@example.com",
                "phone": "+201234567890",
                "city": "Cairo",
                "date_of_birth": "1990-05-10",
            },
        )
        self.assertEqual(create.status_code, 201, create.text)
        tenant = create.json()["data"]
        tenant_id = tenant["id"]
        self.assertTrue(tenant["created_by_api"])
        self.assertEqual(tenant["email"], "api_tenant@example.com")

        duplicate = self._request(
            "POST",
            "/api/v1/tenants",
            key=self.manager_key,
            payload={
                "name": "Duplicate Tenant",
                "email": "API_TENANT@example.com",
            },
        )
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("already exists", duplicate.json()["message"])

        bad_email = self._request(
            "POST",
            "/api/v1/tenants",
            key=self.manager_key,
            payload={"name": "Bad Email", "email": "not-an-email"},
        )
        self.assertEqual(bad_email.status_code, 400)

        underage = self._request(
            "POST",
            "/api/v1/tenants",
            key=self.manager_key,
            payload={
                "name": "Young Tenant",
                "email": "young_tenant@example.com",
                "date_of_birth": "2015-01-01",
            },
        )
        self.assertEqual(underage.status_code, 400)
        self.assertIn("18", underage.json()["message"])

        read = self._request(
            "GET", f"/api/v1/tenants/{tenant_id}", key=self.manager_key
        )
        self.assertEqual(read.status_code, 200)
        self.assertEqual(read.json()["data"]["city"], "Cairo")

        update = self._request(
            "PUT",
            f"/api/v1/tenants/{tenant_id}",
            key=self.manager_key,
            payload={"phone": "+201111111111", "city": "Giza"},
        )
        self.assertEqual(update.status_code, 200, update.text)
        self.assertEqual(update.json()["data"]["phone"], "+201111111111")
        self.assertEqual(update.json()["data"]["city"], "Giza")

        listing = self._request(
            "GET",
            "/api/v1/tenants",
            key=self.agent_key,
            params={"email": "api_tenant"},
        )
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.json()["count"], 1)
        self.assertEqual(listing.json()["data"][0]["id"], tenant_id)

        forbidden = self._request(
            "DELETE", f"/api/v1/tenants/{tenant_id}", key=self.agent_key
        )
        self.assertEqual(forbidden.status_code, 403)

        delete = self._request(
            "DELETE", f"/api/v1/tenants/{tenant_id}", key=self.manager_key
        )
        self.assertEqual(delete.status_code, 200, delete.text)
        self.assertFalse(
            self.env["real_estate.tenant"].browse(tenant_id).exists()
        )

    def test_tenant_delete_guard(self):
        prop = self._create_property(name="Tenant Guard Property", price=950)
        tenant = self._create_tenant(
            name="Tenant Guard", email="tenant_guard@example.com"
        )
        self.env["real_estate.lease"].create({
            "property_id": prop.id,
            "tenant_id": tenant.id,
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "monthly_rent": 950,
        })
        response = self._request(
            "DELETE", f"/api/v1/tenants/{tenant.id}", key=self.manager_key
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.json()["message"], "Tenant has related leases"
        )

    def test_lease_create_list_and_validation(self):
        prop = self._create_property(name="Lease API Property", price=1200)
        tenant = self._create_tenant(
            name="Lease API Tenant", email="lease_api@example.com"
        )
        create = self._request(
            "POST",
            "/api/v1/leases",
            key=self.manager_key,
            payload={
                "property_id": prop.id,
                "tenant_id": tenant.id,
                "start_date": "2026-02-01",
                "end_date": "2027-01-31",
                "monthly_rent": 1200,
                "deposit_paid": 2400,
                "notes": "API lease",
            },
        )
        self.assertEqual(create.status_code, 201, create.text)
        lease = create.json()["data"]
        lease_id = lease["id"]
        self.assertEqual(lease["state"], "draft")
        self.assertEqual(lease["property_id"], prop.id)
        self.assertEqual(lease["tenant_id"], tenant.id)
        self.assertTrue(lease["name"])

        read = self._request(
            "GET", f"/api/v1/leases/{lease_id}", key=self.manager_key
        )
        self.assertEqual(read.status_code, 200)
        self.assertEqual(read.json()["data"]["id"], lease_id)

        listing = self._request(
            "GET",
            "/api/v1/leases",
            key=self.manager_key,
            params={"tenant_id": tenant.id, "state": "draft"},
        )
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.json()["count"], 1)
        self.assertEqual(listing.json()["data"][0]["id"], lease_id)

        agent_listing = self._request(
            "GET", "/api/v1/leases", key=self.agent_key
        )
        self.assertEqual(agent_listing.status_code, 200)

        missing = self._request(
            "POST",
            "/api/v1/leases",
            key=self.manager_key,
            payload={"property_id": prop.id},
        )
        self.assertEqual(missing.status_code, 400)

        invalid_dates = self._request(
            "POST",
            "/api/v1/leases",
            key=self.manager_key,
            payload={
                "property_id": prop.id,
                "tenant_id": tenant.id,
                "start_date": "2026-02-01",
                "end_date": "2026-01-01",
                "monthly_rent": 1200,
            },
        )
        self.assertEqual(invalid_dates.status_code, 400)
        self.assertIn("end date", invalid_dates.json()["message"].lower())

        zero_rent = self._request(
            "POST",
            "/api/v1/leases",
            key=self.manager_key,
            payload={
                "property_id": prop.id,
                "tenant_id": tenant.id,
                "start_date": "2026-02-01",
                "end_date": "2027-01-31",
                "monthly_rent": 0,
            },
        )
        self.assertEqual(zero_rent.status_code, 400)

        bad_date = self._request(
            "POST",
            "/api/v1/leases",
            key=self.manager_key,
            payload={
                "property_id": prop.id,
                "tenant_id": tenant.id,
                "start_date": "2026-13-01",
                "end_date": "2027-01-31",
                "monthly_rent": 1200,
            },
        )
        self.assertEqual(bad_date.status_code, 400)

        missing_property = self._request(
            "POST",
            "/api/v1/leases",
            key=self.manager_key,
            payload={
                "property_id": 999999999,
                "tenant_id": tenant.id,
                "start_date": "2026-02-01",
                "end_date": "2027-01-31",
                "monthly_rent": 1200,
            },
        )
        self.assertEqual(missing_property.status_code, 400)
        self.assertIn(
            "Property not found", missing_property.json()["message"]
        )

        forbidden = self._request(
            "POST",
            "/api/v1/leases",
            key=self.agent_key,
            payload={
                "property_id": prop.id,
                "tenant_id": tenant.id,
                "start_date": "2026-02-01",
                "end_date": "2027-01-31",
                "monthly_rent": 1200,
            },
        )
        self.assertEqual(forbidden.status_code, 403)

        missing_lease = self._request(
            "GET", "/api/v1/leases/999999999", key=self.manager_key
        )
        self.assertEqual(missing_lease.status_code, 404)

    def test_crm_lead_create(self):
        response = self._request(
            "POST",
            "/api/v1/crm-leads",
            key=self.manager_key,
            payload={
                "name": "API Lead",
                "email": "api_lead@example.com",
                "phone": "+201234567890",
                "property_type": "villa",
                "preferred_budget": 750000,
            },
        )
        self.assertEqual(response.status_code, 201, response.text)
        data = response.json()["data"]
        self.assertTrue(data["id"])
        lead = self.env["crm.lead"].browse(data["id"])
        self.assertTrue(lead.exists())
        self.assertEqual(lead.email_from, "api_lead@example.com")
        self.assertEqual(lead.property_type, "villa")
        self.assertEqual(lead.preferred_budget, 750000)

        missing = self._request(
            "POST",
            "/api/v1/crm-leads",
            key=self.manager_key,
            payload={"name": "Missing Email"},
        )
        self.assertEqual(missing.status_code, 400)

        invalid_type = self._request(
            "POST",
            "/api/v1/crm-leads",
            key=self.manager_key,
            payload={
                "name": "Bad Type",
                "email": "bad_type@example.com",
                "property_type": "castle",
            },
        )
        self.assertEqual(invalid_type.status_code, 400)

        forbidden = self._request(
            "POST",
            "/api/v1/crm-leads",
            key=self.agent_key,
            payload={
                "name": "Agent Lead",
                "email": "agent_lead@example.com",
            },
        )
        self.assertEqual(forbidden.status_code, 403)
