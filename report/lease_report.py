# -*- coding: utf-8 -*-
from datetime import datetime

from odoo import api, fields, models


class LeaseReportSummary(models.AbstractModel):
    _name = 'report.real_estate.report_lease_summary'
    _description = 'Lease Agreement and Maintenance Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        """
        Override to add custom data to report context for Leases
        """
        leases = self.env['real_estate.lease'].browse(docids)

        lease_maintenances = {}
        lease_maintenance_costs = {}
        lease_payments = {}
        lease_paid_totals = {}
        lease_pending_totals = {}
        lease_net_yields = {}

        for lease in leases:
            # 1. Maintenance requests related to this lease
            # Include requests explicitly tagged with this lease, or requests on this property during the lease dates
            maintenances = lease.maintenance_request_ids
            if not maintenances and lease.property_id:
                domain = [
                    ('property_id', '=', lease.property_id.id),
                    ('create_date', '>=', fields.Datetime.to_string(datetime.combine(lease.start_date, datetime.min.time())) if lease.start_date else False),
                ]
                if lease.end_date:
                    domain.append(('create_date', '<=', fields.Datetime.to_string(datetime.combine(lease.end_date, datetime.max.time()))))
                maintenances = self.env['real_estate.maintenance.request'].search(domain, order='scheduled_date desc, id desc')

            lease_maintenances[lease.id] = maintenances

            total_m_cost = sum(maintenances.mapped('actual_cost'))

            lease_maintenance_costs[lease.id] = total_m_cost

            # 2. Payments related to this lease
            payments = lease.payment_ids.sorted(key=lambda p: (p.due_date or fields.Date.today()), reverse=True)
            if not payments:
                payments = self.env['lease.payment'].search([('lease_id', '=', lease.id)], order='due_date desc, id desc')

            lease_payments[lease.id] = payments
            paid_amount = sum(payments.filtered(lambda p: p.state in ('paid', 'reconciled')).mapped('amount'))
            pending_amount = sum(payments.filtered(lambda p: p.state in ('draft', 'pending') or not p.state).mapped('amount'))

            lease_paid_totals[lease.id] = paid_amount
            lease_pending_totals[lease.id] = pending_amount

            # 3. Net Financial Yield = Total Rent Collected - Maintenance Expenses
            lease_net_yields[lease.id] = paid_amount - total_m_cost

        return {
            'doc_ids': docids,
            'doc_model': 'real_estate.lease',
            'docs': leases,
            'lease_maintenances': lease_maintenances,
            'lease_maintenance_costs': lease_maintenance_costs,
            'lease_payments': lease_payments,
            'lease_paid_totals': lease_paid_totals,
            'lease_pending_totals': lease_pending_totals,
            'lease_net_yields': lease_net_yields,
            'report_date': fields.Datetime.now(),
        }
