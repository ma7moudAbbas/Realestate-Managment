# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class Lease(models.Model):
    _name = "real_estate.lease"
    _description = "Property Lease Agreement"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "start_date desc, id desc"

    name = fields.Char(
        string="Lease Reference",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
        tracking=True,
    )
    property_id = fields.Many2one(
        "real_estate.property",
        string="Property",
        required=True,
        ondelete="restrict",
        tracking=True,
        index=True,
    )
    tenant_id = fields.Many2one(
        "real_estate.tenant",
        string="Tenant",
        required=True,
        ondelete="restrict",
        tracking=True,
        index=True,
    )
    start_date = fields.Date(
        string="Start Date",
        required=True,
        default=fields.Date.today,
        tracking=True,
    )
    end_date = fields.Date(
        string="End Date",
        required=True,
        tracking=True,
    )
    duration_months = fields.Integer(
        string="Duration (Months)",
        compute="_compute_duration",
        store=True,
    )
    monthly_rent = fields.Float(
        string="Monthly Rent",
        required=True,
        tracking=True,
    )
    deposit_paid = fields.Float(
        string="Deposit Paid",
        tracking=True,
    )
    total_rent = fields.Float(
        string="Total Contract Value",
        compute="_compute_total_rent",
        store=True,
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("active", "Active"),
            ("expired", "Expired"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        default="draft",
        required=True,
        tracking=True,
        copy=False,
    )
    user_id = fields.Many2one(
        "res.users",
        string="Responsible Agent",
        default=lambda self: self.env.user,
        tracking=True,
    )

    notes = fields.Text(string="Terms & Conditions")

    is_active = fields.Boolean(
        string='Currently Active', compute='_compute_is_active')

    maintenance_request_ids = fields.One2many(
        "real_estate.maintenance.request", "lease_id", string="Maintenance Request")

    maintenance_count = fields.Integer(
        string="Maintenance Requests",
        compute="_compute_maintenance_count",
    )

    payment_ids = fields.One2many(
        "lease.payment", "lease_id", string="Payments"
    )
    total_cash_amount = fields.Float(
        string="Cash", compute="_compute_payment_method_amounts", store=True
    )
    total_check_amount = fields.Float(
        string="Check", compute="_compute_payment_method_amounts", store=True
    )
    total_bank_transfer_amount = fields.Float(
        string="Bank Transfer", compute="_compute_payment_method_amounts", store=True
    )
    total_credit_card_amount = fields.Float(
        string="Credit Card", compute="_compute_payment_method_amounts", store=True
    )
    total_other_amount = fields.Float(
        string="Other", compute="_compute_payment_method_amounts", store=True
    )
    total_amount = fields.Float(
        string="Total Amount", compute="_compute_total_amount", store=True
    )

    next_electric_recharge = fields.Date(
        string="Next Electric Recharge",
        compute="_compute_next_electric_recharge",
        store=True,
    )

    next_payment_date = fields.Date(
        string="Next Payment Date",
        store=True,
    )

    last_reminder_sent = fields.Date(
        string="Last Reminder Sent",
        readonly=True,
        copy=False,
    )

    _PAYMENT_METHOD_FIELDS = {
        "cash": "total_cash_amount",
        "check": "total_check_amount",
        "bank_transfer": "total_bank_transfer_amount",
        "credit_card": "total_credit_card_amount",
        "other": "total_other_amount",
    }

    def send_reminder_email(self):
        template_xml_id = 'real_estate.email_template_payment_upcoming'
        if not template_xml_id:
            return

        template = self.env.ref(template_xml_id, raise_if_not_found=False)
        if not template:
            return

        for lease in self:
            if not lease.tenant_id.email:
                lease.message_post(
                    body="Could not send reminder: Tenant has no email.")
                continue
            template.send_mail(lease.id, force_send=True)
            lease.last_reminder_sent = fields.Date.today()

    # If next payment date tommorrow send reminder using schdule action

    def _cron_send_reminder(self):
        """Scheduled action - send reminder for leases whose next payment date is tomorrow"""
        today = fields.Date.today()
        leases = self.search(
            [('next_payment_date', '=', today + timedelta(days=1)), ('state', '=', 'active')])
        if leases:
            leases.send_reminder_email()

    # === Computations & Dynamic Defaults ===

    @api.depends("start_date")
    def _compute_next_electric_recharge(self):
        for record in self:
            if record.start_date:
                record.next_electric_recharge = record.start_date + timedelta(days=30)
            else:
                record.next_electric_recharge = False

    @api.onchange("property_id")
    def _onchange_property_id(self):
        if self.property_id:
            self.monthly_rent = self.property_id.price
            self.deposit_paid = self.property_id.deposit

        if self.property_id and not self.property_id.state:
            raise ValidationError("The selected property is not available.")

    @api.depends('start_date', 'end_date')
    def _compute_duration(self):
        """Calculate lease duration in months"""
        for record in self:
            if record.start_date and record.end_date:
                delta = record.end_date - record.start_date
                record.duration_months = int(delta.days / 30)
            else:
                record.duration_months = 0

    @api.depends('start_date', 'end_date', 'state')
    def _compute_is_active(self):
        """Check if lease is currently active"""
        today = fields.Date.today()
        for record in self:
            if record.state == 'active' and record.start_date and record.end_date:
                record.is_active = record.start_date <= today <= record.end_date
            else:
                record.is_active = False

    def action_create_maintenance_request(self):
        self.ensure_one()
        maintenance = self.env["real_estate.maintenance.request"].create({
            "property_id": self.property_id.id,
            "lease_id": self.id,
            "tenant_id": self.tenant_id.id,
            "scheduled_date": self.next_electric_recharge,
            "state": "new",
            "description": f"Maintenance request created from lease {self.name}",
        })
        return {
            "type": "ir.actions.act_window",
            "res_model": "real_estate.maintenance.request",
            "res_id": maintenance.id,
            "view_mode": "form",
        }

    # COMPUTE TOTAL COST OF RELATED MENTAINANCE REQUEST,
    # AND COMPUTE TOTAL COST OF EACH CATEGORY OF MAINTENANCE REQUEST
    total_cost = fields.Float(
        compute='_compute_total_cost', string='Total Cost', store=True)

    total_plumbing_cost = fields.Float(
        compute='_compute_costs_by_issue_type', string='Total Plumbing Cost', store=True)

    total_electrical_cost = fields.Float(
        compute='_compute_costs_by_issue_type', string='Total Electrical Cost', store=True)

    total_air_conditioning_cost = fields.Float(
        compute='_compute_costs_by_issue_type', string='Total Air Conditioning Cost', store=True)

    total_structural_cost = fields.Float(
        compute='_compute_costs_by_issue_type', string='Total Structural Cost', store=True)

    total_appliance_cost = fields.Float(
        compute='_compute_costs_by_issue_type', string='Total Appliance Cost', store=True)

    total_other_cost = fields.Float(
        compute='_compute_costs_by_issue_type', string='Total Other Cost', store=True)

    _ISSUE_COST_FIELDS = {
        'plumbing': 'total_plumbing_cost',
        'electrical': 'total_electrical_cost',
        'air_condition': 'total_air_conditioning_cost',
        'structural': 'total_structural_cost',
        'appliance': 'total_appliance_cost',
        'other': 'total_other_cost', }

    @api.depends('maintenance_request_ids.actual_cost', 'maintenance_request_ids.issue_type')
    def _compute_costs_by_issue_type(self):
        for lease in self:
            totals = {key: 0.0 for key in self._ISSUE_COST_FIELDS}
            for maintenance in lease.maintenance_request_ids:
                if maintenance.issue_type in totals:
                    totals[maintenance.issue_type] += maintenance.actual_cost or 0.0
            for issue_type, field in self._ISSUE_COST_FIELDS.items():
                lease[field] = totals[issue_type]

    # COMPUTE TOTAL COST OF ALL MAINTENANCE REQUESTS
    @api.depends('maintenance_request_ids.actual_cost')
    def _compute_total_cost(self):
        for lease in self:
            # 1
            lease.total_cost = sum(
                maintenance.actual_cost or 0.0 for maintenance in lease.maintenance_request_ids)

    # =============== Today practise ===============

    @api.depends("duration_months", "monthly_rent", "deposit_paid")
    def _compute_total_rent(self):
        for record in self:
            record.total_rent = (record.duration_months * record.monthly_rent) + (
                record.deposit_paid or 0.0
            )

    @api.depends("payment_ids.amount", "payment_ids.payment_method")
    def _compute_payment_method_amounts(self):
        for lease in self:
            totals = {field: 0.0 for field in self._PAYMENT_METHOD_FIELDS.values()}
            for payment in lease.payment_ids:
                field = self._PAYMENT_METHOD_FIELDS.get(payment.payment_method)
                if field:
                    totals[field] += payment.amount or 0.0
            for field, total in totals.items():
                lease[field] = total

    @api.depends("payment_ids.amount")
    def _compute_total_amount(self):
        for lease in self:
            lease.total_amount = sum(lease.payment_ids.mapped("amount"))

    # === Constraints ===
    # CHECK DATES, FINANCIALS, AND OVERLAPPING LEASES
    @api.constrains("start_date", "end_date")
    def _check_dates(self):
        for record in self:
            if record.start_date and record.end_date and record.end_date <= record.start_date:
                raise ValidationError(
                    _("The lease end date must be strictly after the start date!"))

    #  CHECK FINANCIALS
    @api.constrains("monthly_rent", "deposit_paid")
    def _check_financials(self):
        for record in self:
            if record.monthly_rent <= 0:
                raise ValidationError(
                    _("Monthly rent must be greater than 0!"))
            if record.deposit_paid < 0:
                raise ValidationError(_("Deposit paid cannot be negative!"))

    # CHECK OVERLAPPING LEASES
    @api.constrains("property_id", "start_date", "end_date", "state")
    def _check_overlapping_leases(self):
        for record in self:
            if (
                record.state == "active"
                and record.property_id
                and record.start_date
                and record.end_date
            ):
                overlapping = self.search([
                    ("id", "!=", record.id),
                    ("property_id", "=", record.property_id.id),
                    ("state", "=", "active"),
                    ("start_date", "<=", record.end_date),
                    ("end_date", ">=", record.start_date),
                ])
                if overlapping:
                    raise ValidationError(
                        _(
                            "Conflict: Property '%(prop)s' already has an active lease (%(lease)s) "
                            "overlapping with period %(start)s to %(end)s!",
                            prop=record.property_id.name,
                            lease=overlapping[0].name,
                            start=record.start_date,
                            end=record.end_date,
                        )
                    )

    # === Sequence and CRUD Overrides ===

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                seq = self.env["ir.sequence"].next_by_code("real_estate.lease")
                vals["name"] = seq or _("LEASE-NEW")
        leases = super().create(vals_list)
        leases.filtered(lambda lease: lease.state ==
                        "active")._sync_property_state()
        return leases

    def unlink(self):
        for record in self:
            if record.state == "active":
                raise UserError(
                    _("You cannot delete an active lease agreement! Please cancel it first."))
        return super().unlink()

    def copy(self, default=None):
        default = dict(default or {})
        default["name"] = _("New")
        default["state"] = "draft"
        return super().copy(default)

    # === Workflow Actions ===

    def _sync_property_state(self):
        """Keep the property lifecycle in sync with active lease records."""
        for lease in self:
            if not lease.property_id:
                continue
            lease.property_id._sync_state_from_active_leases()

    def write(self, vals):
        result = super().write(vals)
        if "state" in vals:
            self._sync_property_state()
        return result

    def action_confirm(self):
        for record in self:
            if record.state != "draft":
                raise UserError(_("Only draft leases can be confirmed."))
            if record.property_id.state not in ("draft", "available"):
                raise UserError(_("Only available properties can be leased."))
            if record.end_date <= record.start_date:
                raise UserError(
                    _("The lease end date must be after the start date."))

            overlapping = self.search([
                ("id", "!=", record.id),
                ("property_id", "=", record.property_id.id),
                ("state", "=", "active"),
                ("start_date", "<=", record.end_date),
                ("end_date", ">=", record.start_date),
            ], limit=1)
            if overlapping:
                raise UserError(_(
                    "Conflict: Property '%(prop)s' already has an active lease (%(lease)s) overlapping this period.",
                    prop=record.property_id.name,
                    lease=overlapping.name,
                ))

            record.write({"state": "active"})

    def action_expire(self):
        for record in self:
            record.write({"state": "expired"})

    def action_cancel(self):
        for record in self:
            record.write({"state": "cancelled"})

    def action_draft(self):
        for record in self:
            if record.state not in ("expired", "cancelled"):
                raise UserError(
                    _("Only expired or cancelled leases can be reset to draft."))
            record.write({"state": "draft"})

    def _cron_auto_expire_leases(self):
        """Scheduled action - expire active leases whose end date has passed."""
        today = fields.Date.today()
        expired_leases = self.search([
            ("end_date", "<", today),
            ("state", "=", "active"),
        ])
        for lease in expired_leases:
            lease.action_expire()

    @api.depends("maintenance_request_ids")
    def _compute_maintenance_count(self):
        for lease in self:
            lease.maintenance_count = len(lease.maintenance_request_ids)

    def open_related_maintenance_request(self):
        self.ensure_one()
        return {
            "name": _("Maintenance Requests"),
            "type": "ir.actions.act_window",
            "res_model": "real_estate.maintenance.request",
            "view_mode": "tree,form",
            "domain": [("lease_id", "=", self.id)],
            "context": {
                "default_property_id": self.property_id.id,
                "default_lease_id": self.id,
                "default_tenant_id": self.tenant_id.id,
            },
        }
