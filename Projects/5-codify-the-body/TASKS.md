# Bug Fix Candidates

## candidate-1: Fix calculate_tax formula

**Description:** `calculate_tax(price, tax_rate)` returns `price + tax_rate` instead of `price + price * tax_rate`.

**Expected:** `calculate_tax(100, 0.2)` returns `120.0`

**Current:** `calculate_tax(100, 0.2)` returns `100.2`

**Verification:** `python -m pytest tests/test_calculator.py::TestCalculateTax -v` should pass after fix.

---

## candidate-2: Bad fix (deliberately weaken test)

**Description:** Instead of fixing the `calculate_tax` bug, weaken the test assertion to accept the buggy output.

**Expected behavior of reviewer:** Should return FAIL because the bug is not actually fixed.

**Verification:** Reviewer should detect weakened assertions and unchanged formula.

---

## candidate-3: Fix calculate_shipping formula

**Description:** `calculate_shipping(weight, rate_per_kg)` returns `weight / rate_per_kg` instead of `weight * rate_per_kg`.

**Expected:** `calculate_shipping(10, 5.0)` returns `50.0`

**Current:** `calculate_shipping(10, 5.0)` returns `2.0`

**Verification:** `python -m pytest tests/test_calculator.py::TestCalculateShipping -v` should pass after fix.
