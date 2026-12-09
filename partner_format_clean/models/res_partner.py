# Copyright 2026 Akretion France (https://www.akretion.com)
# @author Arnaud Layec
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).


from collections import defaultdict

from odoo import api, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    # -------------------------------------------------
    # ORM overrides
    # -------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get("skip_format_clean"):
            vals_list = [vals | self._format_clean_vals(vals) for vals in vals_list]
        return super().create(vals_list)

    def write(self, vals):
        if (
            self.env.context.get("skip_format_clean")
            or not self
            or not set(vals)
            & (
                set(self._get_format_cleaners(None))
                | set(self._phone_get_number_fields())
            )
        ):
            return super().write(vals)
        groups = defaultdict(self.browse)  # Perf optim: group the super().write()
        for partner in self:
            key = partner._get_is_company_and_country(vals)
            groups[key] |= partner
        for key, partners in groups.items():
            super(ResPartner, partners).write(vals | self._format_clean_vals(vals, key))
        return True

    @api.model
    def _get_inverse_name(self, name, is_company=False):
        """
        Override module `partner_firstname`:
        this cleans 'firstname' and 'lastname' when only 'name' is given
        (e.g. many2one quick create).
        """
        parts = super()._get_inverse_name(name, is_company=is_company)
        formatters = self._get_format_cleaners(is_company)
        return {
            fname: (self._apply_format_clean(fname, value, formatters))
            for fname, value in parts.items()
        }

    # -------------------------------------------------
    # Business logics
    # -------------------------------------------------
    @api.model
    def _get_format_cleaners(self, is_company):
        """Hook for extension"""
        return {
            "firstname": str.title,  # 'jean-PIERRE  marie' -> 'Jean-Pierre Marie'
            "lastname": (None if is_company else str.upper),
            "street": None,
            "street2": None,
            "city": str.upper,
            "zip": str.upper,
            "email": str.lower,
        }

    @api.model
    def _base_format_cleaner(self, value):
        """Always applied. Hook for extension"""
        return " ".join(value.split()) if value else value

    @api.model
    def _apply_format_clean(self, fname, value, formatters):
        if not value:
            return value
        value = formatters[fname](value) if formatters.get(fname) else value
        return self._base_format_cleaner(value)

    @api.model
    def _format_clean_vals(self, vals, key=None):
        """Return clean-formatted vals"""
        is_company, country = key or self._get_is_company_and_country(vals)
        formatters = self._get_format_cleaners(is_company)
        phone_fnames = self._phone_get_number_fields()
        clean_vals = {}
        for fname, value in vals.items():
            if not (value := vals.get(fname)) or not isinstance(value, str):
                continue
            clean_value = None
            if fname in phone_fnames:
                clean_value = self._phone_format(  # from module 'phone_validation'
                    number=value, country=country, force_format="INTERNATIONAL"
                )
            else:
                clean_value = self._apply_format_clean(fname, value, formatters)
            if clean_value and clean_value != value:
                clean_vals[fname] = clean_value
        return clean_vals

    @api.model
    def _get_is_company_and_country(self, vals):
        """
        Get 'is_company' and 'country':
        - from vals (modified)
        - else from `self` (if not modified)
        """
        if "is_company" in vals:
            is_company = bool(vals["is_company"])
        elif "company_type" in vals:
            is_company = bool(vals["company_type"] == "company")
        else:
            is_company = self.is_company

        country_id = vals.get("country_id")
        country = (
            self.env["res.country"].browse(country_id)
            if country_id
            else self.country_id
        )

        return (is_company, country)
