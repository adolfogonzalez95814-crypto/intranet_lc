"""T207: generador de contraseñas iniciales y de restablecimiento (FR-017)."""

from apps.accounts.passwords import AMBIGUOUS, generate_password


def test_default_length_is_12():
    assert len(generate_password()) == 12


def test_custom_length():
    assert len(generate_password(length=16)) == 16


def test_has_no_ambiguous_characters():
    for _ in range(200):
        assert not set(generate_password()) & set(AMBIGUOUS)


def test_is_alphanumeric():
    for _ in range(50):
        assert generate_password().isalnum()


def test_differs_on_each_call():
    assert len({generate_password() for _ in range(50)}) == 50
