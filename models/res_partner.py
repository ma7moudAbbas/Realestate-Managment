
from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    specialization = fields.Selection([
        ('residential', 'Residential'),
        ('commercial', 'Commercial'),
    ], string='Specialization')
