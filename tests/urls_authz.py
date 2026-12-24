"""URLconf solo para tests de autorización: vistas como las que traerán los módulos."""

from django.contrib.auth.decorators import login_not_required
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.template import engines
from django.urls import path
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.http import require_POST

from apps.authz.authorize import require
from apps.authz.decorators import require_perm
from apps.employees.models import Employee
from config.urls import handler403, handler404, handler500  # noqa: F401
from config.urls import urlpatterns as base_patterns

# El parcial existe en un solo lugar y la página lo incluye (docs/ARQUITECTURA.md §9.1).
PARTIAL = "<p>{{ record.first_name }} {{ record.phone }}</p>"
PAGE = "<main>" + PARTIAL + "</main>"
MENU = "{% for code in request.user.perms %}{{ code }};{% endfor %}"
PANEL = """{% load authz %}
{% if_can "module.rh.access" %}[menu]{% else %}[sin menu]{% endif_can %}
{% if_can "users.view" %}[cuentas]{% endif_can %}
{% if_can "employees.view" record %}[ver]{% else %}[no ver]{% endif_can %}
{% if_can "employees.manage" record %}<button>Cambiar</button>{% endif_can %}"""


def render_source(request, source, **context):
    return HttpResponse(engines["django"].from_string(source).render(context, request))


def plain(request):
    return HttpResponse("sin permisos")


@login_not_required
def public(request):
    return HttpResponse("pública")


@require_perm("module.rh.access")
def consult(request):
    return HttpResponse("consulta")


@require_perm("module.rh.access")
def consult_with_menu(request):
    require(request.user, "module.rh.access")
    return render_source(request, MENU)


@require_perm("employees.view")
def record_detail(request, pk):
    record = get_object_or_404(Employee, pk=pk)
    require(request.user, "employees.view", record)
    source = PARTIAL if request.headers.get("HX-Request") else PAGE
    return render_source(request, source, record=record)


@require_POST
@require_perm("employees.manage")
def write(request, pk):
    Employee.objects.filter(pk=pk).update(phone=request.POST["phone"])
    return HttpResponse("guardado")


@require_POST
@require_perm("employees.view")
@transaction.atomic
def write_record(request, pk):
    # Escribe antes de comprobar el registro: la denegación debe deshacerlo.
    record = get_object_or_404(Employee, pk=pk)
    Employee.objects.filter(pk=pk).update(phone=request.POST["phone"])
    require(request.user, "employees.view", record)
    return HttpResponse("guardado")


@method_decorator(require_perm("module.rh.access"), name="dispatch")
class ClassView(View):
    def get(self, request):
        return HttpResponse("clase")


def panel(request, pk=None):
    record = Employee.objects.filter(pk=pk).first()
    return render_source(request, PANEL, record=record)


urlpatterns = [
    *base_patterns,
    path("sin-permisos/", plain),
    path("publica/", public),
    path("consulta/", consult),
    path("consulta-menu/", consult_with_menu),
    path("registro/<int:pk>/", record_detail),
    path("escritura/<int:pk>/", write),
    path("escritura-registro/<int:pk>/", write_record),
    path("clase/", ClassView.as_view()),
    path("panel/", panel),
    path("panel/<int:pk>/", panel),
]
