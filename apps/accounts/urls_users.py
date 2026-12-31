from django.urls import path

from . import views

app_name = "users"

urlpatterns = [
    path("", views.directory, name="directory"),
    path("nuevo/", views.create, name="create"),
    path("<int:pk>/editar/", views.update, name="update"),
    path("<int:pk>/contrasena/", views.reset_password, name="reset_password"),
    path("<int:pk>/desactivar/", views.deactivate, name="deactivate"),
    path("<int:pk>/activar/", views.activate, name="activate"),
]
