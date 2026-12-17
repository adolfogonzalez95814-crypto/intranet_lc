from django.apps import apps


def test_org_app_is_registered_with_spanish_name():
    assert apps.get_app_config("org").verbose_name == "Organización"


def test_employees_app_is_registered_with_spanish_name():
    assert apps.get_app_config("employees").verbose_name == "Empleados"
