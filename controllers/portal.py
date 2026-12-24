from odoo import http
from odoo.addons.portal.controllers.portal import CustomerPortal
from odoo.http import request


class RealEstatePortal(CustomerPortal):

    def _get_portal_tenant(self):
        return request.env["real_estate.tenant"].sudo().search([
            ("user_id", "=", request.env.user.id),
        ], limit=1)

    def _get_portal_counts(self, tenant):
        if not tenant:
            return {
                "lease_count": 0,
                "maintenance_request_count": 0,
                "property_count": 0,
            }
        leases = request.env["real_estate.lease"].sudo().search([
            ("tenant_id", "=", tenant.id),
        ])
        active_leases = leases.filtered(lambda lease: lease.state != "cancelled")
        maintenance_request_count = request.env["real_estate.maintenance.request"].sudo().search_count([
            ("tenant_id", "=", tenant.id),
        ])
        return {
            "lease_count": len(leases),
            "maintenance_request_count": maintenance_request_count,
            "property_count": len(active_leases.mapped("property_id")),
        }

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        portal_counters = ("lease_count", "maintenance_request_count", "property_count")
        if any(counter in counters for counter in portal_counters):
            counts = self._get_portal_counts(self._get_portal_tenant())
            for key, value in counts.items():
                if key in counters:
                    values[key] = value
        return values

    def _prepare_portal_layout_values(self):
        values = super()._prepare_portal_layout_values()
        tenant = self._get_portal_tenant()
        values.update(self._get_portal_counts(tenant))
        values["tenant"] = tenant
        return values

    @http.route(["/my/leases", "/my/leases/page/<int:page>"], type="http", auth="user", website=True)
    def portal_my_leases(self, page=1, **kw):
        values = self._prepare_portal_layout_values()
        tenant = values["tenant"]
        leases = request.env["real_estate.lease"].sudo()
        if tenant:
            leases = leases.search([
                ("tenant_id", "=", tenant.id),
            ], order="start_date desc, id desc")
        values["leases"] = leases
        return request.render("real_estate.portal_my_leases", values)

    @http.route(["/my/maintenance", "/my/maintenance/page/<int:page>"], type="http", auth="user", website=True)
    def portal_my_maintenance(self, page=1, **kw):
        values = self._prepare_portal_layout_values()
        tenant = values["tenant"]
        maintenance_requests = request.env["real_estate.maintenance.request"].sudo()
        if tenant:
            maintenance_requests = maintenance_requests.search([
                ("tenant_id", "=", tenant.id),
            ], order="create_date desc, id desc")
        values["maintenance_requests"] = maintenance_requests
        return request.render("real_estate.portal_my_maintenance", values)

    @http.route(["/my/property", "/my/property/page/<int:page>"], type="http", auth="user", website=True)
    def portal_my_property(self, page=1, **kw):
        values = self._prepare_portal_layout_values()
        tenant = values["tenant"]
        if tenant:
            leases = request.env["real_estate.lease"].sudo().search([
                ("tenant_id", "=", tenant.id),
                ("state", "!=", "cancelled"),
            ], order="start_date desc, id desc")
            properties = leases.mapped("property_id")
        else:
            properties = request.env["real_estate.property"].sudo().browse()
        values["properties"] = properties
        return request.render("real_estate.portal_my_property", values)
