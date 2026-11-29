# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from lxml import etree

from odoo.tests import new_test_user, tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestIrActionsReport(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Internal users get read access to reports from mail, which this
        # module does not depend on: grant the same access mail does.
        cls.env["ir.model.access"].create(
            {
                "name": "ir.actions.report read for internal users",
                "model_id": cls.env.ref("base.model_ir_actions_report").id,
                "group_id": cls.env.ref("base.group_user").id,
                "perm_read": True,
            }
        )
        cls.user = new_test_user(cls.env, login="pdf_preview_user")
        report_vals = {
            "model": "res.partner",
            "report_type": "qweb-pdf",
            "report_name": "base.report_irmodulereference",
        }
        cls.preview_report = cls.env["ir.actions.report"].create(
            dict(report_vals, name="Preview Report", pdf_preview=True)
        )
        cls.download_report = cls.env["ir.actions.report"].create(
            dict(report_vals, name="Download Report")
        )

    def test_field_defaults_to_false(self):
        self.assertFalse(self.download_report.pdf_preview)

    def test_form_shows_field_for_pdf_only(self):
        arch = self.env["ir.actions.report"].get_view(
            self.env.ref("base.act_report_xml_view").id, "form"
        )["arch"]
        field = etree.fromstring(arch).xpath("//field[@name='pdf_preview']")[0]
        self.assertEqual(field.get("invisible"), "report_type != 'qweb-pdf'")
        self.assertEqual(field.getprevious().get("name"), "paperformat_id")

    def test_report_action_carries_pdf_preview(self):
        action = self.preview_report.with_user(self.user).report_action(self.partner)
        self.assertEqual(action["type"], "ir.actions.report")
        self.assertIs(action["pdf_preview"], True)
        action = self.download_report.with_user(self.user).report_action(self.partner)
        self.assertIs(action["pdf_preview"], False)

    def test_readable_fields_include_pdf_preview(self):
        self.assertIn(
            "pdf_preview", self.env["ir.actions.report"]._get_readable_fields()
        )

    def test_layout_wizard_action_untouched(self):
        self.env.company.external_report_layout_id = False
        admin = self.env.ref("base.user_admin")
        action = self.preview_report.with_user(admin).report_action(self.partner)
        self.assertEqual(action["type"], "ir.actions.act_window")
        self.assertNotIn("pdf_preview", action)
