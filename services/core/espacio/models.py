"""Espacio de trabajo de cada usuario en la Suite.

`EstadoApp` guarda el estado que una aplicación necesita conservar entre
sesiones y equipos (por ejemplo, el avance marcado en la Malla curricular de
una carrera). Es la base del espacio compartido de la Suite: cualquier app
lo lee y escribe por la API /api/v1/espacio/, y el portal lo usa para
mostrar el trabajo reciente.
"""

from django.conf import settings
from django.db import models


class EstadoApp(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="estados_app")
    modulo = models.SlugField(max_length=40, help_text="Slug del módulo dueño del estado, ej.: malla")
    clave = models.SlugField(max_length=80, help_text="Identificador dentro del módulo, ej.: civil-informatica")
    titulo = models.CharField(max_length=160, blank=True, help_text="Nombre legible para el trabajo reciente")
    datos = models.JSONField(default=dict)
    actualizado = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        verbose_name = "estado de aplicación"
        verbose_name_plural = "estados de aplicación"
        constraints = [models.UniqueConstraint(fields=["usuario", "modulo", "clave"], name="estado_unico_por_clave")]
        ordering = ["-actualizado"]

    def __str__(self):
        return f"{self.usuario} · {self.modulo}/{self.clave}"
