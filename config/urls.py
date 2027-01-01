from django.contrib import admin
from django.urls import include, path

handler403 = "apps.core.views.forbidden"
handler404 = "apps.core.views.not_found"
handler500 = "apps.core.views.server_error"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("cuenta/", include("apps.accounts.urls")),
    path("empleados/", include("apps.employees.urls")),
    path("expedientes/", include("apps.documents.urls")),
    path("usuarios/", include("apps.accounts.urls_users")),
    path("", include("apps.core.urls")),
]
