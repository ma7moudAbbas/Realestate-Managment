# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class Property(models.Model):
    _name = "real_estate.property"
    _description = "Real Estate Property"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    # Core identification
    name = fields.Char(string="Property Name", required=True,
                       index=True, tracking=True)
    description = fields.Text(string="Description")
    postcode = fields.Char(string="Postcode")
    date_availability = fields.Date(
        string="Available From",
        default=fields.Date.today,
        copy=False,
    )
    active = fields.Boolean(string="Active", default=True)

    # Financial
    price = fields.Float(string="Monthly Rent / Price",
                         required=True, tracking=True)
    deposit = fields.Float(string="Deposit", tracking=True)

    lease_id = fields.One2many(
        'real_estate.lease', 'property_id', string='Lease')

    # Property Specifications
    property_type = fields.Selection(
        [
            ("apartment", "Apartment"),
            ("house", "House"),
            ("villa", "Villa"),
            ("commercial", "Commercial"),
            ("other", "Other"),
        ],
        string="Property Type",
        required=True,
        default="apartment",
        tracking=True,
    )
    bedrooms = fields.Integer(string="Bedrooms", default=2)
    bathrooms = fields.Integer(string="Bathrooms", default=1)
    living_area = fields.Integer(string="Living Area (sqm)")
    facades = fields.Integer(string="Facades")
    garage = fields.Boolean(string="Garage")
    garden = fields.Boolean(string="Garden")
    garden_area = fields.Integer(string="Garden Area (sqm)")
    garden_orientation = fields.Selection(
        [
            ("north", "North"),
            ("south", "South"),
            ("east", "East"),
            ("west", "West"),
        ],
        string="Garden Orientation",
    )
    total_area = fields.Integer(
        string="Total Area (sqm)",
        compute="_compute_total_area",
        store=True,
    )

    # Lifecycle State
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("available", "Available"),
            ("rented", "Rented"),
            ("sold", "Sold"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        required=True,
        copy=False,
        default="draft",
        tracking=True,
    )
    available = fields.Boolean(
        string="Available",
        compute="_compute_available",
    )

    # Relations
    agent_id = fields.Many2one(
        "res.users",
        string="Sales Person / Agent",
        default=lambda self: self.env.user,
        tracking=True,
    )

    lease_ids = fields.One2many(
        "real_estate.lease",
        "property_id",
        string="Leases",
    )

    external_id = fields.Text(string="External ID")

    lease_count = fields.Integer(
        string="Lease Count",
        compute="_compute_lease_count",
    )
    maintenance_ids = fields.One2many(
        "real_estate.maintenance.request",
        "property_id",
        string="Maintenance Requests",
    )
    maintenance_count = fields.Integer(
        string="Maintenance Count",
        compute="_compute_maintenance_count",
    )

    image = fields.Image(string="Property Image",
                         max_width=1920, max_height=1080)

    # === Computations & Onchanges ===

    @api.depends("state")
    def _compute_available(self):
        for record in self:
            record.available = (record.state == "available")

    @api.depends("living_area", "garden", "garden_area")
    def _compute_total_area(self):
        for record in self:
            record.total_area = record.living_area + \
                (record.garden_area if record.garden else 0)

    @api.depends("lease_ids")
    def _compute_lease_count(self):
        for record in self:
            record.lease_count = len(record.lease_ids)

    @api.depends("maintenance_ids")
    def _compute_maintenance_count(self):
        for record in self:
            record.maintenance_count = len(record.maintenance_ids)

    @api.onchange("garden")
    def _onchange_garden(self):
        if self.garden:
            self.garden_area = 10
            self.garden_orientation = "north"
        else:
            self.garden_area = 0
            self.garden_orientation = False

    @api.onchange("price")
    def _onchange_price(self):
        if self.price:
            self.deposit = self.price * 0.10

    @api.onchange("price")
    def _check_price(self):
        if self.price < 0:
            return {
                'warning': {'title': 'warning', 'message': 'negative value', 'type': 'notification'}
            }

    # === Constraints ===

    @api.constrains("bedrooms", "living_area", "garden_area", "deposit")
    def _check_positive_dimensions(self):
        for record in self:
            if record.bedrooms < 0:
                raise ValidationError(_("Bedrooms cannot be negative!"))
            if record.living_area < 0 or record.garden_area < 0:
                raise ValidationError(
                    _("Area measurements cannot be negative!"))
            if record.deposit < 0:
                raise ValidationError(_("Deposit cannot be negative!"))

    # === Synchronization Methods ===

    def _sync_state_from_active_leases(self):
        """Synchronize lifecycle state with active lease records."""
        for record in self:
            active_lease = record.lease_ids.filtered(
                lambda lease: lease.state == "active")
            if active_lease:
                if record.state not in ("sold", "cancelled"):
                    record.state = "rented"
            elif record.state == "rented":
                record.state = "available"

    # === Action Methods ===

    def action_set_available(self):
        for record in self:
            if record.lease_ids.filtered(lambda lease: lease.state == "active"):
                raise UserError(
                    _("A property with active leases cannot be set as available."))
            if record.state == "cancelled":
                raise UserError(
                    _("Cancelled properties cannot be marked as available directly. Reset to draft first."))
            record.state = "available"

    def action_set_rented(self):
        for record in self:
            if not record.lease_ids.filtered(lambda lease: lease.state == "active"):
                raise UserError(
                    _("Only a property with an active lease can be marked as rented."))
            record.state = "rented"

    def action_set_sold(self):
        for record in self:
            if record.lease_ids.filtered(lambda lease: lease.state == "active"):
                raise UserError(
                    _("Cannot sell a property with active leases."))
            record.state = "sold"

    def action_set_cancelled(self):
        for record in self:
            if record.lease_ids.filtered(lambda lease: lease.state == "active"):
                raise UserError(
                    _("Cannot cancel a property with active leases."))
            if record.state == "sold":
                raise UserError(
                    _("Cannot cancel a property that is already sold!"))
            record.state = "cancelled"

    def action_reset_draft(self):
        for record in self:
            record.state = "draft"

    # === Smart Button Actions ===

    def action_view_leases(self):
        self.ensure_one()
        return {
            "name": _("Leases for %s", self.name),
            "type": "ir.actions.act_window",
            "res_model": "real_estate.lease",
            "view_mode": "tree,form",
            "domain": [("property_id", "=", self.id)],
            "context": {"default_property_id": self.id},
        }

    def action_view_maintenances(self):
        self.ensure_one()
        return {
            "name": _("Maintenance Requests for %s", self.name),
            "type": "ir.actions.act_window",
            "res_model": "real_estate.maintenance.request",
            "view_mode": "tree,form",
            "domain": [("property_id", "=", self.id)],
            "context": {"default_property_id": self.id},
        }

    # === CRUD Overrides ===

    def unlink(self):
        for record in self:
            if record.state in ("rented", "sold"):
                raise UserError(
                    _("You cannot delete a property that is currently %s!", record.state)
                )
        return super().unlink()

    def action_print_property_summary(self):
        self.ensure_one()
        return self.env.ref('real_estate.action_report_property_summary').report_action(self)

    def action_export_excel(self):
        return {
            'type': 'ir.actions.act_url',
            'url': f'/real_estate/property/excel_export/{self.id}',
            'target': 'self',
        }
