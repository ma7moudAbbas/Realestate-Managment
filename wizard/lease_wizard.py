from odoo import _, api, fields, models
from odoo.exceptions import UserError


class LeaseWizard(models.TransientModel):
    _name = "lease.wizard"

    _description = "Lease Wizard"

    name = fields.Char(
        string="Lease Reference",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
    )

    property_id = fields.Many2one(
        "real_estate.property",
        string="Property",
        required=True,
        ondelete="restrict",
        index=True,
    )

    tenant_id = fields.Many2one(
        "real_estate.tenant",
        string="Tenant",
        required=True,
        ondelete="restrict",
        index=True,
    )

    start_date = fields.Date(
        string="Start Date",
        required=True,
        default=fields.Date.today,
    )

    end_date = fields.Date(
        string="End Date",
        required=True,
    )

    duration_months = fields.Integer(
        string="Duration (Months)",
        compute="_compute_duration",
        store=True,
    )

    monthly_rent = fields.Float(
        string="Monthly Rent",
        required=True,
    )

    deposit_paid = fields.Float(
        string="Deposit Paid",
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
        copy=False,
    )

    user_id = fields.Many2one(
        "res.users",
        string="Responsible Agent",
        default=lambda self: self.env.user,
    )

    notes = fields.Text(string="Terms & Conditions")

    @api.depends("start_date", "end_date")
    def _compute_duration(self):
        for record in self:
            if record.start_date and record.end_date:
                record.duration_months = int((record.end_date - record.start_date).days / 30)
            else:
                record.duration_months = 0

    @api.depends("duration_months", "monthly_rent", "deposit_paid")
    def _compute_total_rent(self):
        for record in self:
            record.total_rent = (
                record.duration_months * record.monthly_rent
            ) + (record.deposit_paid or 0.0)

    # check if the property is available for lease
    # if trueif self.property_id.state != 'available': then the lease can be created, otherwise show a warning message
    # I will use button called action_submit_request

    def action_submit_request(self):
        """Check availability, create the lease, notify the agent"""
        self.ensure_one()

        # 1. Check availability
        if self.property_id.state != 'available':
            raise UserError(
                _("Property '%s' is not available.", self.property_id.name))

        # 2. Create the lease
        lease = self.env['real_estate.lease'].create({
            'name': self.name,
            'property_id': self.property_id.id,
            'tenant_id': self.tenant_id.id,
            'start_date': self.start_date,
            'end_date': self.end_date,
            'monthly_rent': self.monthly_rent,
            'deposit_paid': self.deposit_paid,
            'user_id': self.user_id.id,
            'notes': self.notes,
            'state': 'draft',
        })

        # Draft leases do not change the property lifecycle yet.
        # Property state becomes rented only through Lease.action_confirm().

        # 3. Notify the property manager (Agent)
        if self.property_id.agent_id:
            lease.activity_schedule(
                'mail.mail_activity_data_todo',
                user_id=self.property_id.agent_id.id,
                summary=_("New lease: %s", lease.name),
                note=_("Tenant: %s | Rent: %s",
                       self.tenant_id.name, self.monthly_rent),
            )

        # 4. Close wizard and show confirmation
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Lease Created"),
                'message': _("Lease %s was created successfully.", lease.name),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
