# Copyright 2026 Akretion (https://www.akretion.com).
# @author Renato Lima <renato.lima@akretion.com.br>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import Form
from odoo.tests.common import TransactionCase


class TestMrpProductionTracking(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        product_model = cls.env["product.product"]
        cls.product = product_model.create(
            {"name": "Finished Product", "type": "product", "tracking": "lot"}
        )
        cls.component_1 = product_model.create(
            {"name": "Component 01", "type": "product"}
        )
        cls.component_2 = product_model.create(
            {"name": "Component 02", "type": "product"}
        )
        cls.component_3 = product_model.create(
            {"name": "Component 03", "type": "product"}
        )
        cls.bom = cls._create_bom([(cls.component_1, 2.0), (cls.component_2, 5.0)])
        cls.bom_2 = cls._create_bom([(cls.component_1, 2.0), (cls.component_3, 1.0)])

    @classmethod
    def _create_bom(cls, lines):
        return cls.env["mrp.bom"].create(
            {
                "product_tmpl_id": cls.product.product_tmpl_id.id,
                "product_qty": 1.0,
                "bom_line_ids": [
                    (0, 0, {"product_id": product.id, "product_qty": qty})
                    for product, qty in lines
                ],
            }
        )

    def _create_production(self, bom=None, product_qty=1.0):
        production_form = Form(self.env["mrp.production"])
        production_form.product_id = self.product
        production_form.bom_id = bom or self.bom
        production_form.product_qty = product_qty
        production = production_form.save()
        self._flush_tracking()
        return production

    def _flush_tracking(self):
        """Run the precommit hooks, as a commit would do."""
        self.env.flush_all()
        self.env.cr.flush()

    def _new_notes(self, production, before):
        self._flush_tracking()
        return (production.message_ids - before).filtered(
            lambda m: "The components have changed." in (m.body or "")
        )

    @staticmethod
    def _text(notes):
        """Body of the notes, with the whitespace of the template collapsed."""
        return " ".join(" ".join(notes.mapped("body")).split())

    def _component_line(self, production_form, product):
        for index in range(len(production_form.move_raw_ids)):
            with production_form.move_raw_ids.edit(index) as line:
                if line.product_id == product:
                    return index
        raise AssertionError("Component %s not found" % product.display_name)

    def test_01_tracked_fields(self):
        tracked = self.env["mrp.production"]._track_get_fields()
        for fname in ("product_id", "bom_id", "product_qty", "lot_producing_id"):
            self.assertIn(fname, tracked)

    def test_02_create_does_not_log_components(self):
        production = self._create_production()
        self.assertFalse(
            production.message_ids.filtered(
                lambda m: "The components have changed." in (m.body or "")
            )
        )

    def test_03_update_component_qty(self):
        production = self._create_production()
        before = production.message_ids
        with Form(production) as production_form:
            index = self._component_line(production_form, self.component_2)
            with production_form.move_raw_ids.edit(index) as line:
                line.product_uom_qty = 3.0
        notes = self._new_notes(production, before)
        self.assertEqual(len(notes), 1)
        self.assertIn(
            "<li>Component 02: quantity 5.00 Units → 3.00 Units</li>",
            self._text(notes),
        )
        self.assertNotIn("Component 01", self._text(notes))

    def test_04_add_and_remove_components(self):
        production = self._create_production()
        before = production.message_ids
        with Form(production) as production_form:
            index = self._component_line(production_form, self.component_2)
            production_form.move_raw_ids.remove(index)
            with production_form.move_raw_ids.new() as line:
                line.product_id = self.component_3
                line.product_uom_qty = 4.0
        notes = self._new_notes(production, before)
        self.assertEqual(len(notes), 1)
        self.assertIn(
            "<li>Component 02: removed component (5.00 Units)</li>", self._text(notes)
        )
        self.assertIn(
            "<li>Component 03: new component (4.00 Units)</li>", self._text(notes)
        )
        self.assertNotIn("Component 01", self._text(notes))

    def test_05_replace_component_product(self):
        production = self._create_production()
        move = production.move_raw_ids.filtered(
            lambda m: m.product_id == self.component_2
        )
        before = production.message_ids
        production.write(
            {"move_raw_ids": [(1, move.id, {"product_id": self.component_3.id})]}
        )
        notes = self._new_notes(production, before)
        self.assertEqual(len(notes), 1)
        self.assertIn(
            "<li>Component 02 → Component 03: replaced component "
            "(5.00 Units → 5.00 Units)</li>",
            self._text(notes),
        )

    def test_06_change_bom(self):
        production = self._create_production()
        before = production.message_ids
        with Form(production) as production_form:
            production_form.bom_id = self.bom_2
        notes = self._new_notes(production, before)
        self.assertEqual(len(notes), 1)
        self.assertIn(
            "<li>Component 02: removed component (5.00 Units)</li>", self._text(notes)
        )
        self.assertIn(
            "<li>Component 03: new component (1.00 Units)</li>", self._text(notes)
        )
        # Component 01 is on both bills of materials, with the same quantity:
        # its move is deleted and created again, which is not a change.
        self.assertNotIn("Component 01", self._text(notes))
        bom_tracking = (production.message_ids - before).tracking_value_ids.filtered(
            lambda t: t.field.name == "bom_id"
        )
        self.assertEqual(len(bom_tracking), 1)

    def test_07_change_product_qty_draft(self):
        """The components of a draft order are recomputed by the server, without
        any move_raw_ids command."""
        production = self._create_production()
        before = production.message_ids
        production.write({"product_qty": 2.0})
        notes = self._new_notes(production, before)
        self.assertEqual(len(notes), 1)
        self.assertIn(
            "<li>Component 01: quantity 2.00 Units → 4.00 Units</li>",
            self._text(notes),
        )
        self.assertIn(
            "<li>Component 02: quantity 5.00 Units → 10.00 Units</li>",
            self._text(notes),
        )

    def test_08_change_production_qty_wizard(self):
        production = self._create_production()
        production.action_confirm()
        self._flush_tracking()
        before = production.message_ids
        wizard = self.env["change.production.qty"].create(
            {"mo_id": production.id, "product_qty": 3.0}
        )
        wizard.change_prod_qty()
        notes = self._new_notes(production, before)
        self.assertEqual(len(notes), 1)
        self.assertIn(
            "<li>Component 01: quantity 2.00 Units → 6.00 Units</li>",
            self._text(notes),
        )
        self.assertIn(
            "<li>Component 02: quantity 5.00 Units → 15.00 Units</li>",
            self._text(notes),
        )

    def test_09_no_change_no_note(self):
        production = self._create_production()
        move = production.move_raw_ids[0]
        before = production.message_ids
        production.write(
            {"move_raw_ids": [(1, move.id, {"product_uom_qty": move.product_uom_qty})]}
        )
        self.assertFalse(self._new_notes(production, before))

    def test_10_one_note_per_transaction(self):
        production = self._create_production()
        move_1, move_2 = production.move_raw_ids.sorted("product_id")[:2]
        before = production.message_ids
        production.write({"move_raw_ids": [(1, move_1.id, {"product_uom_qty": 7.0})]})
        production.write({"move_raw_ids": [(1, move_2.id, {"product_uom_qty": 8.0})]})
        production.write({"move_raw_ids": [(1, move_1.id, {"product_uom_qty": 9.0})]})
        notes = self._new_notes(production, before)
        self.assertEqual(len(notes), 1)
        # Compared with the components before the first write
        self.assertIn(
            "<li>Component 01: quantity 2.00 Units → 9.00 Units</li>",
            self._text(notes),
        )
        self.assertIn(
            "<li>Component 02: quantity 5.00 Units → 8.00 Units</li>",
            self._text(notes),
        )
        self.assertNotIn("7.00", self._text(notes))

    def test_11_tracking_disable(self):
        production = self._create_production()
        move = production.move_raw_ids[0]
        before = production.message_ids
        production.with_context(tracking_disable=True).write(
            {"move_raw_ids": [(1, move.id, {"product_uom_qty": 7.0})]}
        )
        self.assertFalse(self._new_notes(production, before))

    def test_12_backorder_does_not_log_components(self):
        production = self._create_production(product_qty=5.0)
        production.action_confirm()
        lot = self.env["stock.lot"].create(
            {"product_id": self.product.id, "company_id": production.company_id.id}
        )
        with Form(production) as production_form:
            production_form.lot_producing_id = lot
            production_form.qty_producing = 2.0
        self._flush_tracking()
        before = production.message_ids
        action = production.button_mark_done()
        backorder = Form(
            self.env[action["res_model"]].with_context(**action["context"])
        ).save()
        backorder.action_backorder()
        self.assertFalse(self._new_notes(production, before))
        self.assertEqual(production.product_qty, 2.0)

    def test_13_lot_producing_id_tracked(self):
        production = self._create_production()
        production.action_confirm()
        self._flush_tracking()
        before = production.message_ids
        production.action_generate_serial()
        self._flush_tracking()
        tracking = (production.message_ids - before).tracking_value_ids.filtered(
            lambda t: t.field.name == "lot_producing_id"
        )
        self.assertEqual(len(tracking), 1)
        self.assertEqual(tracking.new_value_char, production.lot_producing_id.name)
