# Copyright 2026 Akretion France (https://www.akretion.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPartnerFormatClean(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Partner = cls.env["res.partner"]
        cls.france = cls.env.ref("base.fr")

    def test_create_individual_from_parts(self):
        partner = self.Partner.create(
            {
                "firstname": "  jean-PIERRE   marie ",
                "lastname": "de la  fontaine",
                "city": " lyon ",
                "zip": " 69001",
                "email": " Jean.Dupont@Example.COM ",
                "phone": "0612345678",
                "country_id": self.france.id,
            }
        )
        self.assertEqual(partner.firstname, "Jean-Pierre Marie")
        self.assertEqual(partner.lastname, "DE LA FONTAINE")
        self.assertEqual(partner.city, "LYON")
        self.assertEqual(partner.zip, "69001")
        self.assertEqual(partner.email, "jean.dupont@example.com")
        self.assertEqual(partner.phone, "+33 6 12 34 56 78")

    def test_write(self):
        partner = self.Partner.create({"lastname": "MARTIN"})
        partner.write({"firstname": "éLODIE", "city": "saint-étienne"})
        self.assertEqual(partner.firstname, "Élodie")
        self.assertEqual(partner.city, "SAINT-ÉTIENNE")

    def test_create_individual_from_name(self):
        partner = self.Partner.create({"name": "jean dupont"})
        self.assertEqual(partner.lastname, "DUPONT")
        self.assertEqual(partner.firstname, "Jean")

    def test_company_name_case_kept(self):
        partner = self.Partner.create({"name": "  eBay   France ", "is_company": True})
        self.assertEqual(partner.name, "eBay France")

    def test_invalid_phone_kept(self):
        partner = self.Partner.create({"lastname": "MARTIN", "phone": "abc 12"})
        self.assertEqual(partner.phone, "abc 12")
