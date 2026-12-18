# Copyright 2015-2026 Akretion France (https://www.akretion.com/)
# @author: Alexis de Lattre <alexis.delattre@akretion.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, models
import logging

logger = logging.getLogger(__name__)


class IrMailServer(models.Model):
    _inherit = "ir.mail_server"

    @api.model
    def send_email(
            self, message, mail_server_id=None, smtp_server=None, smtp_port=None,
            smtp_user=None, smtp_password=None, smtp_encryption=None,
            smtp_ssl_certificate=None, smtp_ssl_private_key=None,
            smtp_debug=False, smtp_session=None):
        # _prepare_email_message() removes the Bcc header from the message
        # (recipients are still delivered via the SMTP envelope) and can change
        # the From header: keep them to log them.
        email_from = message["From"]
        email_bcc = message["Bcc"]
        # Let the native method do the whole connect/prepare/send. Preparing
        # the message here and passing it + the session to super() triggers a
        # SECOND _prepare_email_message() in the native method, which drops
        # the author display name added by the From encapsulation logic
        # (encapsulate_email) introduced in Odoo 18.
        res = super().send_email(
            message, mail_server_id=mail_server_id,
            smtp_server=smtp_server, smtp_port=smtp_port,
            smtp_user=smtp_user, smtp_password=smtp_password,
            smtp_encryption=smtp_encryption, smtp_ssl_certificate=smtp_ssl_certificate,
            smtp_ssl_private_key=smtp_ssl_private_key, smtp_debug=smtp_debug,
            smtp_session=smtp_session)

        message_from = message["From"] or '?'
        if email_from and message_from != email_from:
            message_from += f" (via {email_from})"

        if mail_server_id:
            mail_server = self.browse(mail_server_id)
            smtp_server_log = mail_server.display_name
        elif smtp_server:
            smtp_server_log = f"{smtp_server}:{smtp_port}"
        else:
            smtp_server_log = "(autoselected)"
        logger.info(
            f"Sending email from '{message_from}' to '{message['To']}' "
            f"Cc '{message['Cc']}' Bcc '{email_bcc}' "
            f"with subject '{message['Subject']}' via SMTP server "
            f"'{smtp_server_log}'."
        )
        return res

    def _find_mail_server(self, email_from, mail_servers=None):
        res = super()._find_mail_server(email_from, mail_servers=mail_servers)
        if res and len(res) == 2:
            mail_server, email_from = res
            if mail_server:
                mail_server_log = f"{mail_server.display_name}"
            else:
                mail_server_log = "(none)"
            logger.info(f"SMTP server '{mail_server_log}' auto-selected with email From '{email_from}'")
        return res
