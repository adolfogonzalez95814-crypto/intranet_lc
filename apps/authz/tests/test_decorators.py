"""`require()` y `@require_perm` (FR-006, FR-013)."""

import pytest
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.test import RequestFactory
from django.utils.decorators import method_decorator
from django.views import View

from apps.authz.authorize import AccessDenied, require
from apps.authz.decorators import require_perm


def test_access_denied_is_a_permission_denied():
    assert issubclass(AccessDenied, PermissionDenied)


@pytest.mark.usefixtures("base_role_004")
@pytest.mark.django_db
def test_require_passes_or_raises_with_the_permission_and_the_record(org):
    record = org.employees["ana"]
    assert require(org.users["rh"], "employees.view", record) is None
    with pytest.raises(AccessDenied) as error:
        require(org.users["luis"], "employees.view", record)
    assert (error.value.perm, error.value.resource) == ("employees.view", record)
    with pytest.raises(AccessDenied) as error:
        require(org.users["luis"], "users.view")
    assert (error.value.perm, error.value.resource) == ("users.view", None)


@pytest.mark.django_db
def test_decorated_view_runs_only_with_the_permission(org):
    calls = []

    @require_perm("users.view")
    def view(request, pk):
        calls.append(pk)
        return "hecho"

    request = RequestFactory().get("/")
    request.user = org.users["rh"]
    with pytest.raises(AccessDenied):
        view(request, pk=1)
    assert calls == []
    request.user = org.users["ti"]
    assert view(request, pk=2) == "hecho"
    assert calls == [2]


@pytest.mark.django_db
def test_a_rule_without_type_blocks_when_there_is_no_record(org, only_it):
    """Una vista pregunta en general: sin esto, la regla solo actuaría sobre un registro."""

    @require_perm("module.rh.access")
    def view(request):
        return "hecho"

    request = RequestFactory().get("/")
    request.user = org.users["rh"]
    assert view(request) == "hecho"
    only_it("module.rh.access")
    with pytest.raises(AccessDenied) as error:
        view(request)
    assert (error.value.perm, error.value.resource) == ("module.rh.access", None)
    for record in (org.employees["ana"], org.users["ana"]):
        with pytest.raises(AccessDenied):
            require(org.users["rh"], "module.rh.access", record)
    request.user = org.users["ti"]
    assert view(request) == "hecho"
    assert require(org.users["ti"], "module.rh.access", org.users["ana"]) is None
    assert require(org.users["rh"], "employees.manage") is None  # solo toca su permiso


def test_marks_the_view_and_keeps_its_name():
    @require_perm("users.view")
    def accounts(request):
        """Lista."""

    assert accounts.required_permission == "users.view"
    assert (accounts.__name__, accounts.__doc__) == ("accounts", "Lista.")


def test_class_views_are_marked_through_method_decorator():
    @method_decorator(require_perm("users.view"), name="dispatch")
    class Accounts(View):
        pass

    assert Accounts.as_view().required_permission == "users.view"


def test_a_code_outside_the_catalog_fails_when_the_module_is_imported():
    with pytest.raises(ImproperlyConfigured, match="tickets.delete"):
        require_perm("tickets.delete")
