# -*- coding: utf-8 -*-

from odoo import fields, http
from odoo.http import request

from .common import (
    ApiError,
    api_endpoint,
    json_body,
    parse_date,
    parse_email,
    parse_pagination,
    parse_text,
    reject_unknown_fields,
    success,
)

TENANT_FIELDS = (
    "name",
    "email",
    "phone",
    "mobile",
    "city",
    "date_of_birth",
    "notes",
)


def _get_tenant(tenant_id):
    tenant = request.env["real_estate.tenant"].browse(tenant_id)
    if not tenant.exists():
        raise ApiError("Tenant not found", 404)
    return tenant


def _serialize_tenant(tenant):
    return {
        "id": tenant.id,
        "name": tenant.name,
        "email": tenant.email,
        "phone": tenant.phone,
        "mobile": tenant.mobile,
        "city": tenant.city,
        "date_of_birth": (
            fields.Date.to_string(tenant.date_of_birth)
            if tenant.date_of_birth
            else None
        ),
        "notes": tenant.notes,
        "active": tenant.active,
        "created_by_api": tenant.created_by_api,
        "lease_count": tenant.lease_count,
    }


def _ensure_unique_email(email, exclude_id=None):
    domain = [("email", "=ilike", email)]
    if exclude_id:
        domain.append(("id", "!=", exclude_id))
    if request.env["real_estate.tenant"].search_count(domain):
        raise ApiError("A tenant with this email already exists", 400)


def _prepare_values(data, creating=False):
    reject_unknown_fields(data, TENANT_FIELDS)
    values = {}
    if "name" in data or creating:
        values["name"] = parse_text(
            data.get("name"), "name", required=True
        )
    if "email" in data or creating:
        values["email"] = parse_email(
            data.get("email"), "email", required=True
        )
    for field_name in ("phone", "mobile", "city", "notes"):
        if field_name in data:
            values[field_name] = parse_text(data[field_name], field_name)
    if "date_of_birth" in data:
        values["date_of_birth"] = parse_date(
            data["date_of_birth"], "date_of_birth", required=False
        )
    return values


class TenantApi(http.Controller):

    @http.route(
        "/api/v1/tenants",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
    )
    @api_endpoint()
    def list_tenants(self, **kwargs):
        limit, offset = parse_pagination()
        args = request.httprequest.args
        domain = []
        email = args.get("email")
        if email:
            domain.append(("email", "ilike", email))
        name = args.get("name")
        if name:
            domain.append(("name", "ilike", name))
        tenant_model = request.env["real_estate.tenant"]
        total = tenant_model.search_count(domain)
        records = tenant_model.search(
            domain, limit=limit, offset=offset, order="name asc"
        )
        return success(
            [_serialize_tenant(record) for record in records],
            count=total,
            limit=limit,
            offset=offset,
        )

    @http.route(
        "/api/v1/tenants",
        type="http",
        auth="none",
        methods=["POST"],
        csrf=False,
    )
    @api_endpoint(manager=True)
    def create_tenant(self, **kwargs):
        values = _prepare_values(json_body(), creating=True)
        _ensure_unique_email(values["email"])
        values["created_by_api"] = True
        tenant = request.env["real_estate.tenant"].create(values)
        return success(_serialize_tenant(tenant), status=201)

    @http.route(
        "/api/v1/tenants/<int:tenant_id>",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
    )
    @api_endpoint()
    def get_tenant(self, tenant_id, **kwargs):
        return success(_serialize_tenant(_get_tenant(tenant_id)))

    @http.route(
        "/api/v1/tenants/<int:tenant_id>",
        type="http",
        auth="none",
        methods=["PUT", "PATCH"],
        csrf=False,
    )
    @api_endpoint(manager=True)
    def update_tenant(self, tenant_id, **kwargs):
        tenant = _get_tenant(tenant_id)
        values = _prepare_values(json_body(), creating=False)
        if not values:
            raise ApiError("No updatable fields provided", 400)
        if "email" in values:
            _ensure_unique_email(values["email"], exclude_id=tenant.id)
        tenant.write(values)
        return success(_serialize_tenant(tenant))

    @http.route(
        "/api/v1/tenants/<int:tenant_id>",
        type="http",
        auth="none",
        methods=["DELETE"],
        csrf=False,
    )
    @api_endpoint(manager=True)
    def delete_tenant(self, tenant_id, **kwargs):
        tenant = _get_tenant(tenant_id)
        if tenant.lease_ids:
            raise ApiError("Tenant has related leases", 409)
        tenant.unlink()
        return success({"id": tenant_id, "deleted": True})
