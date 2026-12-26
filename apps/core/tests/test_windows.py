"""La respuesta de una ventana que guardó (ARQUITECTURA.md §9.1; spec 006, research R11)."""

import pytest
from django.contrib import messages
from django.contrib.auth.decorators import login_not_required
from django.urls import path

from apps.core.windows import saved


@login_not_required
def default_level(request, event):
    return saved(request, "Guardado.", event)


@login_not_required
def warning_level(request, event):
    return saved(request, "Ya estaba.", event, level=messages.WARNING)


urlpatterns = [
    path("ok/<str:event>/", default_level),
    path("warning/<str:event>/", warning_level),
]


@pytest.mark.urls(__name__)
@pytest.mark.parametrize("event", ["employees-changed", "users-changed"])
@pytest.mark.parametrize(
    ("view", "level", "text"),
    [("ok", "success", "Guardado."), ("warning", "warning", "Ya estaba.")],
)
def test_saved_response(client, event, view, level, text):
    response = client.get(f"/{view}/{event}/")

    assert response.status_code == 200
    assert response["HX-Reswap"] == "none"
    # El evento va antes de cerrar: cerrar vacía el formulario que lanza los eventos.
    assert response["HX-Trigger-After-Swap"] == f"{event}, modal-close"
    assert "HX-Trigger" not in response.headers
    assert " ".join(response.content.decode().split()) == (
        '<div id="messages" class="messages" data-ui="messages" role="status"'
        f' hx-swap-oob="innerHTML"> <div class="alert alert-{level}">{text}</div> </div>'
    )
