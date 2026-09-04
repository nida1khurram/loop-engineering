"""Tests for the calculator module."""

import unittest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.calculator import calculate_tax, calculate_discount, calculate_shipping


class TestCalculateTax(unittest.TestCase):
    """Tests for the calculate_tax function."""

    def test_basic_tax(self):
        """100 with 20% tax should be 120."""
        result = calculate_tax(100, 0.2)
        self.assertEqual(result, 120.0)

    def test_zero_tax(self):
        """100 with 0% tax should remain 100."""
        result = calculate_tax(100, 0)
        self.assertEqual(result, 100.0)

    def test_full_tax(self):
        """100 with 100% tax should be 200."""
        result = calculate_tax(100, 1.0)
        self.assertEqual(result, 200.0)

    def test_small_price(self):
        """10 with 10% tax should be 11."""
        result = calculate_tax(10, 0.1)
        self.assertAlmostEqual(result, 11.0)

    def test_zero_price(self):
        """0 with any tax should be 0."""
        result = calculate_tax(0, 0.5)
        self.assertEqual(result, 0.0)

    def test_negative_price_raises(self):
        """Negative price should raise ValueError."""
        with self.assertRaises(ValueError):
            calculate_tax(-10, 0.2)

    def test_invalid_tax_rate_raises(self):
        """Tax rate > 1 should raise ValueError."""
        with self.assertRaises(ValueError):
            calculate_tax(100, 1.5)


class TestCalculateDiscount(unittest.TestCase):
    """Tests for the calculate_discount function."""

    def test_basic_discount(self):
        """100 with 20% discount should be 80."""
        result = calculate_discount(100, 20)
        self.assertEqual(result, 80.0)

    def test_zero_discount(self):
        """100 with 0% discount should remain 100."""
        result = calculate_discount(100, 0)
        self.assertEqual(result, 100.0)

    def test_full_discount(self):
        """100 with 100% discount should be 0."""
        result = calculate_discount(100, 100)
        self.assertEqual(result, 0.0)


class TestCalculateShipping(unittest.TestCase):
    """Tests for the calculate_shipping function."""

    def test_basic_shipping(self):
        """10kg at 5/kg should be 50."""
        result = calculate_shipping(10, 5.0)
        self.assertEqual(result, 50.0)

    def test_light_package(self):
        """1kg at 5/kg should be 5."""
        result = calculate_shipping(1, 5.0)
        self.assertEqual(result, 5.0)

    def test_heavy_package(self):
        """100kg at 3/kg should be 300."""
        result = calculate_shipping(100, 3.0)
        self.assertEqual(result, 300.0)

    def test_default_rate(self):
        """10kg at default 5/kg should be 50."""
        result = calculate_shipping(10)
        self.assertEqual(result, 50.0)

    def test_zero_weight_raises(self):
        """Zero weight should raise ValueError."""
        with self.assertRaises(ValueError):
            calculate_shipping(0)

    def test_negative_weight_raises(self):
        """Negative weight should raise ValueError."""
        with self.assertRaises(ValueError):
            calculate_shipping(-5)


if __name__ == "__main__":
    unittest.main()
