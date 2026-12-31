from functools import wraps

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods, require_safe

from apps.authz.authorize import authorize
from apps.authz.decorators import require_perm
from apps.authz.loader import role_label
from apps.core.listing import PAGE_SIZES
from apps.employees import selectors as employee_selectors

from . import selectors, services
from .forms import AccountFilterForm, AccountForm
from .models import join_name
from .services import lock_own_account

# Lo escucha la lista de cuentas para volver a pedirse.
CHANGED_EVENT = "users-changed"


def with_locked_account(view):
    """Atiende el cambio de la propia contraseña con la cuenta bloqueada y recién leída.

    Las vistas de Django leen la cuenta, calculan el hash y la guardan entera: si TI la restablece
    o la cambia en ese rato, la persona anterior conservaría el acceso (006 FR-037, SC-007). Así,
    quien llega segundo espera: TI escribe después, o la contraseña actual ya no coincide.
    """

    # Django lo marca dentro de su vista; si falla el bloqueo, que va antes, el informe de error
    # llevaría las contraseñas escritas.
    @wraps(view)
    @sensitive_post_parameters()
    def locked(request, *args, **kwargs):
        if request.method != "POST":
            return view(request, *args, **kwargs)
        with transaction.atomic():
            lock_own_account(request.user)
            return view(request, *args, **kwargs)

    return locked


def _prepare_card(account):
    """Lo que la tarjeta muestra y no es un campo, con lo que la lista ya trajo."""
    roles = {link.role.name: link.role.system_key for link in account.user_roles.all()}
    account.role_label = role_label(roles)
    try:
        name = join_name(account.employee.first_name, account.employee.last_name)
        if not account.employee.is_active:
            name = f"{name} (dado de baja)"
    except ObjectDoesNotExist:
        # Sin `display_name`: caería al nombre de usuario, que ya encabeza la tarjeta.
        name = account.get_full_name() or "Sin nombre"
    account.person_name = name


@require_safe
@require_perm("users.view")
# La misma dirección responde página o parcial según `HX-Request`: si el navegador la guardara,
# al volver atrás podría mostrar el parcial suelto.
@never_cache
def directory(request):
    """Usuarios en sistema (spec 006, US1)."""
    form = AccountFilterForm(request.GET)
    filters = form.effective()
    accounts = selectors.account_directory(
        request.user,
        q=filters["q"],
        role=filters["role"],
        branch=filters["branch"],
        department=filters["department"],
        active=not filters["deactivated"],
    )
    # `get_page` devuelve la última página si se pide una que no existe.
    page = Paginator(accounts, filters["page_size"]).get_page(request.GET.get("pagina"))
    for account in page.object_list:
        _prepare_card(account)
    # La otra pestaña, y su consulta, solo para quien puede verla.
    employee_count = None
    if authorize(request.user, "employees.view"):
        employee_count = employee_selectors.directory(request.user).count()
    context = {
        "filters": filters,
        # Las mismas listas con las que se validó, sin volver a leerlas.
        "roles": form.fields["rol"].queryset,
        "branches": form.fields["sucursal"].queryset,
        "departments": form.fields["departamento"].queryset,
        "page": page,
        "page_range": page.paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1),
        "page_sizes": PAGE_SIZES,
        "link_params": form.link_params(),
        # Los contadores son de todo lo activo que la persona ve, sin importar los filtros.
        "account_count": selectors.account_directory(request.user).count(),
        "employee_count": employee_count,
    }
    partial = request.headers.get("HX-Request")
    template = "users/_usuarios.html" if partial else "users/usuarios.html"
    return render(request, template, context)


@sensitive_variables("password")
def _password_window(request, title, username, password):
    """La única respuesta que lleva una contraseña generada (006 FR-021, research R5).

    No pasa por los avisos, que la guardarían en la sesión. La ventana no se cierra sola: la lista
    se actualiza por detrás.
    """
    response = render(
        request,
        "users/_contrasena.html",
        {"title": title, "username": username, "password": password},
    )
    response["HX-Trigger-After-Swap"] = CHANGED_EVENT
    return response


@require_perm("users.manage")
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@sensitive_variables("password")
def create(request):
    """Alta de una cuenta desde la ventana de "Usuarios en sistema" (spec 006, US2)."""
    # La ventana no tiene página propia.
    if not request.headers.get("HX-Request"):
        return redirect("users:directory")
    form = AccountForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            password = services.create_account(
                request.user, form.cleaned_data, form.cleaned_data["roles"]
            )
        except ValidationError as error:
            # Cambió después de validar: cada mensaje a su campo.
            form.add_error(None, error)
        else:
            username = form.cleaned_data["username"]
            return _password_window(request, "Contraseña inicial", username, password)
    context = {
        "form": form,
        "action": reverse("users:create"),
        "title": "Nuevo Usuario",
        "description": "Registre el acceso de una persona a la intranet.",
        "icon": "person_add",
        "submit_label": "Registrar Usuario",
    }
    return render(request, "users/_formulario.html", context)
