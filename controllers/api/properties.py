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

PROPERTY_TYPES = ("apartment", "house", "villa", "commercial", "other")
PROPERTY_STATES = ("draft", "available", "rented", "sold", "cancelled")
INT_FIELDS = ("bedrooms", "bathrooms", "living_area")
CREATE_FIELDS = (
    "name",
    "description",
    "external_id",
    "bedrooms",
    "bathrooms",
    "living_area",
    "price",
    "deposit",
    "property_type",
    "date_availability",
)
UPDATE_FIELDS = CREATE_FIELDS + ("state",)


def _get_property(property_id):
    prop = request.env["real_estate.property"].browse(property_id)
    if not prop.exists():
        raise ApiError("Property not found", 404)
    return prop


def _serialize_property(prop):
    return {
        "id": prop.id,
        "name": prop.name,
        "property_type": prop.property_type,
        "state": prop.state,
        "price": prop.price,
        "deposit": prop.deposit,
        "bedrooms": prop.bedrooms,
        "bathrooms": prop.bathrooms,
        "living_area": prop.living_area,
        "description": prop.description,
        "external_id": prop.external_id,
        "date_availability": (
            fields.Date.to_string(prop.date_availability)
            if prop.date_availability
            else None
        ),
    }


def _prepare_values(data, creating=False):
    allowed = CREATE_FIELDS if creating else UPDATE_FIELDS
    reject_unknown_fields(data, allowed)
    values = {}
    if "name" in data or creating:
        values["name"] = parse_text(
            data.get("name"), "name", required=True
        )
    if "price" in data or creating:
        values["price"] = parse_float(
            data.get("price"), "price", required=True, minimum=0
        )
    if "deposit" in data:
        values["deposit"] = parse_float(
            data["deposit"], "deposit", minimum=0
        )
    for field_name in INT_FIELDS:
        if field_name in data:
            values[field_name] = parse_int(
                data[field_name], field_name, minimum=0
            )
    for field_name in ("description", "external_id"):
        if field_name in data:
            values[field_name] = parse_text(data[field_name], field_name)
    if "property_type" in data:
        values["property_type"] = parse_choice(
            data["property_type"], "property_type", PROPERTY_TYPES
        )
    if "state" in data:
        values["state"] = parse_choice(
            data["state"], "state", PROPERTY_STATES
        )
    if "date_availability" in data:
        values["date_availability"] = parse_date(
            data["date_availability"], "date_availability", required=False
        )
    return values


class PropertyApi(http.Controller):

    @http.route(
        "/api/v1/properties",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
    )
    @api_endpoint()
    def list_properties(self, **kwargs):
        limit, offset = parse_pagination()
        args = request.httprequest.args
        domain = []
        state = args.get("state")
        if state:
            domain.append((
                "state",
                "=",
                parse_choice(state, "state", PROPERTY_STATES),
            ))
        property_type = args.get("property_type")
        if property_type:
            domain.append((
                "property_type",
                "=",
                parse_choice(property_type, "property_type", PROPERTY_TYPES),
            ))
        property_model = request.env["real_estate.property"]
        total = property_model.search_count(domain)
        records = property_model.search(
            domain, limit=limit, offset=offset, order="id desc"
        )
        return success(
            [_serialize_property(record) for record in records],
            count=total,
            limit=limit,
            offset=offset,
        )

    @http.route(
        "/api/v1/properties",
        type="http",
        auth="none",
        methods=["POST"],
        csrf=False,
    )
    @api_endpoint(manager=True)
    def create_property(self, **kwargs):
        values = _prepare_values(json_body(), creating=True)
        prop = request.env["real_estate.property"].create(values)
        return success(_serialize_property(prop), status=201)

    @http.route(
        "/api/v1/properties/<int:property_id>",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
    )
    @api_endpoint()
    def get_property(self, property_id, **kwargs):
        return success(_serialize_property(_get_property(property_id)))

    @http.route(
        "/api/v1/properties/<int:property_id>",
        type="http",
        auth="none",
        methods=["PUT", "PATCH"],
        csrf=False,
    )
    @api_endpoint(manager=True)
    def update_property(self, property_id, **kwargs):
        prop = _get_property(property_id)
        values = _prepare_values(json_body(), creating=False)
        if not values:
            raise ApiError("No updatable fields provided", 400)
        prop.write(values)
        return success(_serialize_property(prop))

    @http.route(
        "/api/v1/properties/<int:property_id>",
        type="http",
        auth="none",
        methods=["DELETE"],
        csrf=False,
    )
    @api_endpoint(manager=True)
    def delete_property(self, property_id, **kwargs):
        prop = _get_property(property_id)
        if prop.lease_ids or prop.maintenance_ids:
            raise ApiError(
                "Property has related leases or maintenance requests", 409
            )
        prop.unlink()
        return success({"id": property_id, "deleted": True})
