# create tenant wizard in crm module
from odoo import fields, models


class TenantWizard(models.TransientModel):
    _name = "tenant.wizard"

    _description = "Tenant Wizard"

    name = fields.Char(
        string="Tenant Name",
        required=True,
    )

    email = fields.Char(
        string="Email",
        required=True,
    )

    phone = fields.Char(
        string="Phone",
        required=True,
    )

    mobile = fields.Char(
        string="Mobile",
        required=True,
    )

    crm_id = fields.Many2one("crm.lead", string="Source Lead")

    def action_submit_request(self):
        """Check availability, create the tenant, notify the agent"""
        self.ensure_one()

        # 1. Create the tenant
        tenant = (
            self.env["real_estate.tenant"]
            .sudo()
            .create(
                {
                    "name": self.name,
                    "email": self.email,
                    "phone": self.phone,
                    "mobile": self.mobile,
                    "crm_id": self.crm_id.id,
                }
            )
        )

        # # 2. Notify the property manager (Agent)
        # if self.user_id:
        #     tenant.activity_schedule(
        #         'mail.mail_activity_data_todo',
        #         user_id=self.user_id.id,
        #         summary=_("New tenant: %s", tenant.name),
        #         note=_("Tenant %s was created successfully.", tenant.name),
        #     )

        # 3. Close wizard and show confirmation
        # return {
        #     'type': 'ir.actions.client',
        #     'tag': 'display_notification',
        #     'params': {
        #         'title': _("Tenant Created"),
        #         'message': _("Tenant %s was created successfully.", tenant.name),
        #         'type': 'success',
        #         'sticky': False,
        #         'next': {'type': 'ir.actions.act_window_close'},
        #     },
        # }

        # 4. Opening a Created Record
        return {
            "type": "ir.actions.act_window",
            "res_model": "real_estate.tenant",
            "res_id": tenant.id,
            "views": [(False, "form")],
            "target": "current",
        }
