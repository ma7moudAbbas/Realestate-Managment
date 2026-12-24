import base64
import io
from datetime import date, datetime

import xlsxwriter
from odoo import fields, models


class MaintenanceReportWizard(models.TransientModel):
    _name = 'maintenance.report.wizard'
    _description = 'Maintenance Report Wizard'

    date_from = fields.Date(string='Start Date')
    date_to = fields.Date(string='End Date')
    property_type = fields.Selection(
        selection=lambda self: self.env['real_estate.property']._fields['property_type'].selection,
        string='Property Type')
    urgency = fields.Selection([
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('emergency', 'Emergency'),
    ], string='Urgency')
    issue_type = fields.Selection([
        ('plumbing', 'Plumbing'),
        ('electrical', 'Electrical'),
        ('air_condition', 'Air Condition'),
        ('structural', 'Structural / Carpentry'),
        ('appliance', 'Appliance'),
        ('other', 'Other'),
    ], string='Issue Type')

    excel_file = fields.Binary(string='Excel File', readonly=True)
    excel_filename = fields.Char(string='Excel Filename', readonly=True)

    def action_maintenance_report_wizard(self):
        self.ensure_one()

        # ---------- Domain ----------
        domain = []
        if self.date_from:
            domain.append(('scheduled_date', '>=', self.date_from))
        if self.date_to:
            domain.append(('scheduled_date', '<=', self.date_to))
        if self.property_type:
            domain.append(('property_id.property_type', '=', self.property_type))
        if self.urgency:
            domain.append(('urgency', '=', self.urgency))
        if self.issue_type:
            domain.append(('issue_type', '=', self.issue_type))

        Req = self.env['real_estate.maintenance.request']
        requests = Req.search(domain)

        # ---------- Labels ----------
        ptype_labels = dict(self.env['real_estate.property']._fields['property_type'].selection)
        issue_labels = dict(Req._fields['issue_type'].selection)
        urgency_labels = dict(Req._fields['urgency'].selection)
        state_labels = dict(Req._fields['state'].selection)

        # ---------- Workbook / Formats ----------
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        title_format = workbook.add_format({
            'bold': True, 'font_size': 14, 'align': 'center', 'valign': 'vcenter',
            'bg_color': '#4472C4', 'font_color': 'white'})
        header_format = workbook.add_format({
            'bold': True, 'bg_color': '#D9E1F2', 'border': 1,
            'align': 'center', 'valign': 'vcenter', 'text_wrap': True})
        category_format = workbook.add_format({
            'bold': True, 'bg_color': '#FFC000', 'border': 1, 'font_size': 11})
        data_format = workbook.add_format({'border': 1})
        currency_format = workbook.add_format({'num_format': '$#,##0.00', 'border': 1})
        date_format = workbook.add_format({'num_format': 'yyyy-mm-dd', 'border': 1})
        total_format = workbook.add_format({
            'bold': True, 'bg_color': '#E2EFDA', 'num_format': '$#,##0.00', 'border': 1})
        grand_total_format = workbook.add_format({
            'bold': True, 'font_size': 12, 'bg_color': '#70AD47', 'font_color': 'white',
            'num_format': '$#,##0.00', 'border': 2})
        stats_header = workbook.add_format({
            'bold': True, 'font_size': 11, 'bg_color': '#D9E1F2'})
        label_format = workbook.add_format({'bold': True, 'border': 1})

        worksheet = workbook.add_worksheet('Maintenance Report')
        for col, width in enumerate([18, 25, 22, 22, 14, 16, 14, 14]):
            worksheet.set_column(col, col, width)

        # ---------- Title ----------
        row = 0
        period = f'{self.date_from or "..."} to {self.date_to or "..."}'
        worksheet.merge_range(row, 0, row, 7, f'Maintenance Report ({period})', title_format)
        worksheet.set_row(row, 25)
        row += 2

        # ---------- Headers ----------
        headers = ['Request No', 'Property', 'Tenant', 'Issue Type',
                   'Urgency', 'Scheduled Date', 'Status', 'Cost']
        for col, header in enumerate(headers):
            worksheet.write(row, col, header, header_format)
        worksheet.set_row(row, 30)
        row += 1

        # ---------- Group by property type ----------
        groups = {}
        for req in requests:
            key = req.property_id.property_type or False
            groups[key] = groups.get(key, Req) | req

        grand_total = 0.0

        for ptype, reqs in sorted(groups.items(), key=lambda x: str(x[0])):
            type_label = ptype_labels.get(ptype, 'Undefined')
            worksheet.merge_range(row, 0, row, 7, type_label.upper(), category_format)
            row += 1

            for req in reqs.sorted(key=lambda r: (r.property_id.name or '', r.scheduled_date or date.min)):
                worksheet.write(row, 0, req.name or '', data_format)
                worksheet.write(row, 1, req.property_id.name or '', data_format)
                worksheet.write(row, 2, req.tenant_id.name or '', data_format)
                worksheet.write(row, 3, issue_labels.get(req.issue_type, ''), data_format)
                worksheet.write(row, 4, urgency_labels.get(req.urgency, ''), data_format)
                if req.scheduled_date:
                    worksheet.write_datetime(
                        row, 5, datetime.combine(req.scheduled_date, datetime.min.time()), date_format)
                else:
                    worksheet.write(row, 5, '', data_format)
                worksheet.write(row, 6, state_labels.get(req.state, ''), data_format)
                worksheet.write(row, 7, req.actual_cost or 0.0, currency_format)
                row += 1

            subtotal = sum(reqs.mapped('actual_cost'))
            worksheet.merge_range(row, 0, row, 6, f'{type_label} Subtotal (Cost):', total_format)
            worksheet.write(row, 7, subtotal, total_format)
            row += 1
            grand_total += subtotal

        # ---------- Grand total ----------
        row += 1
        worksheet.merge_range(row, 0, row, 6, 'GRAND TOTAL (Cost):', grand_total_format)
        worksheet.write(row, 7, grand_total, grand_total_format)

        # ---------- Summary statistics ----------
        row += 3
        worksheet.write(row, 0, 'SUMMARY STATISTICS', stats_header)
        row += 1

        total_requests = len(requests)
        worksheet.write(row, 0, 'Total Requests:', label_format)
        worksheet.write(row, 1, total_requests, data_format)
        row += 1

        for key, label in urgency_labels.items():
            worksheet.write(row, 0, f'{label} Urgency:', label_format)
            worksheet.write(row, 1, len(requests.filtered(lambda r: r.urgency == key)), data_format)
            row += 1

        for key, label in state_labels.items():
            worksheet.write(row, 0, f'Status - {label}:', label_format)
            worksheet.write(row, 1, len(requests.filtered(lambda r: r.state == key)), data_format)
            row += 1

        worksheet.write(row, 0, 'Average Cost:', label_format)
        worksheet.write(row, 1, (grand_total / total_requests) if total_requests else 0.0, currency_format)

        workbook.close()

        # ---------- Save & return ----------
        output.seek(0)
        self.excel_file = base64.b64encode(output.read())
        self.excel_filename = (
            f'Maintenance_Report_{self.date_from or "all"}_{self.date_to or "all"}.xlsx')

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'maintenance.report.wizard',
            'view_mode': 'form',
            'res_id': self.id,
            'views': [(False, 'form')],
            'target': 'new',
        }
