# Copyright 2026 Moduon Team S.L. <info@moduon.team>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from odoo import models


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    def _should_be_signed(self, res_ids):
        # The invoice sending flow signs the PDF later on, once the Factur-X XML
        # is embedded. Signing it now would be invalidated by that change.
        if self.env.context.get("report_qweb_signer_postpone"):
            return []
        return super()._should_be_signed(res_ids)
