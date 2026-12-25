from django.urls import path

from . import views

app_name = "employees"
urlpatterns = [
    path("", views.directory, name="directory"),
    path("nuevo/", views.create, name="create"),
    path("<int:pk>/editar/", views.update, name="update"),
    path("<int:pk>/baja/", views.deactivate, name="deactivate"),
    path("<int:pk>/reactivar/", views.reactivate, name="reactivate"),
]
