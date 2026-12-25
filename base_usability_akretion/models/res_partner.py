# Copyright 2015-2024 Akretion France (https://www.akretion.com/)
# @author: Alexis de Lattre <alexis.delattre@akretion.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import models, fields, api
from odoo.exceptions import ValidationError

PARTNER_MAX_DEPTH_PARAM = 'base_usability_akretion.partner_max_depth'


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # tracking=True is handled in the 'mail' module, and base_usability
    # doesn't depend on 'mail', so adding tracking on res.partner fields
    # has been moved to mail_usability
    ref = fields.Char(copy=False)
    # For reports
    name_title = fields.Char(
        compute='_compute_name_title', string='Name with Title')

    @api.depends('name', 'title')
    def _compute_name_title(self):
        for partner in self:
            name_title = partner.name
            if partner.title and not partner.is_company:
                partner_lg = partner
                # If prefer to read the lang of the partner than the lang
                # of the context. That way, an English man will be displayed
                # with his title in English whatever the environment
                if partner.lang:
                    partner_lg = partner.with_context(lang=partner.lang)
                title = partner_lg.title.shortcut or partner_lg.title.name
                name_title = ' '.join([title, name_title])
            partner.name_title = name_title

    @api.model
    def _get_partner_max_depth(self):
        """Number of levels allowed in the partner tree: 2 (default) or 3.

        Set the system parameter base_usability_akretion.partner_max_depth
        to 3 to allow, for one legal entity, a company, its establishments
        (companies directly under it) and their contacts. Any other value
        means 2.
        """
        value = self.env['ir.config_parameter'].sudo().get_param(
            PARTNER_MAX_DEPTH_PARAM, '2')
        return 3 if str(value).strip() == '3' else 2

    @api.constrains('parent_id', 'is_company')
    def _check_parent_child_partner(self):
        max_depth = self._get_partner_max_depth()
        # Moving a partner or changing its type also moves its descendants:
        # check them too, archived ones and those the user cannot see included.
        partners = self.sudo().with_context(active_test=False).search(
            [('id', 'child_of', self.ids)]) | self.sudo()
        for partner in partners:
            parent = partner.parent_id
            if not parent:
                continue
            if max_depth == 2:
                if parent.parent_id:
                    raise ValidationError(self.env._(
                        "Partner '%(partner)s' has a parent partner '%(parent_partner)s' "
                        "which itself has a parent partner '%(parent_parent_partner)s'. "
                        "This is not allowed.",
                        partner=partner.name,
                        parent_partner=parent.name,
                        parent_parent_partner=parent.parent_id.name))
                if partner.is_company:
                    raise ValidationError(self.env._(
                        "Partner '%(partner)s' has a parent partner '%(parent_partner)s', "
                        "so it must be configured as an Individual (configuration as "
                        "Company is only for parent partners).",
                        partner=partner.name,
                        parent_partner=parent.name,
                        ))
                continue
            # 3 levels: company > establishment (company) or contact > contact
            if parent.parent_id.parent_id:
                raise ValidationError(self.env._(
                    "Partner '%(partner)s' would be on a fourth level, under "
                    "'%(parent_partner)s', '%(parent_parent_partner)s' and "
                    "'%(top_partner)s'. Partners are limited to 3 levels "
                    "(system parameter %(parameter)s).",
                    partner=partner.name,
                    parent_partner=parent.name,
                    parent_parent_partner=parent.parent_id.name,
                    top_partner=parent.parent_id.parent_id.name,
                    parameter=PARTNER_MAX_DEPTH_PARAM))
            if partner.is_company and (parent.parent_id or not parent.is_company):
                raise ValidationError(self.env._(
                    "Partner '%(partner)s' is configured as a Company under "
                    "'%(parent_partner)s'. A company can only be placed directly "
                    "under a company which has no parent partner (an establishment "
                    "under its company); otherwise, it must be configured as an "
                    "Individual.",
                    partner=partner.name,
                    parent_partner=parent.name,
                    ))

    def _display_address(self, without_company=False):
        '''Remove empty lines'''
        res = super()._display_address(without_company=without_company)
        while "\n\n" in res:
            res = res.replace('\n\n', '\n')
        return res

    # for reports
    def _display_full_address(
            self,
            details=['company', 'name', 'address', 'phone', 'mobile', 'email'],
            icon=True):
        self.ensure_one()
        # To make the icons work with py3o with PDF export, on the py3o server:
        # 1) sudo apt-get install fonts-symbola
        # 2) start libreoffice in xvfb (don't use --headless) (To confirm)
        if self.is_company:
            company = self.name
            name = False
            name_no_title = False
            title = False
            title_short = False
        else:
            company = self.parent_id and self.parent_id.is_company and\
                self.parent_id.name or False
            name = self.name_title
            name_no_title = self.name
            title = self.title.name
            title_short = self.title.shortcut
        options = {
            'name': {
                'value': name,
                },
            'company': {
                'value': company,
                },
            'title': {
                'value': title,
                },
            'title_short': {
                'value': title_short,
                },
            'name_no_title': {
                'value': name_no_title,
                },
            'phone': {
                'value': self.phone,
                # http://www.fileformat.info/info/unicode/char/1f4de/index.htm
                'icon': '\U0001F4DE',
                'label': self.env._('Tel:'),
                },
            'mobile': {
                'value': self.mobile,
                # http://www.fileformat.info/info/unicode/char/1f4f1/index.htm
                'icon': '\U0001F4F1',
                'label': self.env._('Mobile:'),
                },
            'email': {
                'value': self.email,
                # http://www.fileformat.info/info/unicode/char/2709/index.htm
                'icon': '\u2709',
                'label': self.env._('E-mail:'),
                },
            'website': {
                'value': self.website,
                # http://www.fileformat.info/info/unicode/char/1f310/index.htm
                'icon': '\U0001f310',
                'label': self.env._('Website:'),
                },
            'address': {
                'value': self._display_address(without_company=True),
                },
            'vat': {
                'value': self.commercial_partner_id.vat,
                'label': self.env._('VAT Number:'),
                },
            'commercial_ref': {
                'value': self.commercial_partner_id.ref,
                'label': self.env._('Customer Number:'),
                },
            'ref': {
                'value': self.ref,
                'label': self.env._('Customer Number:'),
                },
            # Same with 'supplier_' prefix, to change the label
            'supplier_commercial_ref': {
                'value': self.commercial_partner_id.ref,
                'label': self.env._('Supplier Number:'),
                },
            'supplier_ref': {
                'value': self.ref,
                'label': self.env._('Supplier Number:'),
                },
            }
        if hasattr(self, 'siren'):
            options['siren'] = {
                'value': self.siren,
                'label': self.env._("SIREN:"),
                }
        if hasattr(self, 'siret'):
            if hasattr(self, 'siren'):  # l10n_fr_siret is installed
                siret = self.siren and self.nic and self.siret or False
            else:
                siret = self.siret
            options['siret'] = {
                'value': siret,
                'label': self.env._("SIRET:"),
                }
        res = []
        for detail in details:
            if options.get(detail) and options[detail]['value']:
                entry = options[detail]
                prefix = icon and entry.get('icon') or entry.get('label')
                if prefix:
                    res.append('%s %s' % (prefix, entry['value']))
                else:
                    res.append('%s' % entry['value'])
        res = '\n'.join(res)
        return res
