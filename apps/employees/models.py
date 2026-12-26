from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.accounts.models import NormalizedEmailField
from apps.core.dates import add_years, age_on

MAX_AGE = 100
MIN_AGE_AT_HIRE = 18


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
        self.employee_number = (self.employee_number or "").strip()
        errors = {}
        if manager_error := self.manager_error():
            errors["manager"] = manager_error
        if self.branch_id is not None and not self.branch.is_active:
            current = (
                Employee.objects.filter(pk=self.pk).values_list("branch_id", flat=True).first()
                if self.pk is not None
                else None
            )
            if current != self.branch_id:
                errors["branch"] = "La sucursal está inactiva; elija una sucursal activa."
        errors.update(self._date_errors())
        if errors:
            raise ValidationError(errors)

    def manager_error(self):
        """Por qué no puede tener ese jefe, o `None`. `save_employee` lo repite al guardar."""
        from .selectors import manager_chain_ids

        if self.pk is None or self.manager_id is None:
            return None
        if self.manager_id == self.pk:
            return "Un empleado no puede ser su propio jefe directo."
        if self.pk in manager_chain_ids(self.manager):
            return "Ese jefe forma un ciclo de jefes."
        return None

    def _date_errors(self):
        """Límites de las fechas (005 FR-014). Una fecha que falta ya lleva su propio error."""
        today = timezone.localdate()
        errors = {}
        if self.birth_date and self.birth_date < add_years(today, -MAX_AGE):
            errors["birth_date"] = "La fecha de nacimiento no puede ser de hace más de 100 años."
        if self.hire_date and self.hire_date > add_years(today, 1):
            errors["hire_date"] = "La fecha de ingreso puede ser como máximo dentro de un año."
        elif (
            self.birth_date
            and self.hire_date
            # No se restan 18 años al ingreso: un 29 de febrero aceptaría a alguien de 17.
            and age_on(self.birth_date, self.hire_date) < MIN_AGE_AT_HIRE
        ):
            errors["hire_date"] = "La persona debe tener al menos 18 años en su fecha de ingreso."
        return errors

    @property
    def age(self):
        """Años cumplidos hoy, en la zona horaria de la empresa."""
        return age_on(self.birth_date, timezone.localdate())
