import unittest

from fastapi import HTTPException

from app.modules.pingo_screens.service import validate_and_calculate


def quotation():
    return {
        "id": "test-quote",
        "customerId": "test-customer",
        "quoteNumber": "ANI/QTN/2026-0001",
        "date": "2026-12-03",
        "panel": "P4 Outdoor",
        "projectType": "LED wall",
        "columns": [
            {"id": "description", "role": "description", "width": 40},
            {"id": "quantity", "role": "quantity", "width": 20},
            {"id": "rate", "role": "rate", "width": 20},
        ],
        "rows": [
            {"cells": {"description": {"value": "Display"}, "quantity": {"value": "2"}, "rate": {"value": "100"}}},
            {"cells": {"description": {"value": "Included support"}, "quantity": {"value": ""}, "rate": {"value": "Included"}}},
        ],
        "financialConfig": {
            "allowUnpricedProposal": False,
            "discountAmount": "10",
            "taxesEnabled": True,
            "taxes": [{"label": "GST", "ratePercent": "18"}],
        },
    }


class PingoScreensCalculationTests(unittest.TestCase):
    def test_issue_totals_match_decimal_quotation_calculations(self):
        self.assertEqual(
            validate_and_calculate(quotation()),
            {
                "subtotal": "200.00",
                "discount": "10.00",
                "taxable": "190.00",
                "taxes": [{"label": "GST", "amount": "34.20"}],
                "grandTotal": "224.20",
                "incompletePricing": [],
            },
        )

    def test_issue_rejects_more_than_ten_rows(self):
        value = quotation()
        value["rows"] = value["rows"] * 6
        with self.assertRaises(HTTPException) as error:
            validate_and_calculate(value)
        self.assertEqual(error.exception.status_code, 422)

    def test_issue_rejects_negative_prices(self):
        value = quotation()
        value["rows"][0]["cells"]["rate"]["value"] = "-1"
        with self.assertRaises(HTTPException) as error:
            validate_and_calculate(value)
        self.assertEqual(error.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
