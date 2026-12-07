# Copyright 2014 Guewen Baconnier (Camptocamp SA)
# Copyright 2013-2014 Nicolas Bessi (Camptocamp SA)
# Copyright 2020 NextERP Romania SRL
# Copyright 2021-2022 Tecnativa - Víctor Martínez
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
import markupsafe

from odoo import Command, api, fields, models
from odoo.fields import Domain
from odoo.tools.safe_eval import safe_eval

from odoo.addons.mail.models.mail_render_mixin import BYPASS_RESTRICTED_RENDERING


class CommentTemplate(models.AbstractModel):
    _name = "comment.template"
    _description = (
        "base.comment.template to put header and footer "
        "in reports based on created comment templates"
    )
    # This field allows to set any given field that determines the source partner for
    # the comment templates downstream.
    # E.g.: other models where the partner field is called customer_id.
    _comment_template_partner_field_name = "partner_id"

    comment_template_ids = fields.Many2many(
        compute="_compute_comment_template_ids",
        compute_sudo=True,
        comodel_name="base.comment.template",
        domain=lambda self: self.env["base.comment.template"]._search_model_ids(
            "in", self._name
        ),
        store=True,
        readonly=False,
    )

    @api.depends(_comment_template_partner_field_name)
    def _compute_comment_template_ids(self):
        template_model = self.env["base.comment.template"]
        template_domain = template_model._search_model_ids("in", self._name)
        for record in self:
            partner = record[self._comment_template_partner_field_name]
            record.comment_template_ids = [(5,)]
            templates = template_model.search(
                Domain.AND(
                    [
                        [
                            "|",
                            ("id", "in", partner.base_comment_template_ids.ids),
                            ("global_template", "=", True),
                        ],
                        template_domain,
                    ]
                )
            )
            for template in templates:
                domain = safe_eval(template.domain)
                if not domain or record.filtered_domain(domain):
                    record.comment_template_ids = [Command.link(template.id)]

    def render_comment(self, comment, engine=False, add_context=None, options=None):
        self.ensure_one()
        renderer = self.env["mail.render.mixin"]
        if (
            isinstance(comment, models.BaseModel)
            and comment._name == "base.comment.template"
        ):
            # The text of a comment template can only hold dynamic expressions
            # saved by a template editor (see base.comment.template), so any
            # user printing the document may render it, like a mail template
            # sent from a composer.
            renderer = renderer.with_context(
                bypass_restricted_rendering=BYPASS_RESTRICTED_RENDERING
            )
        comment_texts = renderer._render_template(
            template_src=comment.text,
            model=self._name,
            res_ids=[self.id],
            engine=engine or comment.engine,
            add_context=add_context,
            options=options,
        )
        return markupsafe.Markup(comment_texts[self.id]) or ""
