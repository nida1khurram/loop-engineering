"""Simple calculator module with tax and shipping functions."""


def calculate_tax(price, tax_rate):
    """Calculate price with tax included.

    Args:
        price: The base price (non-negative number).
        tax_rate: Tax rate as a decimal (e.g., 0.2 for 20%).

    Returns:
        The price including tax.

    Raises:
        ValueError: If price is negative or tax_rate is not between 0 and 1.
    """
    if price < 0:
        raise ValueError("Price must be non-negative")
    if not (0 <= tax_rate <= 1):
        raise ValueError("Tax rate must be between 0 and 1")

    return price + tax_rate                          # BUG: should be price + price * tax_rate


def calculate_discount(price, discount_percent):
    """Calculate price after discount.

    Args:
        price: The original price (non-negative).
        discount_percent: Discount as a percentage (0-100).

    Returns:
        The discounted price.
    """
    if price < 0:
        raise ValueError("Price must be non-negative")
    if not (0 <= discount_percent <= 100):
        raise ValueError("Discount must be between 0 and 100")

    return price - (price * discount_percent / 100)


def calculate_shipping(weight, rate_per_kg=5.0):
    """Calculate shipping cost based on weight.

    Args:
        weight: Package weight in kg (positive number).
        rate_per_kg: Cost per kg (default 5.0).

    Returns:
        The shipping cost.

    Raises:
        ValueError: If weight is not positive or rate_per_kg is negative.
    """
    if weight <= 0:
        raise ValueError("Weight must be positive")
    if rate_per_kg < 0:
        raise ValueError("Rate per kg must be non-negative")

    return weight / rate_per_kg                      # BUG: should be weight * rate_per_kg
