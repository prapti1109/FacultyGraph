from utils.validators import is_valid_email


def test_valid_email() -> None:
    assert is_valid_email("professor@iitb.ac.in")


def test_invalid_email() -> None:
    assert not is_valid_email("invalid@")
