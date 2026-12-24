# -*- coding: utf-8 -*-
from odoo import _, api, fields, models


class MaintenanceRequestWizard(models.TransientModel):
    _name = "maintenance.request.wizard"
    _description = "Maintenance Request Wizard"

    lease_id = fields.Many2one("real_estate.lease", string="Lease Agreement")
    property_id = fields.Many2one(
        "real_estate.property",
        string="Property",
        required=True,
    )
    tenant_id = fields.Many2one("real_estate.tenant", string="Tenant")
    tenant_phone = fields.Char(string="Tenant Phone")

    issue_type = fields.Selection(
        [
            ("plumbing", "Plumbing"),
            ("electrical", "Electrical"),
            ("air_condition", "Air Condition"),
            ("structural", "Structural / Carpentry"),
            ("appliance", "Appliance"),
            ("other", "Other"),
        ],
        string="Issue Type",
        required=True,
        default="plumbing",
    )
    urgency = fields.Selection(
        [
            ("low", "Low"),
            ("medium", "Medium"),
            ("high", "High"),
            ("emergency", "Emergency"),
        ],
        string="Urgency",
        default="medium",
        required=True,
    )
    preferred_date = fields.Date(
        string="Preferred Date",
        default=fields.Date.today,
    )
    description = fields.Text(string="Description", required=True)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        active_model = self.env.context.get("active_model")
        active_id = self.env.context.get("active_id")

        if active_model == "real_estate.lease" and active_id:
            lease = self.env["real_estate.lease"].browse(active_id)
            if lease.exists():
                res.update({
                    "lease_id": lease.id,
                    "property_id": lease.property_id.id,
                    "tenant_id": lease.tenant_id.id,
                    "tenant_phone": lease.tenant_id.phone or lease.tenant_id.mobile,
                })
        elif active_model == "real_estate.property" and active_id:
            prop = self.env["real_estate.property"].browse(active_id)
            if prop.exists():
                res.update({
                    "property_id": prop.id,
                })
        return res

    @api.onchange("lease_id")
    def _onchange_lease_id(self):
        if self.lease_id:
            self.property_id = self.lease_id.property_id
            self.tenant_id = self.lease_id.tenant_id
            self.tenant_phone = self.lease_id.tenant_id.phone or self.lease_id.tenant_id.mobile

    def action_submit_request(self):
        """Create real_estate.maintenance.request record and schedule activity"""
        self.ensure_one()

        # 1. Create real_estate.maintenance.request record
        maintenance_record = self.env["real_estate.maintenance.request"].create({
            "property_id": self.property_id.id,
            "lease_id": self.lease_id.id if self.lease_id else False,
            "tenant_id": self.tenant_id.id if self.tenant_id else False,
            "issue_type": self.issue_type,
            "urgency": self.urgency,
            "description": self.description,
            "scheduled_date": self.preferred_date,
            "state": "new",
        })

        # 2. Send activity notification to property agent if set
        if self.property_id.agent_id:
            try:
                maintenance_record.activity_schedule(
                    "mail.mail_activity_data_todo",
                    user_id=self.property_id.agent_id.id,
                    summary=f"New {self.issue_type.capitalize()} Maintenance Request",
                    note=f"Urgency: {self.urgency}\nDescription: {self.description}",
                )
            except Exception:
                pass

        # 3. Return notification action and close wizard
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Request Submitted"),
                "message": _("Maintenance request %s has been created successfully.", maintenance_record.name),
                "type": "success",
                "sticky": False,
                "next": {"type": "ir.actions.act_window_close"},
            },
        }
