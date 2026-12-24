from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class Tenant(models.Model):
    _name = "real_estate.tenant"
    _description = "Real Estate Tenant"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    # _order = "name asc": sort by name in ascending order
    _order = "name asc"

    # Core identification
    name = fields.Char(string="Tenant Name", required=True, index=True, tracking=True)

    email = fields.Char(string="Email", required=True, index=True, tracking=True)

    phone = fields.Char(string="Phone Number", tracking=True)

    mobile = fields.Char(string="Mobile Number")

    city = fields.Char(string="City")

    date_joined = fields.Date(
        string="Date Joined", default=fields.Date.today, readonly=True
    )

    date_of_birth = fields.Date(string="Date of Birth")

    notes = fields.Text(string="Notes")

    active = fields.Boolean(string="Active", default=True)

    # CRM Source
    crm_id = fields.Many2one("crm.lead", string="Source Lead")

    # Relations & Stats
    user_id = fields.Many2one("res.users", string="Related User", index=True)

    lease_ids = fields.One2many("real_estate.lease", "tenant_id", string="Leases")

    lease_count = fields.Integer(string="Lease Count", compute="_compute_lease_count")

    age = fields.Integer(string="Age", compute="_compute_age")

    company_type = fields.Selection(
        [("individual", "Individual"), ("company", "Company")], default=False
    )

    # field created from api
    created_by_api = fields.Boolean(string="Created by API", default=False)

    @api.depends("lease_ids")
    def _compute_lease_count(self):
        for record in self:
            record.lease_count = len(record.lease_ids)

    def action_view_leases(self):
        self.ensure_one()
        return {
            "name": _("Leases for %s", self.name),
            "type": "ir.actions.act_window",
            "res_model": "real_estate.lease",
            "view_mode": "tree,form",
            "domain": [("tenant_id", "=", self.id)],
            "context": {"default_tenant_id": self.id},
        }

    # count age of tenant
    @api.depends("date_of_birth")
    def _compute_age(self):
        today = fields.Date.today()
        for record in self:
            if not record.date_of_birth:
                record.age = 0
                continue
            dob = record.date_of_birth
            birthday_not_yet_passed = (today.month, today.day) < (dob.month, dob.day)
            record.age = today.year - dob.year - (1 if birthday_not_yet_passed else 0)

    # CONSTRAIN TO ENSURE THAT THE TENANT'S AGE > 18
    @api.constrains("date_of_birth")
    def _check_age(self):
        for record in self:
            if record.date_of_birth and record.age < 18:
                raise ValidationError(
                    _(
                        "Tenant must be at least 18 years old. Current age: %s"
                        % record.age
                    )
                )

    # SQL CONTRAIN TO CHECK TENANT'S EMAIL IS UNIQUE
    _sql_constraints = [
        ("email_unique", "UNIQUE(email)", "Tenant email must be unique!"),
    ]

    # ACTION TO CREATE A PORTAL USER FOR THE TENANT
    def action_create_portal_user(self):
        self.ensure_one()
        if self.user_id:
            raise UserError(
                _(
                    "This tenant already has a portal user linked: %s",
                    self.user_id.login,
                )
            )

        portal_group = self.env.ref("base.group_portal")

        user = self.env["res.users"].search([("login", "=", self.email)], limit=1)

        if user:
            if not user.has_group("base.group_portal"):
                raise UserError(
                    _(
                        "A user with login %s already exists but is not a portal user.",
                        user.login,
                    )
                )
        else:
            user = self.env["res.users"].create(
                {
                    "name": self.name,
                    "login": self.email,
                    "email": self.email,
                    "groups_id": [(6, 0, [portal_group.id])],
                }
            )

        self.write({"user_id": user.id})
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Success"),
                "message": _("Portal user %s created successfully.", user.name),
                "type": "success",
                "sticky": False,
            },
        }
