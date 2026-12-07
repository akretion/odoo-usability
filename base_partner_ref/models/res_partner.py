# Copyright 2017-2023 Akretion France (https://akretion.com/)
# @author: Alexis de Lattre <alexis.delattre@akretion.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    ref = fields.Char(copy=False)  # To avoid blocking duplicate

    _ref_unique = models.Constraint(
        "UNIQUE (ref)",
        "A partner already exists with this internal reference.",
    )

    # add 'ref' in depends
    @api.depends("ref")
    @api.depends_context("no_partner_ref")
    def _compute_display_name(self):
        super()._compute_display_name()

    @api.depends("ref", "parent_id.ref")
    def _compute_complete_name(self):
        super()._compute_complete_name()

    def _get_complete_name(self):
        """Copy of native method, adding partner's and parent's ref"""
        self.ensure_one()
        displayed_types = self._complete_name_displayed_types
        type_description = dict(self._fields["type"]._description_selection(self.env))
        name = self.name or ""

        # START modif of native method
        if (
            not self.env.context.get("no_partner_ref")
            and self.ref
            and (name or self.type not in displayed_types)
        ):
            name = f"[{self.ref}] {name}"
        # END modif of native method

        if self.parent_id:
            if not name and self.type in displayed_types:
                name = type_description[self.type]
            if not self.is_company and not self.env.context.get(
                "partner_display_name_hide_company"
            ):
                name = f"{self.commercial_company_name or self.sudo().parent_id.name}, {name}"
        return name.strip()
