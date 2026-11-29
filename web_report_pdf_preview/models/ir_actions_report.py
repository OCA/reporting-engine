# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    pdf_preview = fields.Boolean(
        string="Preview PDF",
        help="Open the PDF in a dialog instead of downloading it.",
    )

    def _get_readable_fields(self):
        return super()._get_readable_fields() | {"pdf_preview"}

    def report_action(self, docids, data=None, config=True):
        action = super().report_action(docids, data=data, config=config)
        # Without a company document layout the admin gets the layout wizard
        # instead of the report: leave that action as it is.
        if action.get("type") == "ir.actions.report":
            action["pdf_preview"] = self.pdf_preview
        return action
