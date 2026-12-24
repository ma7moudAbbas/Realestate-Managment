# -*- coding: utf-8 -*-

from odoo import fields, http
from odoo.http import request

from .common import (
    ApiError,
    api_endpoint,
    json_body,
    parse_choice,
    parse_date,
    parse_float,
    parse_int,
    parse_pagination,
    parse_text,
    reject_unknown_fields,
    success,
)

LEASE_STATES = ("draft", "active", "expired", "cancelled")
CREATE_FIELDS = (
    "property_id",
    "tenant_id",
    "start_date",
    "end_date",
    "monthly_rent",
    "deposit_paid",
    "notes",
)


def _get_lease(lease_id):
    lease = request.env["real_estate.lease"].browse(lease_id)
    if not lease.exists():
        raise ApiError("Lease not found", 404)
    return lease


def _ensure_reference(model_name, record_id, label):
    record = request.env[model_name].browse(record_id)
    if not record.exists():
        raise ApiError(f"{label} not found", 400)
    return record


def _serialize_lease(lease):
    return {
        "id": lease.id,
        "name": lease.name,
        "property_id": lease.property_id.id,
        "property": lease.property_id.name,
        "tenant_id": lease.tenant_id.id,
        "tenant": lease.tenant_id.name,
        "start_date": fields.Date.to_string(lease.start_date),
        "end_date": fields.Date.to_string(lease.end_date),
        "monthly_rent": lease.monthly_rent,
        "deposit_paid": lease.deposit_paid,
        "duration_months": lease.duration_months,
        "total_rent": lease.total_rent,
        "state": lease.state,
    }


def _prepare_create_values(data):
    reject_unknown_fields(data, CREATE_FIELDS)
    property_id = parse_int(
        data.get("property_id"), "property_id", required=True, minimum=1
    )
    tenant_id = parse_int(
        data.get("tenant_id"), "tenant_id", required=True, minimum=1
    )
    _ensure_reference("real_estate.property", property_id, "Property")
    _ensure_reference("real_estate.tenant", tenant_id, "Tenant")
    values = {
        "property_id": property_id,
        "tenant_id": tenant_id,
        "start_date": parse_date(
            data.get("start_date"), "start_date", required=True
        ),
        "end_date": parse_date(
            data.get("end_date"), "end_date", required=True
        ),
        "monthly_rent": parse_float(
            data.get("monthly_rent"), "monthly_rent", required=True
        ),
        "state": "draft",
    }
    if "deposit_paid" in data:
        values["deposit_paid"] = parse_float(
            data["deposit_paid"], "deposit_paid", minimum=0
        )
    if "notes" in data:
        values["notes"] = parse_text(data["notes"], "notes")
    return values


class LeaseApi(http.Controller):

    @http.route(
        "/api/v1/leases",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
    )
    @api_endpoint()
    def list_leases(self, **kwargs):
        limit, offset = parse_pagination()
        args = request.httprequest.args
        domain = []
        tenant_id = args.get("tenant_id")
        if tenant_id:
            domain.append((
                "tenant_id",
                "=",
                parse_int(tenant_id, "tenant_id", minimum=1),
            ))
        property_id = args.get("property_id")
        if property_id:
            domain.append((
                "property_id",
                "=",
                parse_int(property_id, "property_id", minimum=1),
            ))
        state = args.get("state")
        if state:
            domain.append((
                "state",
                "=",
                parse_choice(state, "state", LEASE_STATES),
            ))
        lease_model = request.env["real_estate.lease"]
        total = lease_model.search_count(domain)
        records = lease_model.search(
            domain, limit=limit, offset=offset, order="id desc"
        )
        return success(
            [_serialize_lease(record) for record in records],
            count=total,
            limit=limit,
            offset=offset,
        )

    @http.route(
        "/api/v1/leases",
        type="http",
        auth="none",
        methods=["POST"],
        csrf=False,
    )
    @api_endpoint(manager=True)
    def create_lease(self, **kwargs):
        values = _prepare_create_values(json_body())
        lease = request.env["real_estate.lease"].create(values)
        return success(_serialize_lease(lease), status=201)

    @http.route(
        "/api/v1/leases/<int:lease_id>",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
    )
    @api_endpoint()
    def get_lease(self, lease_id, **kwargs):
        return success(_serialize_lease(_get_lease(lease_id)))
