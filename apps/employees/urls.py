from django.urls import path

from . import views

app_name = "employees"
urlpatterns = [
    path("", views.directory, name="directory"),
    path("nuevo/", views.create, name="create"),
]
