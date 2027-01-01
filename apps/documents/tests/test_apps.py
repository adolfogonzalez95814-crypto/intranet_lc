from django.apps import apps
from django.urls import get_resolver


def test_documents_app_is_registered_with_spanish_name():
    assert apps.get_app_config("documents").verbose_name == "Expedientes"


def test_documents_urls_have_their_own_namespace():
    prefix, _ = get_resolver().namespace_dict["documents"]
    assert prefix == "expedientes/"
