# Copyright 2026 Moduon Team S.L. <info@moduon.team>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from odoo import api, models

from odoo.addons.report_qweb_signer.models.signature import PdfSigner


class AccountMoveSend(models.AbstractModel):
    _inherit = "account.move.send"

    @api.model
    def _prepare_invoice_pdf_report(self, invoices_data):
        # Keep the certificate of the invoices to sign and render them unsigned
        for invoice, invoice_data in invoices_data.items():
            report = invoice_data["pdf_report"].with_company(invoice.company_id)
            if report.with_context(pre_render_qweb_pdf=True)._should_be_signed(
                invoice.ids
            ):
                invoice_data["report_qweb_signer_certificate"] = report.certificate_id
        return super(
            AccountMoveSend, self.with_context(report_qweb_signer_postpone=True)
        )._prepare_invoice_pdf_report(invoices_data)

    @api.model
    def _hook_invoice_document_after_pdf_report_render(self, invoice, invoice_data):
        # Sign once account_edi_ubl_cii has embedded the Factur-X XML
        res = super()._hook_invoice_document_after_pdf_report_render(
            invoice, invoice_data
        )
        certificate = invoice_data.get("report_qweb_signer_certificate")
        pdf_values = invoice_data.get("pdf_attachment_values")
        if certificate and pdf_values:
            pdf_values["raw"] = PdfSigner(pdf_values["raw"], certificate).sign_pdf()
        return res
