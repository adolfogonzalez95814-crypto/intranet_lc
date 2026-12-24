from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower


class Department(models.Model):
    name = models.CharField("nombre", max_length=100)
    receives_tickets = models.BooleanField("recibe tickets", default=False)

    class Meta:
        db_table = "departments"
        verbose_name = "departamento"
        verbose_name_plural = "departamentos"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="uniq_departments_name_ci"),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.name = (self.name or "").strip()
        super().save(*args, **kwargs)

    def clean(self):
        self.name = (self.name or "").strip()
        if not self.name:
            raise ValidationError({"name": "Este campo es obligatorio."})
        if Department.objects.filter(name__iexact=self.name).exclude(pk=self.pk).exists():
            raise ValidationError({"name": "Ya existe un departamento con ese nombre."})


class Branch(models.Model):
    name = models.CharField("nombre", max_length=100)
    is_active = models.BooleanField("activa", default=True)

    class Meta:
        db_table = "branches"
        verbose_name = "sucursal"
        verbose_name_plural = "sucursales"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="uniq_branches_name_ci"),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.name = (self.name or "").strip()
        super().save(*args, **kwargs)

    def clean(self):
        self.name = (self.name or "").strip()
        if not self.name:
            raise ValidationError({"name": "Este campo es obligatorio."})
        if Branch.objects.filter(name__iexact=self.name).exclude(pk=self.pk).exists():
            raise ValidationError({"name": "Ya existe una sucursal con ese nombre."})
