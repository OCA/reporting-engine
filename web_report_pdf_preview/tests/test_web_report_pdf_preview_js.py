# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestWebReportPdfPreviewJs(HttpCase):
    def test_js_unit_tests(self):
        self.browser_js(
            "/web/tests?filter=web_report_pdf_preview",
            "",
            login="admin",
            timeout=1800,
        )
