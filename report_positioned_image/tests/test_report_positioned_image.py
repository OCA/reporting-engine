# Copyright 2026 Quartile (https://www.quartile.co)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import base64
from io import BytesIO
from unittest.mock import patch

from markupsafe import Markup
from PIL import Image

from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import Form
from odoo.tools.binary import BinaryBytes

from odoo.addons.base.tests.common import BaseCommon


class TestReportPositionedImage(BaseCommon):
    # The tests create companies and reports
    _test_user_groups = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company_a = cls.env.ref("base.main_company")
        cls.company_b = cls.env["res.company"].create({"name": "Company B"})
        cls.report = cls.env["ir.actions.report"].create(
            {
                "name": "Test Report",
                "model": "res.partner",
                "report_type": "qweb-pdf",
                "report_name": "test_report",
            }
        )
        # Create a simple 1x1 transparent PNG for testing (base64-encoded)
        cls.test_image = BinaryBytes(
            base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhg"
                "GAWjR9awAAAABJRU5ErkJggg=="
            )
        )
        cls.image_a = cls.env["report.positioned.image"].create(
            {
                "name": "Company A Image",
                "image": cls.test_image,
                "pos_top": 10.0,
                "pos_left": 15.0,
                "width": 25.0,
                "height": 30.0,
                "first_page_only": False,
                "company_id": cls.company_a.id,
            }
        )
        cls.company_a.write(
            {"report_positioned_image_ids": [Command.set([cls.image_a.id])]}
        )
        cls.image_b = cls.env["report.positioned.image"].create(
            {
                "name": "Company B Image",
                "image": cls.test_image,
                "pos_top": 50.0,
                "pos_left": 60.0,
                "width": 70.0,
                "height": 80.0,
                "first_page_only": True,
                "company_id": cls.company_b.id,
            }
        )
        cls.company_b.write(
            {"report_positioned_image_ids": [Command.set([cls.image_b.id])]}
        )
        cls.global_image = cls.env["report.positioned.image"].create(
            {
                "name": "Global Image",
                "image": cls.test_image,
                "pos_top": 5.0,
                "pos_left": 5.0,
                "width": 10.0,
                "height": 10.0,
                "company_id": False,
            }
        )

    def test_company_images_respects_company_context(self):
        self.report.include_company_images = True
        configs = self.report.with_company(
            self.company_a
        )._get_positioned_image_configs()
        self.assertEqual(len(configs), 1)
        self.assertEqual(configs[0]["pos_top"], 10.0)
        self.assertEqual(configs[0]["pos_left"], 15.0)
        self.assertFalse(configs[0]["first_page_only"])
        configs = self.report.with_company(
            self.company_b
        )._get_positioned_image_configs()
        self.assertEqual(len(configs), 1)
        self.assertEqual(configs[0]["pos_top"], 50.0)
        self.assertEqual(configs[0]["pos_left"], 60.0)
        self.assertTrue(configs[0]["first_page_only"])

    def test_report_images_filter_by_company(self):
        self.report.write(
            {
                "include_company_images": False,
                "report_positioned_image_ids": [
                    Command.set([self.image_a.id, self.image_b.id])
                ],
            }
        )
        configs = self.report.with_company(
            self.company_a
        )._get_positioned_image_configs()
        self.assertEqual(len(configs), 1)
        self.assertEqual(configs[0]["pos_top"], 10.0)
        configs = self.report.with_company(
            self.company_b
        )._get_positioned_image_configs()
        self.assertEqual(len(configs), 1)
        self.assertEqual(configs[0]["pos_top"], 50.0)

    def test_combined_company_and_report_images(self):
        custom_image = self.env["report.positioned.image"].create(
            {
                "name": "Custom Report Image",
                "image": self.test_image,
                "pos_top": 100.0,
                "pos_left": 110.0,
                "width": 120.0,
                "height": 130.0,
                "first_page_only": False,
                "company_id": self.company_a.id,
            }
        )
        self.report.write(
            {
                "include_company_images": True,
                "report_positioned_image_ids": [Command.set([custom_image.id])],
            }
        )
        configs = self.report.with_company(
            self.company_a
        )._get_positioned_image_configs()
        self.assertEqual(len(configs), 2)
        self.assertEqual(configs[0]["pos_top"], 100.0)
        self.assertEqual(configs[1]["pos_top"], 10.0)

    def test_validation_negative_dimensions(self):
        with self.assertRaises(ValidationError):
            self.env["report.positioned.image"].create(
                {
                    "name": "Invalid Image",
                    "image": self.test_image,
                    "width": -10.0,
                    "company_id": self.company_a.id,
                }
            )
        with self.assertRaises(ValidationError):
            self.image_a.write({"height": -5.0})

    def test_build_image_html_positioning(self):
        images = [
            {
                "image": self.test_image,
                "pos_top": 5,
                "pos_left": 10,
                "width": 20,
                "height": 15,
            }
        ]
        html = self.report._build_image_html(images)
        html_str = str(html)
        self.assertIn("position: fixed", html_str)
        self.assertIn("top: 5mm", html_str)
        self.assertIn("left: 10mm", html_str)
        self.assertIn("width: 20mm", html_str)
        self.assertIn("height: 15mm", html_str)
        self.assertIn('<img src="data:image/', html_str)

    def test_build_image_html_with_first_page_class(self):
        images = [
            {
                "image": self.test_image,
                "pos_top": 5,
                "pos_left": 10,
                "width": 20,
                "height": 15,
                "first_page_only": True,
            }
        ]
        html = self.report._build_image_html(images)
        html_str = str(html)
        self.assertIn('class="first-page"', html_str)
        self.assertIn("position: fixed", html_str)
        self.assertIn("top: 5mm", html_str)

    def test_build_image_html_without_first_page_class(self):
        images = [
            {
                "image": self.test_image,
                "pos_top": 5,
                "pos_left": 10,
                "width": 20,
                "height": 15,
                "first_page_only": False,
            }
        ]
        html = self.report._build_image_html(images)
        html_str = str(html)
        self.assertNotIn("class=", html_str)
        self.assertIn("position: fixed", html_str)
        self.assertIn("top: 5mm", html_str)

    def test_inject_images_uses_first_page_class(self):
        images = [
            {
                "image": self.test_image,
                "pos_top": 5,
                "pos_left": 10,
                "width": 20,
                "height": 15,
                "first_page_only": True,
            }
        ]
        header = Markup("<html><body></body></html>")
        result = self.report._inject_images_into_header(header, images)
        result_str = str(result)
        # Should contain the first-page class
        self.assertIn('class="first-page"', result_str)

    def test_global_images_appear_for_all_companies(self):
        self.report.write(
            {
                "report_positioned_image_ids": [
                    Command.set([self.global_image.id, self.image_a.id])
                ]
            }
        )
        configs_a = self.report.with_company(
            self.company_a
        )._get_positioned_image_configs()
        self.assertEqual(len(configs_a), 2)
        # Company B sees: global only (not image_a)
        configs_b = self.report.with_company(
            self.company_b
        )._get_positioned_image_configs()
        self.assertEqual(len(configs_b), 1)

    def test_company_id_onchange_with_context(self):
        image = (
            self.env["report.positioned.image"]
            .with_context(default_company_id=self.company_a.id)
            .new(
                {
                    "name": "Test Image",
                    "image": self.test_image,
                    "width": 10.0,
                    "height": 10.0,
                    "company_id": self.company_a.id,
                }
            )
        )
        image.company_id = self.company_b
        result = image._onchange_company_id()
        self.assertIsNotNone(result)
        self.assertIn("warning", result)
        self.assertEqual(image.company_id, self.company_a)
        image.company_id = self.company_a
        result = image._onchange_company_id()
        self.assertIsNone(result)
        self.assertEqual(image.company_id, self.company_a)
        image.company_id = False
        result = image._onchange_company_id()
        self.assertIsNone(result)
        self.assertFalse(image.company_id)
        image_no_context = self.env["report.positioned.image"].new(
            {
                "name": "Free Image",
                "image": self.test_image,
                "width": 10.0,
                "height": 10.0,
                "company_id": self.company_b.id,
            }
        )
        result = image_no_context._onchange_company_id()
        self.assertIsNone(result)
        self.assertEqual(image_no_context.company_id, self.company_b)

    def test_images_are_added_to_the_pdf_header(self):
        self.report.report_positioned_image_ids = self.global_image
        html = '<html><main><div class="article">Body</div></main></html>'
        header = self.report._prepare_wkhtmltopdf_html(html)[2]
        self.assertIn("data:image/png;base64,", header)
        self.report.report_positioned_image_ids = False
        header = self.report._prepare_wkhtmltopdf_html(html)[2]
        self.assertNotIn("data:image/", header)

    def test_image_ratio_is_kept(self):
        stream = BytesIO()
        Image.new("RGB", (20, 10)).save(stream, "PNG")
        with Form(self.env["report.positioned.image"]) as form:
            form.name = "Wide Image"
            form.image = base64.b64encode(stream.getvalue()).decode()
            self.assertEqual((form.width, form.height), (50.0, 25.0))
            form.width = 80.0
            self.assertEqual(form.height, 40.0)
            form.height = 10.0
            self.assertEqual(form.width, 20.0)
            form.respect_image_ratio = False
            form.width = 30.0
            self.assertEqual(form.height, 10.0)

    def test_validation_position_and_width(self):
        for values in ({"pos_top": -1.0}, {"pos_left": -1.0}, {"width": 0.0}):
            with self.assertRaises(ValidationError):
                self.image_a.write(values)

    def test_onchange_without_a_readable_image(self):
        image = self.env["report.positioned.image"].new(
            {"name": "No picture", "width": 10.0, "height": 10.0}
        )
        image._onchange_image()
        image._onchange_width()
        image.image = BinaryBytes(b"not an image")
        image._onchange_image()
        image._onchange_width()
        image._onchange_height()
        image.with_context(from_height_onchange=True)._onchange_width()
        image.with_context(from_width_onchange=True)._onchange_height()
        self.assertEqual((image.width, image.height), (10.0, 10.0))

    def test_html_is_added_to_any_header(self):
        added = Markup("<div>image</div>")
        report = self.report
        self.assertEqual(
            report._insert_html_into_header(Markup("<body>text"), added),
            Markup("<body><div>image</div>text"),
        )
        self.assertEqual(
            report._insert_html_into_header(Markup("text"), added),
            Markup("text<div>image</div>"),
        )
        self.assertEqual(report._build_image_html([{"image": False}]), "")

    def test_nothing_is_added_without_the_report_layout(self):
        self.report.report_positioned_image_ids = self.global_image
        with patch.object(type(self.report), "_get_layout", return_value=None):
            self.assertEqual(self.report._prepare_wkhtmltopdf_html("<main/>"), {})

    def test_report_company_follows_the_record(self):
        partner = self.env["res.partner"].create(
            {"name": "Partner B", "company_id": self.company_b.id}
        )
        self.assertEqual(self.report._get_report_company(partner.ids), self.company_b)
        self.assertEqual(self.report._get_report_company([]), self.env.company)
        self.report.model = "res.lang"
        self.assertEqual(self.report._get_report_company([1]), self.env.company)

    def test_report_still_renders(self):
        content = self.env["ir.actions.report"]._render_qweb_pdf(
            "web.action_report_externalpreview", self.company_a.ids
        )[0]
        self.assertTrue(content)
