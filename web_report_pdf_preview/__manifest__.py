# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "Web Report PDF Preview",
    "summary": "Preview PDF reports in a dialog instead of downloading them",
    "version": "17.0.1.0.0",
    "category": "Reporting",
    "website": "https://github.com/OCA/reporting-engine",
    "author": "Binhex, Odoo Community Association (OCA)",
    "license": "AGPL-3",
    "maintainers": ["edescalona"],
    "development_status": "Beta",
    "depends": ["web"],
    "data": ["views/ir_actions_report_views.xml"],
    "assets": {
        "web.assets_backend": [
            "web_report_pdf_preview/static/src/js/web_report_pdf_preview.esm.js",
            "web_report_pdf_preview/static/src/xml/web_report_pdf_preview.xml",
            "web_report_pdf_preview/static/src/scss/web_report_pdf_preview.scss",
        ],
        "web.qunit_suite_tests": [
            "web_report_pdf_preview/static/tests/web_report_pdf_preview_tests.esm.js",
        ],
    },
    "images": ["static/description/report_pdf_preview_dialog.png"],
    "installable": True,
}
