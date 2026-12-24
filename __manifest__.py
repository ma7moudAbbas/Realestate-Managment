# -*- coding: utf-8 -*-
{
    "name": "Real Estate Management",
    "version": "17.0.1.0.0",
    "category": "Real Estate",
    "summary": "Property portfolio, leases, payments, maintenance, CRM, and portal management",
    "description": """
Real Estate Operations Management for Odoo 17
=============================================

Manage properties, tenants, lease agreements, rent payments, maintenance requests,
and prospective customers through CRM and portal workflows.

Highlights:

- Property lifecycle, Kanban/list/form views, and property images
- Lease overlap and date validation with automated property state sync
- Tenant portal access and CRM lead integration
- Maintenance scheduling, assignments, costs, and reports
- Payment tracking by method and rent-roll reporting
- Excel export and printable PDF summaries
- Public website listings with filters, pagination, and detail pages
- Versioned JSON REST API secured with Odoo API keys
    """,
    "author": "Mahmoud Abbas Mohamed",
    "website": "https://github.com/ma7moudAbbas",
    "license": "LGPL-3",
    "depends": ["base", "mail", "crm", "portal", "website"],
    "external_dependencies": {
        "python": ["xlsxwriter"],
    },
    "data": [
        "security/system_security.xml",
        "security/ir.model.access.csv",
        "data/ir_sequence_data.xml",
        "data/website_data.xml",
        "wizard/maintenance.xml",
        "wizard/lease_wizard.xml",
        "wizard/tenant_wizard.xml",
        "wizard/maintenance_report_wizard.xml",
        "wizard/rent_roll_wizard_views.xml",
        "report/report.xml",
        "views/property_views.xml",
        "views/tenant.xml",
        "views/lease.xml",
        "views/maintenance_request_views.xml",
        "views/crm_lead.xml",
        "views/payment_views.xml",
        "views/portal_templates_leases.xml",
        "views/portal_templates_maintenance.xml",
        "views/portal_templates_property.xml",
        "views/menus.xml",
        "views/website_template_views.xml",
        "views/mail_template_data.xml",
        "views/res_partner_views.xml",
        "views/mail_maintenance_template.xml",
        "report/property_report_template.xml",
        "report/lease_report_template.xml",
        "report/maintenance_report_template.xml",
        "report/maintenance_report.xml",
    ],
    "demo": [
        "demo/demo.xml",
    ],
    "application": True,
    "installable": True,
}
