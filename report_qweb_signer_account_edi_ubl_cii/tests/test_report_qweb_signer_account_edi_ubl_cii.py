# Copyright 2026 Moduon Team S.L. <info@moduon.team>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
import base64
import io
import re
from types import SimpleNamespace
from unittest.mock import patch

from odoo import Command
from odoo.tests import tagged
from odoo.tools import file_open
from odoo.tools.pdf import OdooPdfFileReader

from odoo.addons.account.tests.common import AccountTestInvoicingHttpCommon

BYTE_RANGE = re.compile(rb"/ByteRange\s*\[\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\]")


@tagged("post_install", "-at_install")
class TestReportQwebSignerAccountEdiUblCii(AccountTestInvoicingHttpCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with file_open("report_qweb_signer/static/certificate/test.p12", "rb") as f:
            content = base64.b64encode(f.read())
        cls.certificate = cls.env["certificate.certificate"].create(
            {
                "name": "Test certificate",
                "content": content,
                "pkcs12_password": "admin",
                "company_id": cls.env.company.id,
            }
        )
        cls.report = cls.env.ref("account.account_invoices")
        cls.invoice = cls.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": cls.partner_a.id,
                "invoice_line_ids": [
                    Command.create(
                        {"name": "Test", "price_unit": 100, "tax_ids": False}
                    )
                ],
            }
        )
        cls.invoice.action_post()

    def _send_invoice(self):
        # account_edi_ubl_cii skips embedding the Factur-X XML while testing
        with patch(
            "odoo.addons.account_edi_ubl_cii.models.account_move_send.tools",
            SimpleNamespace(config={"test_enable": False}),
        ):
            self.env["account.move.send"].with_context(
                force_report_rendering=True
            )._generate_and_send_invoices(self.invoice, sending_methods=["manual"])
        return self.invoice.invoice_pdf_report_id.raw

    def _assert_facturx(self, pdf):
        reader = OdooPdfFileReader(io.BytesIO(pdf), strict=False)
        self.assertIn("factur-x.xml", [name for name, _ in reader.getAttachments()])

    def test_signature_covers_facturx(self):
        self.report.certificate_id = self.certificate
        pdf = self._send_invoice()
        self._assert_facturx(pdf)
        byte_ranges = BYTE_RANGE.findall(pdf)
        self.assertEqual(len(byte_ranges), 1)
        start, _length, offset, length = map(int, byte_ranges[0])
        self.assertEqual(start, 0)
        self.assertEqual(offset + length, len(pdf))

    def test_no_certificate(self):
        pdf = self._send_invoice()
        self._assert_facturx(pdf)
        self.assertNotIn(b"/ByteRange", pdf)
