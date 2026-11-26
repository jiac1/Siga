"""API del espacio de trabajo: estado por usuario, módulo y clave."""

import json

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import EstadoApp

TAMANO_MAXIMO = 64 * 1024  # bytes de JSON por estado: sobra para el avance de una malla


class EstadoSerializer(serializers.ModelSerializer):
    class Meta:
        model = EstadoApp
        fields = ["modulo", "clave", "titulo", "datos", "actualizado"]
        read_only_fields = ["modulo", "clave", "actualizado"]


class ResumenSerializer(serializers.ModelSerializer):
    class Meta:
        model = EstadoApp
        fields = ["modulo", "clave", "titulo", "actualizado"]


def _exigir_modulo(usuario, modulo: str) -> None:
    if modulo not in {m.slug for m in usuario.modulos_habilitados()}:
        raise PermissionDenied("Tu cuenta no tiene habilitado este módulo.")


class EstadosModuloView(APIView):
    @extend_schema(summary="Estados guardados por el usuario en un módulo", responses=ResumenSerializer(many=True))
    def get(self, request, modulo):
        _exigir_modulo(request.user, modulo)
        estados = EstadoApp.objects.filter(usuario=request.user, modulo=modulo)
        return Response(ResumenSerializer(estados, many=True).data)


class EstadoView(APIView):
    @extend_schema(summary="Leer un estado guardado", responses=EstadoSerializer)
    def get(self, request, modulo, clave):
        _exigir_modulo(request.user, modulo)
        estado = EstadoApp.objects.filter(usuario=request.user, modulo=modulo, clave=clave).first()
        if estado is None:  # no es un error: la app aún no guarda nada para esta clave
            return Response({"modulo": modulo, "clave": clave, "titulo": "", "datos": None, "actualizado": None})
        return Response(EstadoSerializer(estado).data)

    @extend_schema(
        summary="Guardar (crear o reemplazar) un estado", request=EstadoSerializer, responses=EstadoSerializer
    )
    def put(self, request, modulo, clave):
        _exigir_modulo(request.user, modulo)
        entrada = EstadoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data.get("datos", {})
        if len(json.dumps(datos, ensure_ascii=False).encode("utf-8")) > TAMANO_MAXIMO:
            raise ValidationError({"datos": f"El estado supera el máximo de {TAMANO_MAXIMO // 1024} KB."})
        estado, _ = EstadoApp.objects.update_or_create(
            usuario=request.user,
            modulo=modulo,
            clave=clave,
            defaults={"datos": datos, "titulo": entrada.validated_data.get("titulo", "")},
        )
        return Response(EstadoSerializer(estado).data)

    @extend_schema(summary="Borrar un estado", responses={204: None})
    def delete(self, request, modulo, clave):
        _exigir_modulo(request.user, modulo)
        EstadoApp.objects.filter(usuario=request.user, modulo=modulo, clave=clave).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RecientesView(APIView):
    @extend_schema(summary="Trabajo reciente del usuario en todos sus módulos", responses=ResumenSerializer(many=True))
    def get(self, request):
        habilitados = {m.slug for m in request.user.modulos_habilitados()}
        estados = EstadoApp.objects.filter(usuario=request.user, modulo__in=habilitados)[:12]
        return Response(ResumenSerializer(estados, many=True).data)
