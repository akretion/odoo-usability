# Copyright 2026 Akretion
# @author Guillaume MASSON <guillaume.masson@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

from odoo.addons.account_usability_akretion.hooks import (
    drop_menu_finance_translations,
)


@openupgrade.migrate()
def migrate(env, version):
    drop_menu_finance_translations(env)
