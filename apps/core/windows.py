"""Lo que comparten las ventanas de las pantallas (spec 006, research R11)."""

from django.contrib import messages
from django.shortcuts import render


def saved(request, text, event, level=messages.SUCCESS):
    """Respuesta de una ventana que guardó: el aviso va a `#messages`, `event` hace que la
    pantalla se vuelva a pedir y la ventana se cierra (ARQUITECTURA.md §9.1)."""
    messages.add_message(request, level, text)
    response = render(request, "partials/_messages.html", {"oob": True})
    response["HX-Reswap"] = "none"
    # En este orden y con esta cabecera: cerrar vacía la ventana, y con ella el formulario que
    # lanza los eventos.
    response["HX-Trigger-After-Swap"] = f"{event}, modal-close"
    return response
