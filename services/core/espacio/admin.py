from django.contrib import admin

from .models import EstadoApp


@admin.register(EstadoApp)
class EstadoAppAdmin(admin.ModelAdmin):
    list_display = ("usuario", "modulo", "clave", "titulo", "actualizado")
    list_filter = ("modulo",)
    search_fields = ("usuario__email", "clave", "titulo")
    readonly_fields = ("actualizado",)
