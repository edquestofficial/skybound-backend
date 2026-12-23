import unittest
from unittest.mock import call, patch

from pydantic import ValidationError

from core.config import db_query
from core.role import Role
from schemas.lead import EditLead, Lead, SearchLead, Vendor
from services import lead as lead_service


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


class LeadCountTests(unittest.TestCase):
    def test_admin_lead_counts_include_status_and_vendor_totals(self):
        status_counts = [{"status": "Open", "total": 4}]
        vendor_counts = [{"vendor": "Consultant", "total": 3}]
        with patch.object(
            lead_service,
            "execute_company_query",
            side_effect=[status_counts, vendor_counts],
        ) as execute_query:
            result = lead_service.count_lead({"role": Role.Admin.value})

        self.assertEqual(
            result,
            {
                "status_counts": status_counts,
                "lead_counts_by_vendor": vendor_counts,
            },
        )
        self.assertEqual(
            execute_query.call_args_list,
            [
                call(db_query["LEAD"]["COUNT"]),
                call(db_query["LEAD"]["COUNT_BY_VENDOR"]),
            ],
        )

    def test_sales_status_and_vendor_counts_remain_user_scoped(self):
        with patch.object(
            lead_service,
            "execute_company_query",
            side_effect=[[], []],
        ) as execute_query:
            lead_service.count_lead({"id": 5, "role": Role.Sales.value})

        self.assertEqual(
            execute_query.call_args_list,
            [
                call(db_query["LEAD"]["COUNT_BY_USER"], 5),
                call(db_query["LEAD"]["COUNT_BY_VENDOR_BY_USER"], 5),
            ],
        )


if __name__ == "__main__":
    unittest.main()
