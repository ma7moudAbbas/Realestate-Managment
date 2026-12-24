# -*- coding: utf-8 -*-
from odoo import api, fields, models


class MaintenanceReportSummary(models.AbstractModel):
    _name = 'report.real_estate.report_maintenance_summary'
    _description = 'Maintenance Request Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        """
        Override to add custom data to report context for Maintenance Requests
        """
        requests = self.env['real_estate.maintenance.request'].browse(docids)

        total_requests = len(requests)
        total_cost = sum(requests.mapped('actual_cost'))
        done_count = len(requests.filtered(lambda r: r.state == 'done'))
        in_progress_count = len(requests.filtered(lambda r: r.state == 'in_progress'))
        new_count = len(requests.filtered(lambda r: r.state == 'new'))
        urgent_count = len(requests.filtered(lambda r: r.urgency in ('high', 'emergency')))

        # Lifetime maintenance history and payments for each maintenance request's property
        prop_history = {}
        prop_total_costs = {}
        prop_collected = {}

        for req in requests:
            prop = req.property_id
            if prop and prop.id not in prop_history:
                # Other maintenance requests on this property
                other_requests = prop.maintenance_ids.filtered(lambda m: m.id != req.id)
                prop_history[prop.id] = other_requests
                prop_total_costs[prop.id] = sum(prop.maintenance_ids.mapped('actual_cost'))

                # Payments collected on this property
                lease_ids = prop.lease_ids.ids
                if lease_ids:
                    domain = ['|', ('property_id', '=', prop.id), ('lease_id', 'in', lease_ids)]
                else:
                    domain = [('property_id', '=', prop.id)]
                payments = self.env['lease.payment'].search(domain)
                prop_collected[prop.id] = sum(
                    payments.filtered(lambda p: p.state in ('paid', 'reconciled')).mapped('amount')
                )

        return {
            'doc_ids': docids,
            'doc_model': 'real_estate.maintenance.request',
            'docs': requests,
            'total_requests': total_requests,
            'total_cost': total_cost,
            'done_count': done_count,
            'in_progress_count': in_progress_count,
            'new_count': new_count,
            'urgent_count': urgent_count,
            'prop_history': prop_history,
            'prop_total_costs': prop_total_costs,
            'prop_collected': prop_collected,
            'report_date': fields.Datetime.now(),
        }
