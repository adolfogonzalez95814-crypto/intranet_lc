"""`{% if_can "permiso" [registro] %}…{% else %}…{% endif_can %}` (docs/PERMISOS.md §9.6).

Solo muestra u oculta menús y botones: la protección está en la vista y en el servicio.
"""

from django import template
from django.db.models import Model

from ..authorize import authorize

register = template.Library()


class IfCanNode(template.Node):
    child_nodelists = ("allowed", "denied")  # para que la herencia vea los bloques de dentro

    def __init__(self, perm, record, allowed, denied):
        self.perm = perm
        self.record = record
        self.allowed = allowed
        self.denied = denied

    def render(self, context):
        branch = self.allowed if self._can(context) else self.denied
        return branch.render(context)

    def _can(self, context):
        # La persona sale de la petición: una pantalla puede tener otra variable `user`.
        request = context.get("request")
        if request is None:
            return False
        record = None
        if self.record is not None:
            record = self.record.resolve(context, ignore_failures=True)
            # Si el registro no llegó, preguntar en general mostraría de más. Django da `None` o
            # "" según qué falte.
            if not isinstance(record, Model):
                return False
        return authorize(request.user, self.perm.resolve(context), record)


@register.tag
def if_can(parser, token):
    bits = token.split_contents()
    if len(bits) not in (2, 3):
        raise template.TemplateSyntaxError("if_can espera un permiso y, si acaso, un registro.")
    perm = parser.compile_filter(bits[1])
    record = parser.compile_filter(bits[2]) if len(bits) == 3 else None
    allowed = parser.parse(("else", "endif_can"))
    denied = template.NodeList()
    if parser.next_token().contents == "else":
        denied = parser.parse(("endif_can",))
        parser.delete_first_token()
    return IfCanNode(perm, record, allowed, denied)
