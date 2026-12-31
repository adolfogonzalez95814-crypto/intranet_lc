from django.contrib.auth import get_user_model
from django.db.models import Exists, OuterRef, Prefetch, Q

from apps.authz.models import Role, UserRole
from apps.authz.scope_filter import scope_filter

# Campos donde busca el catálogo. Sin número de empleado ni `legacy_email` (006 FR-008).
SEARCH_FIELDS = (
    "username",
    "employee__first_name",
    "employee__last_name",
    "employee__email",
)
# El nombre propio de la cuenta solo se ve, y solo se busca, cuando no tiene empleado.
OWN_NAME_FIELDS = ("first_name", "last_name")


def user_for_login(identifier):
    """Cuenta que corresponde a lo escrito en "Usuario o correo", o `None` (research R4).

    Se quitan los espacios de los extremos y las mayúsculas. Con "@" es un correo y solo vale el
    del empleado vinculado a la cuenta; sin "@" es un nombre de usuario (que nunca lleva "@", R1).
    """
    identifier = (identifier or "").strip().lower()
    if not identifier:
        return None
    users = get_user_model().objects
    if "@" in identifier:
        return users.filter(employee__email=identifier).first()
    return users.filter(username=identifier).first()


def visible_accounts(user):
    """Cuentas que `user` puede ver. Es la única puerta de lectura del catálogo."""
    return get_user_model().objects.filter(scope_filter(user, "users.view", "user"))


def account_directory(user, *, q="", role=None, branch=None, department=None, active=True):
    """Cuentas que `user` puede ver, con la búsqueda y los filtros (todos se cumplen)."""
    accounts = visible_accounts(user).filter(is_active=active)
    # Por palabras, para que "Ana López" combine nombre y apellidos. Mayúsculas y acentos los
    # ignora la intercalación de MySQL.
    for word in q.split():
        matches = Q()
        for field in SEARCH_FIELDS:
            matches |= Q(**{f"{field}__icontains": word})
        for field in OWN_NAME_FIELDS:
            matches |= Q(employee__isnull=True, **{f"{field}__icontains": word})
        accounts = accounts.filter(matches)
    if role is not None:
        # Con `Exists` una cuenta con varios roles no se repite.
        links = UserRole.objects.filter(user=OuterRef("pk"))
        accounts = accounts.filter(Exists(links.filter(role=role)))
        # Todas tienen el rol base: filtrar por él trae a quien no tiene ningún otro.
        if role.system_key == Role.BASE:
            accounts = accounts.exclude(Exists(links.exclude(role=role)))
    if branch is not None:
        accounts = accounts.filter(employee__branch=branch)
    if department is not None:
        accounts = accounts.filter(employee__department=department)
    # Los roles van en una sola consulta aparte, para que las tarjetas no cuesten una cada una.
    roles = UserRole.objects.select_related("role").order_by("role__name")
    return (
        accounts.select_related("employee__department", "employee__branch")
        .prefetch_related(Prefetch("user_roles", queryset=roles))
        .order_by("username")
    )
