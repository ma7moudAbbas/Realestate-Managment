from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class LeasePayment(models.Model):
    _name = 'lease.payment'

    _description = 'Lease Payment'

    _order = 'due_date desc, id desc'

    name = fields.Char(string='Payment Reference', required=True,
                       copy=False, readonly=True, default='New')
    lease_id = fields.Many2one(
        'real_estate.lease', string='Lease', required=True, ondelete='cascade')

    tenant_id = fields.Many2one(
        related='lease_id.tenant_id', string='Tenant', store=True)

    property_id = fields.Many2one(
        related='lease_id.property_id', string='Property', store=True)

    due_date = fields.Date(string='Due Date', required=True)
    amount = fields.Float(string='Amount Due', required=True)
    late_fee = fields.Float(string='Late Fee')
    late_fee_applied = fields.Boolean(string='Late Fee Applied', default=False)



    payment_date = fields.Date(string='Payment Date')
    payment_method = fields.Selection([
        ('cash', 'Cash'),
        ('check', 'Check'),
        ('bank_transfer', 'Bank Transfer'),
        ('credit_card', 'Credit Card'),
        ('other', 'Other')
    ], string='Payment Method')

    state = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('reconciled', 'Reconciled')
    ], default='draft', string='Status', required=True)

    notes = fields.Text(string='Notes')




    # ADDNG PAYMENT SEQUENCE CODES
    _PAYMENT_SEQUENCE_CODES = {
        'cash': 'lease.payment.cash',
        'check': 'lease.payment.check',
        'bank_transfer': 'lease.payment.bank_transfer',
        'credit_card': 'lease.payment.credit_card',
    }

    #DEFAULT SEQUENCE CODE FOR OTHER PAYMENT METHODS
    _DEFAULT_SEQUENCE_CODE = 'lease.payment.other'




    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                code = self._PAYMENT_SEQUENCE_CODES.get(vals.get('payment_method'), self._DEFAULT_SEQUENCE_CODE)
                vals['name'] = self.env['ir.sequence'].next_by_code(code) or 'PAY-NEW'
        return super().create(vals_list)

    # Mark payments as pending
    def action_mark_pending(self):
        for record in self:
            if record.state in ['draft', 'pending']:
                record.write({'state': 'pending'})

    # Mark payments as paid
    def action_mark_paid(self):
        for record in self:
            if record.state != 'reconciled':
                vals = {
                    'state': 'paid',
                    'payment_date': fields.Date.today(),
                }
                record.write(vals)

    # CRON JOB TO MOVE STATE TO PAID IF AMOUNT FILED ENTERD
    def _cron_update_payment_states(self):
        """Scheduled action - mark payments as paid as soon as they carry an amount"""
        payments = self.search([
            ('state', 'not in', ['paid', 'reconciled']),
            ('amount', '>', 0),
            ('payment_date', '!=', False)
        ])
        if payments:
            payments.write({'state': 'paid'})

    @api.constrains("amount", "late_fee", "due_date", "payment_date", "state")
    def _check_payment_data(self):
        for record in self:
            if record.amount < 0:
                raise ValidationError(_("Payment amount cannot be negative."))

            if record.late_fee < 0:
                raise ValidationError(_("Late fee cannot be negative."))

            if (
                record.due_date
                and record.payment_date
                and record.payment_date < record.due_date
            ):
                raise ValidationError(_("Payment date cannot be before the due date."))

            if record.state in ("paid", "reconciled") and not record.payment_date:
                raise ValidationError(_("Paid or reconciled payments must have a payment date."))
