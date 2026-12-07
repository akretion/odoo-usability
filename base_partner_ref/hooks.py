# Copyright 2026 Akretion France (https://akretion.com/)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).


def post_init_hook(env):
    """Add the ref in stored complete_name of existing partners"""
    partners = (
        env["res.partner"]
        .with_context(active_test=False)
        .search([("ref", "!=", False)])
    )
    env.add_to_compute(partners._fields["complete_name"], partners)
    partners.flush_recordset(["complete_name"])
