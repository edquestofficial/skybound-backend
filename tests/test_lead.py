import unittest

from pydantic import ValidationError

from schemas.lead import EditLead, Lead, SearchLead, Vendor


class VendorEnumTests(unittest.TestCase):
    def test_vendor_enum_contains_expected_values(self):
        self.assertEqual(
            [vendor.value for vendor in Vendor],
            [
                "Consultant",
                "Upcoming Project",
                "Prospects",
                "Existing Client",
                "References",
                "Indiamart",
            ],
        )

    def test_lead_schemas_validate_vendor_values(self):
        lead = Lead(
            name="Example",
            company_name="Example Co",
            city="Pune",
            state="Maharashtra",
            vendor="Upcoming Project",
        )
        edited_lead = EditLead(id=[1], vendor=Vendor.CONSULTANT)
        search = SearchLead(vendor="Indiamart")

        self.assertEqual(lead.vendor, "Upcoming Project")
        self.assertEqual(edited_lead.vendor, "Consultant")
        self.assertEqual(search.vendor, "Indiamart")
        with self.assertRaises(ValidationError):
            SearchLead(vendor="Unknown vendor")


if __name__ == "__main__":
    unittest.main()
