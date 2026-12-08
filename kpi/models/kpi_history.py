# Copyright 2012 - Now Savoir-faire Linux <https://www.savoirfairelinux.com/>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import fields, models


class KPIHistory(models.Model):
    """History of the KPI."""

    _name = "kpi.history"
    _description = "History of the KPI"
    _order = "date desc"

    name = fields.Char(
        size=150,
        required=True,
        # fields.Datetime.now() would be evaluated once at server start
        default=lambda r: fields.Datetime.now(),
    )
    kpi_id = fields.Many2one("kpi", "KPI", required=True)
    date = fields.Datetime(
        "Execution Date",
        required=True,
        readonly=True,
        default=lambda r: fields.Datetime.now(),
    )
    value = fields.Float(required=True, readonly=True)
    color = fields.Text(required=True, readonly=True, default="#FFFFFF")
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company)
