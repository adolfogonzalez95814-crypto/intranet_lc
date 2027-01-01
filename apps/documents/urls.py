from django.urls import path

from . import views

app_name = "documents"
urlpatterns = [
    path("<int:employee_pk>/", views.record, name="record"),
]
