# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class MaintenanceRequest(models.Model):
    _name = "real_estate.maintenance.request"
    _description = "Real Estate Maintenance Request"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "urgency desc, id desc"

    name = fields.Char(
        string="Request Title / Code",
        required=True,
        copy=False,
        default=lambda self: _("New"),
        tracking=True,
    )

    property_id = fields.Many2one(
        "real_estate.property",
        string="Property",
        required=True,
        tracking=True,
        index=True,
    )

    lease_id = fields.Many2one(
        "real_estate.lease",
        string="Related Lease",
        domain="[('property_id', '=', property_id)]",
    )

    tenant_id = fields.Many2one(
        "real_estate.tenant",
        string="Tenant",
        tracking=True,
    )

    issue_type = fields.Selection(
        [
            ("plumbing", "Plumbing"),
            ("electrical", "Electrical"),
            ("air_condition", "HVAC / Air Condition"),
            ("structural", "Structural / Carpentry"),
            ("appliance", "Appliance"),
            ("other", "Other"),
        ],
        string="Issue Type",
        default="plumbing",
        tracking=True,
    )
    urgency = fields.Selection(
        [
            ("low", "Low"),
            ("medium", "Medium"),
            ("high", "High"),
            ("emergency", "Emergency"),
        ],
        string="Urgency Level",
        default="medium",
        required=True,
        tracking=True,
    )
    state = fields.Selection(
        [
            ("new", "New"),
            ("in_progress", "In Progress"),
            ("done", "Repaired / Done"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        default="new",
        tracking=True,
    )
    description = fields.Text(string="Problem Description", required=True)
    assigned_to = fields.Many2one(
        "res.users",
        string="Assigned Technician",
        tracking=True,
    )
    scheduled_date = fields.Date(string="Scheduled Date", tracking=True)
    completion_date = fields.Date(string="Completion Date", readonly=True, copy=False)
    actual_cost = fields.Float(string="Maintenance Cost", default=0.0)

    @api.constrains("actual_cost")
    def _check_cost(self):
        for record in self:
            if record.actual_cost < 0:
                raise ValidationError(_("Maintenance cost cannot be negative!"))

    @api.onchange("lease_id")
    def _onchange_lease_id(self):
        if self.lease_id:
            self.tenant_id = self.lease_id.tenant_id
            if not self.property_id:
                self.property_id = self.lease_id.property_id

    @api.onchange("property_id")
    def _onchange_property_id(self):
        if self.property_id and not self.lease_id:
            # Look up active lease for this property if any
            active_lease = self.env["real_estate.lease"].search(
                [("property_id", "=", self.property_id.id), ("state", "=", "active")],
                limit=1,
            )
            if active_lease:
                self.lease_id = active_lease
                self.tenant_id = active_lease.tenant_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                seq = self.env["ir.sequence"].next_by_code("real_estate.maintenance.request")
                vals["name"] = seq or _("MNT-REQ")
        return super().create(vals_list)

    def action_start(self):
        self.write({"state": "in_progress"})

    def action_done(self):
        self.write({
            "state": "done",
            "completion_date": fields.Date.today(),
        })

    def action_cancel(self):
        self.write({"state": "cancelled"})

    def action_reset_new(self):
        self.write({"state": "new"})


    # SCHEDULE DATE THAT WHEN URGENCY IS HIGH OR EMERGENCY, SCHEDULE DATE MUST BE WITHIN 2 DAYS
    def _cron_schedule_high_urgency(self):
        """Scheduled action - schedule high-urgency requests one day ahead"""
        today = fields.Date.today()
        targeted = self.search([
            # urgency = high or emergency
            ('urgency', 'in', ['high', 'emergency']),
        ])
        for request in targeted:
            request.write({'scheduled_date': today + timedelta(days=1)})



    def send_reminder_email(self):
            template_xml_id = 'real_estate.email_template_maintenance_upcoming'
            if not template_xml_id:
                return

            template = self.env.ref(template_xml_id, raise_if_not_found=False)
            if not template:
                return

            for lease in self:
                if not lease.tenant_id.email:
                    lease.message_post(body="Could not send reminder: Tenant has no email.")
                    continue
                template.send_mail(lease.id, force_send=True)
                lease.scheduled_date= fields.Date.today()

    def _cron_send_reminder(self):
        """Scheduled action - send reminder for leases whose next payment date is tomorrow"""
        today = fields.Date.today()
        leases = self.search([('scheduled_date', '=', today + timedelta(days=1))])
        if leases:
            leases.send_reminder_email()
