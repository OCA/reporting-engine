# Copyright 2019 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestReportSubstitute(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Demo data adds a rule on the same report, so start without any rule
        cls.env["ir.actions.report.substitution.rule"].search([]).unlink()
        cls.action_report = cls.env.ref("base.ir_module_reference_print")
        cls.res_ids = cls.env.ref("base.module_base").ids
        cls.env.company.external_report_layout_id = cls.env.ref(
            "web.external_layout_standard"
        ).id

        cls.substitution_report_test_view = cls.env["ir.ui.view"].create(
            {
                "name": "substitution_report_test",
                "key": "substitution_report_test",
                "type": "qweb",
                "arch": '<t t-name="report_substitute.substitution_report_test">'
                '   <div class="page">Substitution Report</div>'
                "</t>",
            }
        )
        cls.env["ir.model.data"].create(
            {
                "model": "ir.ui.view",
                "module": "report_substitute",
                "name": "substitution_report_test",
                "res_id": cls.substitution_report_test_view.id,
            }
        )

        cls.substitution_report_2_test_view = cls.env["ir.ui.view"].create(
            {
                "key": "substitution_report_2_test",
                "name": "substitution_report_2_test",
                "type": "qweb",
                "arch": '<t t-name="report_substitute.substitution_report_2_test">'
                '   <div class="page">Substitution Report 2</div>'
                "</t>",
            }
        )
        cls.env["ir.model.data"].create(
            {
                "model": "ir.ui.view",
                "module": "report_substitute",
                "name": "substitution_report_2_test",
                "res_id": cls.substitution_report_2_test_view.id,
            }
        )

        cls.substitution_report = cls.env["ir.actions.report"].create(
            {
                "name": "Substitution For Technical guide",
                "model": "ir.module.module",
                "report_type": "qweb-pdf",
                "report_name": "report_substitute.substitution_report_test",
                "binding_type": "report",
            }
        )
        cls.substitution_report_2 = cls.env["ir.actions.report"].create(
            {
                "name": "Substitution 2 For Technical guide",
                "model": "ir.module.module",
                "report_type": "qweb-pdf",
                "report_name": "report_substitute.substitution_report_2_test",
                "binding_type": "report",
            }
        )
        cls.substitution_rule = cls.env["ir.actions.report.substitution.rule"].create(
            {
                "action_report_id": cls.action_report.id,
                "substitution_action_report_id": cls.substitution_report.id,
            }
        )

    def test_substitution(self):
        res = str(
            self.action_report._render(
                self.action_report.report_name, res_ids=self.res_ids
            )[0]
        )
        self.assertIn('<div class="page">Substitution Report</div>', res)
        # remove the substation rule
        self.substitution_rule.unlink()
        res = str(
            self.action_report._render(
                self.action_report.report_name, res_ids=self.res_ids
            )[0]
        )
        self.assertNotIn('<div class="page">Substitution Report</div>', res)

    def test_recursive_substitution(self):
        res = str(
            self.action_report._render(
                self.action_report.report_name, res_ids=self.res_ids
            )[0]
        )
        self.assertNotIn('<div class="page">Substitution Report 2</div>', res)
        self.env["ir.actions.report.substitution.rule"].create(
            {
                "substitution_action_report_id": self.substitution_report_2.id,
                "action_report_id": self.substitution_report.id,
            }
        )
        res = str(
            self.action_report._render(
                self.action_report.report_name, res_ids=self.res_ids
            )[0]
        )
        self.assertIn('<div class="page">Substitution Report 2</div>', res)

    def test_substitution_with_domain(self):
        self.substitution_rule.write({"domain": "[('name', '=', 'base')]"})
        res = str(
            self.action_report._render(
                self.action_report.report_name, res_ids=self.res_ids
            )[0]
        )
        self.assertIn('<div class="page">Substitution Report</div>', res)
        self.substitution_rule.write({"domain": "[('name', '!=', 'base')]"})
        res = str(
            self.action_report._render(
                self.action_report.report_name, res_ids=self.res_ids
            )[0]
        )
        self.assertNotIn('<div class="page">Substitution Report</div>', res)

    def test_substitution_with_action_dict(self):
        substitution_report_action = self.env[
            "ir.actions.report"
        ].get_substitution_report_action(self.action_report.read()[0], self.res_ids)
        self.assertEqual(
            substitution_report_action["id"],
            self.substitution_rule.substitution_action_report_id.id,
        )

    def test_substitution_with_report_action(self):
        res = self.action_report.report_action(self.res_ids)
        self.assertEqual(
            res["report_name"],
            self.substitution_rule.substitution_action_report_id.report_name,
        )

    def test_substitution_infinite_loop(self):
        with self.assertRaises(ValidationError):
            self.env["ir.actions.report.substitution.rule"].create(
                {
                    "action_report_id": self.substitution_report.id,
                    "substitution_action_report_id": self.action_report.id,
                }
            )

    def test_substitution_with_report_action_recordset(self):
        record = self.env.ref("base.module_base")
        res = self.action_report.report_action(record)
        self.assertEqual(
            res["report_name"],
            self.substitution_rule.substitution_action_report_id.report_name,
        )

    def test_substitution_with_report_action_int(self):
        res = self.action_report.report_action(self.res_ids[0])
        self.assertEqual(
            res["report_name"],
            self.substitution_rule.substitution_action_report_id.report_name,
        )

    def test_get_action_report_substitution_rule_ids(self):
        self.assertEqual(
            self.action_report.get_action_report_substitution_rule_ids(),
            self.substitution_rule.ids,
        )

    def test_get_substitution_report_action_without_report_id(self):
        action = {
            "type": "ir.actions.report",
            "report_name": "base.report_irmodulereference",
        }
        result = self.env["ir.actions.report"].get_substitution_report_action(
            action, self.res_ids
        )
        self.assertEqual(result, action)

    def test_report_action_without_docids(self):
        action = self.action_report.report_action(False)
        self.assertEqual(action["report_name"], self.action_report.report_name)

    def test_get_substitution_report_returns_original_without_rules(self):
        report = self.substitution_report
        report.action_report_substitution_rule_ids.unlink()
        self.assertEqual(
            report.get_substitution_report(self.res_ids),
            report,
        )

    def test_message_post_with_source_view_only(self):
        partner = self.env.ref("base.partner_admin")
        view = self.env["ir.ui.view"].create(
            {
                "name": "report_substitute_test_log",
                "type": "qweb",
                "arch": '<t t-name="report_substitute.test_log">'
                "<div>Log body</div>"
                "</t>",
                "key": "report_substitute.test_log",
            }
        )
        messages = partner.message_post_with_source(view)
        self.assertTrue(messages)
        self.assertIn("Log body", messages.body)

    def test_message_post_with_source_template_without_reports(self):
        partner = self.env.ref("base.partner_admin")
        template = self.env["mail.template"].create(
            {
                "name": "Report substitute test template",
                "model_id": self.env["ir.model"]._get("res.partner").id,
                "body_html": "<p>Template body</p>",
            }
        )
        messages = partner.message_post_with_source(template)
        self.assertTrue(messages)

    def test_message_post_with_source_template_with_reports(self):
        partner = self.env.ref("base.partner_admin")
        self.env["ir.ui.view"].create(
            {
                "name": "partner_substitute_report_test",
                "type": "qweb",
                "arch": '<t t-name="report_substitute.partner_report_test">'
                '<div class="page">Partner Report</div>'
                "</t>",
                "key": "report_substitute.partner_report_test",
            }
        )
        self.env["ir.ui.view"].create(
            {
                "name": "partner_substitute_report_test_2",
                "type": "qweb",
                "arch": '<t t-name="report_substitute.partner_report_test_2">'
                '<div class="page">Partner Report 2</div>'
                "</t>",
                "key": "report_substitute.partner_report_test_2",
            }
        )
        partner_report = self.env["ir.actions.report"].create(
            {
                "name": "Partner substitution test",
                "model": "res.partner",
                "report_type": "qweb-pdf",
                "report_name": "report_substitute.partner_report_test",
            }
        )
        partner_substitute_report = self.env["ir.actions.report"].create(
            {
                "name": "Partner substitution test 2",
                "model": "res.partner",
                "report_type": "qweb-pdf",
                "report_name": "report_substitute.partner_report_test_2",
            }
        )
        self.env["ir.actions.report.substitution.rule"].create(
            {
                "action_report_id": partner_report.id,
                "substitution_action_report_id": partner_substitute_report.id,
            }
        )
        template = self.env["mail.template"].create(
            {
                "name": "Report substitute test template with report",
                "model_id": self.env["ir.model"]._get("res.partner").id,
                "body_html": "<p>Template with report</p>",
                "report_template_ids": [(6, 0, partner_report.ids)],
            }
        )
        messages = partner.message_post_with_source(template)
        self.assertTrue(messages)

    def test_render_qweb_pdf_substitution(self):
        res = self.env["ir.actions.report"]._render_qweb_pdf(
            self.action_report, res_ids=self.res_ids
        )[0]
        self.assertIn('<div class="page">Substitution Report</div>', str(res))
        self.substitution_rule.unlink()
        res = self.env["ir.actions.report"]._render_qweb_pdf(
            self.action_report, res_ids=self.res_ids
        )[0]
        self.assertNotIn('<div class="page">Substitution Report</div>', str(res))

    def test_rule_domain_not_matching(self):
        self.substitution_rule.domain = "[('name', '=', 'no-such-module')]"
        self.assertEqual(
            self.action_report.get_substitution_report(self.res_ids),
            self.action_report,
        )
