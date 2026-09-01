def add(a, b):
    return a + b


def is_palindrome(s):
    normalized = s.replace(" ", "").lower()
    return normalized == normalized[::-1]


def factorial(n):
    if n < 0:
        raise ValueError("factorial not defined for negative numbers")
    result = 1
    for i in range(1, n + 1):
        result *= i
    return result
