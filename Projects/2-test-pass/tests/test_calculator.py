import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from calculator import add, is_palindrome, factorial


def test_add():
    assert add(2, 3) == 5
    assert add(-1, 1) == 0
    assert add(0, 0) == 0


def test_is_palindrome():
    assert is_palindrome("racecar") is True
    assert is_palindrome("taco cat") is True
    assert is_palindrome("hello") is False
    assert is_palindrome("Racecar") is True


def test_factorial():
    assert factorial(0) == 1
    assert factorial(1) == 1
    assert factorial(5) == 120
    assert factorial(6) == 720
