# -*- coding: utf-8 -*-

from odoo import http
from odoo.http import request

from .common import (
    api_endpoint,
    json_body,
    parse_choice,
    parse_email,
    parse_float,
    parse_text,
    reject_unknown_fields,
    success,
)

PROPERTY_TYPES = ("apartment", "house", "villa", "commercial")
CREATE_FIELDS = (
    "name",
    "email",
    "phone",
    "property_type",
    "preferred_budget",
)


class CrmLeadApi(http.Controller):

    @http.route(
        "/api/v1/crm-leads",
        type="http",
        auth="none",
        methods=["POST"],
        csrf=False,
    )
    @api_endpoint()
    def create_crm_lead(self, **kwargs):
        data = json_body()
        reject_unknown_fields(data, CREATE_FIELDS)
        values = {
            "name": parse_text(data.get("name"), "name", required=True),
            "email_from": parse_email(
                data.get("email"), "email", required=True
            ),
        }
        if "phone" in data:
            values["phone"] = parse_text(data["phone"], "phone")
        if "property_type" in data:
            values["property_type"] = parse_choice(
                data["property_type"], "property_type", PROPERTY_TYPES
            )
        if "preferred_budget" in data:
            values["preferred_budget"] = parse_float(
                data["preferred_budget"], "preferred_budget", minimum=0
            )
        lead = request.env["crm.lead"].create(values)
        return success({
            "id": lead.id,
            "name": lead.name,
            "email": lead.email_from,
            "phone": lead.phone,
            "property_type": lead.property_type,
            "preferred_budget": lead.preferred_budget,
        }, status=201)
