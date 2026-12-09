# Copyright 2015-2022 Akretion (http://www.akretion.com)
# @author Alexis de Lattre <alexis.delattre@akretion.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).


from odoo import _, fields, models, Command
from odoo.tools import float_compare
from odoo.tools.misc import clean_context, formatLang

# Key of the initial components, by production id, in cr.precommit.data
COMPONENTS_TRACKING_KEY = 'mrp_usability.components'

# Fields whose change makes mrp recompute the components of a draft order
# (see mrp.production._compute_move_raw_ids)
RAW_MOVES_TRIGGERS = {'bom_id', 'product_id', 'product_qty', 'product_uom_id'}


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    product_id = fields.Many2one(tracking=True)
    lot_producing_id = fields.Many2one(tracking=True)
    location_src_id = fields.Many2one(tracking=True)
    location_dest_id = fields.Many2one(tracking=True)
    bom_id = fields.Many2one(tracking=True)

    def write(self, vals):
        if 'move_raw_ids' in vals:
            self._track_components_prepare()
        elif RAW_MOVES_TRIGGERS.intersection(vals):
            # Only a draft order has its components recomputed. The other
            # states are left out on purpose: the production itself writes
            # them (e.g. the quantity of a backorder split), and these moves
            # are not a change of the components.
            self.filtered(lambda p: p.state == 'draft')._track_components_prepare()
        return super().write(vals)

    def _update_raw_moves(self, factor):
        # The "Change Quantity To Produce" wizard writes the components
        # directly, before it writes the new quantity on the order.
        self._track_components_prepare()
        return super()._update_raw_moves(factor)

    def _track_components_get_values(self):
        """Return the components of the order as
        {move id: (product id, quantity, unit of measure id)}."""
        self.ensure_one()
        return {
            move.id: (move.product_id.id, move.product_uom_qty, move.product_uom.id)
            for move in self.move_raw_ids
            if move.state != 'cancel'
        }

    def _track_components_prepare(self):
        """Keep the components of the orders as they were before their first
        change in the current transaction, and register the hook that logs
        the changes before the commit (same mechanism as mail tracking)."""
        if self.env.context.get('tracking_disable') or self.env.context.get('mail_notrack'):
            return
        productions = self.filtered('id')
        if not productions:
            return
        self.env.cr.precommit.add(productions._track_components_finalize)
        initial_values = self.env.cr.precommit.data.setdefault(COMPONENTS_TRACKING_KEY, {})
        for production in productions:
            if production.id not in initial_values:
                initial_values[production.id] = production._track_components_get_values()

    def _track_components_finalize(self):
        initial_values = self.env.cr.precommit.data.pop(COMPONENTS_TRACKING_KEY, {})
        if not initial_values:
            return
        # Drop the default_* keys of the context, as mail tracking does: the
        # notes must not get the defaults of the record being written.
        env = self.env(context=clean_context(self.env.context))
        productions = env['mrp.production'].browse(list(initial_values)).exists().sudo()
        for production in productions:
            changes = production._track_components_get_changes(initial_values[production.id])
            if changes:
                production._message_log_with_view(
                    'mrp_usability.track_production_components',
                    values={'lines': [
                        production._track_components_get_description(change)
                        for change in changes
                    ]},
                )
        # Called after the main flush, just before the commit: flush again
        # the messages created here.
        self.env.flush_all()

    def _track_components_get_changes(self, initial_values):
        """Compare the components of the order with ``initial_values``
        (see ``_track_components_get_values``) and return the changes as a
        list of dicts (see ``_track_components_prepare_change``)."""
        self.ensure_one()
        current_values = self._track_components_get_values()
        pairs = [
            (values, current_values[move_id])
            for move_id, values in initial_values.items()
            if move_id in current_values
        ]
        removed = [
            values for move_id, values in initial_values.items()
            if move_id not in current_values
        ]
        added = [
            values for move_id, values in current_values.items()
            if move_id not in initial_values
        ]
        # A component deleted and created again for the same product is the
        # same component: the components of a draft order are all deleted and
        # created again when its bill of materials changes.
        for old in list(removed):
            new = next((values for values in added if values[0] == old[0]), None)
            if new:
                removed.remove(old)
                added.remove(new)
                pairs.append((old, new))
        uom_model = self.env['uom.uom']
        changes = [self._track_components_prepare_change('removed', old=old) for old in removed]
        for old, new in pairs:
            if old[0] != new[0]:
                mode = 'replaced'
            elif old[2] != new[2] or float_compare(
                    old[1], new[1], precision_rounding=uom_model.browse(old[2]).rounding):
                mode = 'updated'
            else:
                continue
            changes.append(self._track_components_prepare_change(mode, old=old, new=new))
        changes += [self._track_components_prepare_change('new', new=new) for new in added]
        return changes

    def _track_components_prepare_change(self, mode, old=None, new=None):
        """Return a change of the components: ``mode`` is one of new,
        removed, replaced or updated, ``old`` and ``new`` are the values of
        the component before and after the change (see
        ``_track_components_get_values``)."""
        change = {'mode': mode}
        for prefix, values in (('old_', old), ('', new)):
            if values:
                product_id, qty, uom_id = values
                change.update({
                    prefix + 'product': self.env['product.product'].browse(product_id),
                    prefix + 'qty': qty,
                    prefix + 'uom': self.env['uom.uom'].browse(uom_id),
                })
        return change

    def _track_components_get_description(self, change):
        """Return the line of the note that describes ``change``."""

        def format_qty(qty, uom):
            qty = formatLang(self.env, qty, dp='Product Unit of Measure')
            return f'{qty} {uom.name}'

        mode = change['mode']
        if mode == 'new':
            return _(
                '%(product)s: new component (%(qty)s)',
                product=change['product'].display_name,
                qty=format_qty(change['qty'], change['uom']),
            )
        old_qty = format_qty(change['old_qty'], change['old_uom'])
        if mode == 'removed':
            return _(
                '%(product)s: removed component (%(qty)s)',
                product=change['old_product'].display_name,
                qty=old_qty,
            )
        new_qty = format_qty(change['qty'], change['uom'])
        if mode == 'replaced':
            return _(
                '%(old_product)s → %(product)s: replaced component '
                '(%(old_qty)s → %(qty)s)',
                old_product=change['old_product'].display_name,
                product=change['product'].display_name,
                old_qty=old_qty,
                qty=new_qty,
            )
        return _(
            '%(product)s: quantity %(old_qty)s → %(qty)s',
            product=change['product'].display_name,
            old_qty=old_qty,
            qty=new_qty,
        )

    # Target: allow to modify location_dest_id until the button 'Mark as done' is pushed
    # I didn't find a better implementation... feel free to improve if you find one
    def _compute_move_finished_ids(self):
        for prod in self:
            if prod.state not in ('draft', 'done') and prod.location_dest_id:
                vals = {'location_dest_id': prod.location_dest_id.id}
                prod.move_finished_ids = [
                    Command.update(m.id, vals) for m in prod.move_finished_ids
                    if m.state != 'done'
                    ]
        super()._compute_move_finished_ids()

    # Method used by the report, inherited in this module
    # @api.model
    # def get_stock_move_sold_out_report(self, move):
    #    lines = move.active_move_line_ids
    #    qty_in_lots = sum([x.product_uom_qty for x in lines])
    #    diff = round(move.product_qty - qty_in_lots, 3)
    #    if diff == 0.0:
    #        return ""
    #    return diff
