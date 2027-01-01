from django.urls import path

from . import views

app_name = "documents"
urlpatterns = [
    path("<int:employee_pk>/", views.record, name="record"),
    path("documentos/<int:pk>/", views.viewer, name="viewer"),
    path("documentos/<int:pk>/ver/", views.view_file, name="view"),
    path("documentos/<int:pk>/descargar/", views.download, name="download"),
    path("documentos/<int:pk>/subir/", views.upload, name="upload"),
    path("documentos/<int:pk>/eliminar/", views.delete, name="delete"),
]
