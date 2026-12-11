# Copyright 2022 Akretion (https://www.akretion.com).
# @author Sébastien BEAU <sebastien.beau@akretion.com>
# @author Guillaume MASSON <guillaume.masson@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).


def drop_menu_finance_translations(env):
    menu = env.ref("account.menu_finance")
    menu.flush_recordset(["name"])
    env.cr.execute(
        "UPDATE ir_ui_menu SET name = jsonb_build_object('en_US', name->'en_US') "
        "WHERE id = %s",
        [menu.id],
    )
    menu.invalidate_recordset(["name"])


def post_init_hook(env):
    drop_menu_finance_translations(env)
    env["ir.module.module"].search(
        [("name", "=", "account_usability_akretion")]
    )._update_translations()
