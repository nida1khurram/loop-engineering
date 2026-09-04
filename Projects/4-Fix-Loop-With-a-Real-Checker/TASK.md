# Task: Fix calculate_tax bug

## Description

The `calculate_tax(price, tax_rate)` function in `app/calculator.py` has a bug.

## Expected Behavior

`calculate_tax(100, 0.2)` should return `120.0` (price + price * tax_rate).

## Current Behavior

`calculate_tax(100, 0.2)` returns `100.2` (price + tax_rate).

## Root Cause

Line 18 of `app/calculator.py` reads:

```python
return price + tax_rate
```

It should be:

```python
return price + price * tax_rate
```

## Verification

```bash
python -m pytest tests/test_calculator.py::TestCalculateTax::test_basic_tax -v
```

Expected: PASS (result == 120.0)
Current: FAIL (result == 100.2)
