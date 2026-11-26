"""Retira el módulo «SIGA · visión de producto» del catálogo de la suite.

La presentación de SIGA dejó de ser una aplicación de la suite: ahora es un sitio
público independiente (services/siga-web). Sus licencias se eliminan en cascada.
"""

from django.db import migrations


def retirar(apps, schema_editor):
    apps.get_model("identidad", "Modulo").objects.filter(slug="siga").delete()


class Migration(migrations.Migration):
    dependencies = [("identidad", "0001_initial")]

    operations = [migrations.RunPython(retirar, migrations.RunPython.noop)]
