from datetime import date


class RealEstateCommon:

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.property_model = cls.env["real_estate.property"]
        cls.tenant_model = cls.env["real_estate.tenant"]
        cls.lease_model = cls.env["real_estate.lease"]
        cls.payment_model = cls.env["lease.payment"]
        cls.maintenance_model = cls.env["real_estate.maintenance.request"]
        cls.property_seq = 0
        cls.tenant_seq = 0

    @classmethod
    def _create_property(cls, **values):
        cls.property_seq += 1
        defaults = {
            "name": "Test Property %s" % cls.property_seq,
            "price": 1000.0,
            "state": "available",
        }
        defaults.update(values)
        return cls.property_model.create(defaults)

    @classmethod
    def _create_tenant(cls, **values):
        cls.tenant_seq += 1
        defaults = {
            "name": "Test Tenant %s" % cls.tenant_seq,
            "email": "tenant_%s@example.com" % cls.tenant_seq,
        }
        defaults.update(values)
        return cls.tenant_model.create(defaults)

    @classmethod
    def _create_lease(cls, property_record=None, tenant_record=None, **values):
        property_record = property_record or cls._create_property()
        tenant_record = tenant_record or cls._create_tenant()
        defaults = {
            "property_id": property_record.id,
            "tenant_id": tenant_record.id,
            "start_date": date(2027, 1, 1),
            "end_date": date(2027, 12, 31),
            "monthly_rent": 1000.0,
            "deposit_paid": 0.0,
            "state": "draft",
        }
        defaults.update(values)
        return cls.lease_model.create(defaults)

    @classmethod
    def _create_user(cls, login, groups):
        company = cls.env.company
        return cls.env["res.users"].create({
            "name": login.replace("_", " ").title(),
            "login": login,
            "email": "%s@example.com" % login,
            "company_id": company.id,
            "company_ids": [(6, 0, [company.id])],
            "groups_id": [(6, 0, [cls.env.ref(group).id for group in groups])],
        })
