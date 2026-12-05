from django.test import RequestFactory

from apps.core.context_processors import theme


def test_theme_slug_is_empty_in_this_spec():
    assert theme(RequestFactory().get("/")) == {"theme_slug": ""}
