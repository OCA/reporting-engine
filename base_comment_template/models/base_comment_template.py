# Copyright 2014 Guewen Baconnier (Camptocamp SA)
# Copyright 2013-2014 Nicolas Bessi (Camptocamp SA)
# Copyright 2020 NextERP Romania SRL
# Copyright 2021-2022 Tecnativa - Víctor Martínez
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, ValidationError


class BaseCommentTemplate(models.Model):
    """Comment templates printed on reports"""

    _name = "base.comment.template"
    _description = "Comments Template"
    _order = "sequence,id"

    active = fields.Boolean(default=True)
    position = fields.Selection(
        string="Position on document",
        selection=[("before_lines", "Top"), ("after_lines", "Bottom")],
        required=True,
        default="before_lines",
        help="This field allows to select the position of the comment on reports.",
    )
    name = fields.Char(
        translate=True,
        required=True,
        help="Name/description of this comment template",
    )
    text = fields.Html(
        string="Template",
        translate=True,
        required=True,
        sanitize=False,
        help="This is the text template that will be inserted into reports.",
    )
    company_id = fields.Many2one(
        comodel_name="res.company",
        ondelete="cascade",
        index=True,
        help="If set, the comment template will be available only for the selected "
        "company.",
    )
    global_template = fields.Boolean()
    partner_ids = fields.Many2many(
        comodel_name="res.partner",
        relation="base_comment_template_res_partner_rel",
        column1="base_comment_template_id",
        column2="res_partner_id",
        help="If set, the comment template will be available only for the selected "
        "partner.",
    )
    models = fields.Text(required=True)
    model_ids = fields.Many2many(
        comodel_name="ir.model",
        compute="_compute_model_ids",
        compute_sudo=True,
        string="IR Model",
        help="This comment template will be available on this models. "
        "You can see here only models allowed to set the coment template.",
        search="_search_model_ids",
    )
    domain = fields.Char(
        string="Filter Domain",
        required=True,
        default="[]",
        help="This comment template will be available only for objects "
        "that satisfy the condition",
    )
    sequence = fields.Integer(
        required=True, default=10, help="The smaller number = The higher priority"
    )
    engine = fields.Selection(
        selection=[
            ("inline_template", "Inline Template"),
            ("qweb", "QWeb"),
            ("qweb_view", "QWeb View"),
        ],
        required=True,
        default="inline_template",
        help="This field allows to select the engine to use for rendering the "
        "template.",
    )

    def _get_ir_model_items(self, models):
        return (
            self.env["ir.model"]
            .sudo()
            .search(
                [
                    ("is_comment_template", "=", True),
                    ("model", "!=", "comment.template"),
                    ("model", "in", models),
                ]
            )
        )

    @api.depends("models")
    def _compute_model_ids(self):
        im_model = self.env["ir.model"]
        for item in self:
            models = im_model.browse()
            if item.models:
                models = self._get_ir_model_items(item.models.split(","))
            item.model_ids = [Command.set(models.ids)]

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._check_text_rendering()
        return records

    def write(self, vals):
        res = super().write(vals)
        if "text" in vals or "engine" in vals:
            self._check_text_rendering()
        return res

    def _check_text_rendering(self):
        """Only template editors may save dynamic expressions: the text is
        rendered without restriction for every user printing a document.
        Not a constraint: constraints run as superuser."""
        renderer = self.env["mail.render.mixin"]
        if not renderer._is_restricted():
            return
        for item in self:
            model = (item.models or "res.partner").split(",")[0]
            if item.engine == "inline_template":
                unsafe = renderer._has_unsafe_expression_template_inline_template(
                    item.text, model
                )
            elif item.engine == "qweb":
                unsafe = renderer._has_unsafe_expression_template_qweb(item.text, model)
            else:
                # qweb_view renders a view, which only administrators edit.
                unsafe = False
            if unsafe:
                group = self.env.ref("mail.group_mail_template_editor")
                raise AccessError(
                    self.env._(
                        "Only members of %(group_name)s group are allowed to "
                        "write comment templates containing sensible placeholders",
                        group_name=group.name,
                    )
                )

    @api.constrains("models")
    def check_models(self):
        """Avoid non-existing or not allowed models (is_comment_template=True)"""
        for item in self.filtered("models"):
            models = item.models.split(",")
            res = self._get_ir_model_items(item.models.split(","))
            if not res or len(res) != len(models):
                raise ValidationError(
                    self.env._(
                        "Some model (%s) not found",
                        item.models,
                    )
                )

    @api.depends("position", "model_ids")
    def _compute_display_name(self):
        for rec in self:
            name = "{name} ({position})".format(
                name=rec.name,
                position=dict(self._fields["position"].selection).get(rec.position),
            )
            if self.env.context.get("comment_template_model_display"):
                name = "{name} ({models})".format(
                    name=name,
                    models=", ".join(rec.model_ids.mapped("name")),
                )
            rec.display_name = name

    def _search_model_ids(self, operator, value):
        # We cannot use model_ids.model in search() method to avoid access errors
        allowed_items = (
            self.sudo()
            .search([])
            .filtered(lambda x: value in x.model_ids.mapped("model"))
        )
        return [("id", "in", allowed_items.ids)]
