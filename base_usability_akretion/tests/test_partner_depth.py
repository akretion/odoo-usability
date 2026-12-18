# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase

from ..models.res_partner import PARTNER_MAX_DEPTH_PARAM


class TestPartnerDepth(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Partner = cls.env['res.partner']
        cls.city_hall = cls.Partner.create(
            {'name': 'City hall', 'is_company': True})

    def _set_depth(self, value):
        self.env['ir.config_parameter'].sudo().set_param(
            PARTNER_MAX_DEPTH_PARAM, value)

    def _child(self, parent, name, is_company=False):
        return self.Partner.create(
            {'name': name, 'parent_id': parent.id, 'is_company': is_company})

    def test_default_is_two_levels(self):
        self.env['ir.config_parameter'].sudo().search(
            [('key', '=', PARTNER_MAX_DEPTH_PARAM)]).unlink()
        self.assertEqual(self.Partner._get_partner_max_depth(), 2)
        contact = self._child(self.city_hall, 'Contact')
        with self.assertRaises(ValidationError):
            self._child(contact, 'Third level')
        with self.assertRaises(ValidationError):
            self._child(self.city_hall, 'Establishment', is_company=True)

    def test_unknown_value_means_two_levels(self):
        for value in ('4', '', 'three'):
            with self.subTest(value=value):
                self._set_depth(value)
                self.assertEqual(self.Partner._get_partner_max_depth(), 2)

    def test_three_levels_establishment_and_department(self):
        self._set_depth('3')
        establishment = self._child(
            self.city_hall, 'Establishment', is_company=True)
        department = self._child(establishment, 'Department contact')
        self.assertEqual(department.parent_id.parent_id, self.city_hall)
        with self.assertRaises(ValidationError):
            self._child(department, 'Fourth level')

    def test_three_levels_person_and_personal_address(self):
        self._set_depth('3')
        person = self._child(self.city_hall, 'Person')
        address = self.Partner.create({
            'name': 'Personal address', 'parent_id': person.id,
            'type': 'other'})
        self.assertEqual(address.parent_id.parent_id, self.city_hall)

    def test_three_levels_company_only_under_a_top_company(self):
        self._set_depth('3')
        establishment = self._child(
            self.city_hall, 'Establishment', is_company=True)
        person = self._child(self.city_hall, 'Person')
        with self.assertRaises(ValidationError):
            self._child(establishment, 'Company on level 3', is_company=True)
        with self.assertRaises(ValidationError):
            self._child(person, 'Company under a person', is_company=True)
        individual = self.Partner.create({'name': 'Individual'})
        with self.assertRaises(ValidationError):
            self._child(individual, 'Company under an individual', is_company=True)

    def test_check_runs_on_write(self):
        self._set_depth('3')
        establishment = self._child(
            self.city_hall, 'Establishment', is_company=True)
        department = self._child(establishment, 'Department contact')
        individual = self.Partner.create({'name': 'Individual'})
        # depth only: an individual on a fourth level
        with self.assertRaises(ValidationError):
            individual.parent_id = department
        contact = self._child(self.city_hall, 'Contact')
        sub_contact = self._child(contact, 'Sub-contact')
        # company placement only: a company on the third level
        with self.assertRaises(ValidationError):
            sub_contact.is_company = True
        self._set_depth('2')
        with self.assertRaises(ValidationError):
            department.write({'name': 'Renamed',
                              'parent_id': establishment.id})

    def test_moving_an_ancestor_checks_its_descendants(self):
        self._set_depth('3')
        person = self._child(self.city_hall, 'Person')
        address = self.Partner.create({
            'name': 'Archived address', 'parent_id': person.id,
            'type': 'other'})
        address.active = False
        group = self.Partner.create({'name': 'Group', 'is_company': True})
        # only the archived address would reach a fourth level
        with self.assertRaises(ValidationError):
            self.city_hall.parent_id = group
        self._child(self.city_hall, 'Establishment', is_company=True)
        with self.assertRaises(ValidationError):
            self.city_hall.is_company = False

    def test_descendant_hidden_from_the_user_is_checked(self):
        self._set_depth('3')
        other_company = self.env['res.company'].create(
            {'name': 'Other company'})
        person = self._child(self.city_hall, 'Person')
        self.Partner.create({
            'name': 'Hidden address', 'parent_id': person.id,
            'type': 'other', 'company_id': other_company.id})
        user = self.env['res.users'].create({
            'name': 'Partner manager', 'login': 'partner_depth_manager',
            'company_id': self.env.company.id,
            'company_ids': [(6, 0, self.env.company.ids)],
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('base.group_partner_manager').id])],
        })
        self.assertEqual(
            len(person.with_user(user).child_ids), 0,
            "the address must be hidden from the user")
        group = self.Partner.create({'name': 'Group', 'is_company': True})
        with self.assertRaises(ValidationError):
            self.city_hall.with_user(user).parent_id = group

    def test_two_levels_moving_an_ancestor_checks_its_descendants(self):
        self._set_depth('2')
        lonely = self.Partner.create({'name': 'Lonely'})
        self._child(lonely, 'Child of lonely')
        with self.assertRaises(ValidationError):
            lonely.parent_id = self.city_hall
