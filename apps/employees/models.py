from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.accounts.models import NormalizedEmailField
from apps.core.dates import age_on


class Employee(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="usuario",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="employee",
    )
    employee_number = models.CharField(
        "número de empleado",
        max_length=20,
        unique=True,
        error_messages={"unique": "Ya existe un empleado con ese número."},
    )
    first_name = models.CharField("nombre", max_length=100)
    last_name = models.CharField("apellidos", max_length=100)
    position = models.CharField("puesto", max_length=100)
    email = NormalizedEmailField(
        "correo empresarial",
        unique=True,
        error_messages={"unique": "Ese correo ya pertenece a otro empleado."},
    )
    phone = models.CharField("teléfono", max_length=30)
    birth_date = models.DateField("fecha de nacimiento")
    hire_date = models.DateField("fecha de ingreso")
    department = models.ForeignKey(
        "org.Department",
        verbose_name="departamento",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
    )
    branch = models.ForeignKey(
        "org.Branch",
        verbose_name="sucursal",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
    )
    manager = models.ForeignKey(
        "self",
        verbose_name="jefe directo",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="subordinates",
    )
    is_active = models.BooleanField("activo", default=True)

    class Meta:
        db_table = "employees"
        verbose_name = "empleado"
        verbose_name_plural = "empleados"
        ordering = ["last_name", "first_name"]
        indexes = [
            models.Index(fields=["is_active"], name="employees_is_active_idx"),
            models.Index(fields=["last_name", "first_name"], name="employees_name_idx"),
        ]

    def __str__(self):
        return f"{self.last_name}, {self.first_name} ({self.employee_number})"

    def save(self, *args, **kwargs):
        self.employee_number = (self.employee_number or "").strip()
        super().save(*args, **kwargs)

    def clean(self):
        from .selectors import manager_chain_ids

        self.employee_number = (self.employee_number or "").strip()
        errors = {}
        if self.manager_id is not None:
            if self.pk is not None and self.manager_id == self.pk:
                errors["manager"] = "Un empleado no puede ser su propio jefe directo."
            elif self.pk is not None and self.pk in manager_chain_ids(self.manager):
                errors["manager"] = "Ese jefe forma un ciclo de jefes."
        if self.branch_id is not None and not self.branch.is_active:
            current = (
                Employee.objects.filter(pk=self.pk).values_list("branch_id", flat=True).first()
                if self.pk is not None
                else None
            )
            if current != self.branch_id:
                errors["branch"] = "La sucursal está inactiva; elija una sucursal activa."
        if errors:
            raise ValidationError(errors)

    @property
    def age(self):
        """Años cumplidos hoy, en la zona horaria de la empresa."""
        return age_on(self.birth_date, timezone.localdate())
