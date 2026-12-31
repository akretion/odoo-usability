# Copyright 2026 Akretion
# @author Guillaume MASSON <guillaume.masson@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from psycopg2.extras import Json

from odoo.tests import TransactionCase, tagged

from odoo.addons.account_usability_akretion.hooks import post_init_hook


@tagged("post_install", "-at_install")
class TestMenuFinanceTranslation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("fr_FR")
        cls.menu = cls.env.ref("account.menu_finance")

    def test_post_init_hook_replaces_translation_loaded_before_install(self):
        self.env.cr.execute(
            "UPDATE ir_ui_menu SET name = %s WHERE id = %s",
            [
                Json({"en_US": "Accounting", "fr_FR": "Facturation"}),
                self.menu.id,
            ],
        )
        self.menu.invalidate_recordset(["name"])

        post_init_hook(self.env)

        self.assertEqual(self.menu.with_context(lang="en_US").name, "Accounting")
        self.assertEqual(self.menu.with_context(lang="fr_FR").name, "Comptabilité")
