# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import api, fields, models


class PropertyReportSummary(models.AbstractModel):
    _name = 'report.real_estate.report_property_summary'
    _description = 'Property Summary Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        """
        Override to add custom data to report context
        """
        properties = self.env['real_estate.property'].browse(docids)

        # Calculate occupancy rate for selected properties
        total_properties = len(properties)
        occupied = len(properties.filtered(lambda p: p.state == 'rented' or not p.available))
        occupancy_rate = (occupied / total_properties * 100) if total_properties > 0 else 0

        # Calculate overall portfolio occupancy rate across all properties
        all_properties = self.env['real_estate.property'].search([])
        total_portfolio = len(all_properties)
        occupied_portfolio = len(all_properties.filtered(lambda p: p.state == 'rented'))
        portfolio_occupancy_rate = (occupied_portfolio / total_portfolio * 100) if total_portfolio > 0 else 0

        # Get maintenance costs for last 6 months
        six_months_ago = fields.Date.today() - timedelta(days=180)
        maintenance_costs = {}
        maintenance_requests = {}

        for prop in properties:
            costs = prop.maintenance_ids.filtered(
                lambda m: (m.completion_date and m.completion_date >= six_months_ago)
                or (m.scheduled_date and m.scheduled_date >= six_months_ago)
                or (m.create_date and m.create_date.date() >= six_months_ago)
            )
            # If no recent ones, fallback to all maintenance requests of the property
            if not costs and prop.maintenance_ids:
                costs = prop.maintenance_ids

            maintenance_costs[prop.id] = sum(costs.mapped('actual_cost'))
            maintenance_requests[prop.id] = costs

        # Get payments for each property
        property_payments = {}
        total_payments_by_property = {}
        total_paid_by_property = {}
        total_pending_by_property = {}
        net_income_by_property = {}

        for prop in properties:
            # Match directly by property_id or via any associated lease
            lease_ids = prop.lease_ids.ids
            if lease_ids:
                domain = ['|', ('property_id', '=', prop.id), ('lease_id', 'in', lease_ids)]
            else:
                domain = [('property_id', '=', prop.id)]

            payments = self.env['lease.payment'].search(domain, order='due_date desc, id desc')
            property_payments[prop.id] = payments

            # All payments total
            total_payments_by_property[prop.id] = sum(payments.mapped('amount'))

            # Total collected / paid
            total_paid = sum(
                payments.filtered(lambda p: p.state in ('paid', 'reconciled')).mapped('amount')
            )
            total_paid_by_property[prop.id] = total_paid

            # Total pending / due
            total_pending_by_property[prop.id] = sum(
                payments.filtered(lambda p: p.state in ('draft', 'pending') or not p.state).mapped('amount')
            )

            # Net Income = Total collected - Maintenance costs
            m_cost = maintenance_costs.get(prop.id, 0.0)
            net_income_by_property[prop.id] = total_paid - m_cost

        return {
            'doc_ids': docids,
            'doc_model': 'real_estate.property',
            'docs': properties,
            'total_properties': total_properties,
            'occupied_count': occupied,
            'occupancy_rate': occupancy_rate,
            'portfolio_occupancy_rate': portfolio_occupancy_rate,
            'maintenance_costs': maintenance_costs,
            'maintenance_requests': maintenance_requests,
            'property_payments': property_payments,
            'total_payments_by_property': total_payments_by_property,
            'total_paid_by_property': total_paid_by_property,
            'total_pending_by_property': total_pending_by_property,
            'net_income_by_property': net_income_by_property,
            'report_date': fields.Datetime.now(),
        }


