"""Gestión de convalidaciones para la Dirección de Carrera (dentro de la Suite).

Reemplaza el uso del admin de Django para el trabajo diario:

  · Bandeja de solicitudes: revisar cada asignatura, aprobar o rechazar
    (eligiendo la asignatura UNAB final), resolver y avisar al postulante.
  · Base de equivalencias: buscar por código o nombre de la asignatura de
    origen y ver si ya fue homologada, con qué asignatura UNAB y bajo qué
    criterio; registrar o corregir equivalencias a mano.

Cada decisión queda como precedente (Equivalencia) con autor, fecha y
criterio, y tiene prioridad sobre la sugerencia automática del motor.
Solo puede usarla personal de la institución dueña del catálogo destino.
"""

from __future__ import annotations

from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import permissions, serializers, status
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from catalogo.models import Asignatura, Carrera
from identidad.models import Rol
from identidad.sso import auditar

from . import servicio
from .models import Equivalencia, Item, Solicitud

ROLES_GESTION = {Rol.SUPERADMIN, Rol.ADMIN_INSTITUCION, Rol.STAFF, Rol.DOCENTE}
CERRADAS = (Solicitud.Estado.RESUELTA, Solicitud.Estado.DESCARTADA)


class GestionView(APIView):
    """Base de la gestión: solo JSON.

    La cookie de sesión es SameSite=Lax (no viaja en POST de otros sitios);
    además, exigir JSON impide que un formulario HTML de un subdominio
    hermano dispare acciones sin pasar por un preflight CORS.
    """

    parser_classes = [JSONParser]


class EsGestorConvalidacion(permissions.BasePermission):
    message = "Solo el personal de la Dirección de Carrera puede gestionar convalidaciones."

    def has_permission(self, request, view):
        u = request.user
        if not (u and u.is_authenticated):
            return False
        if u.is_superuser:
            return True
        if u.rol not in ROLES_GESTION or "convalidacion" not in {m.slug for m in u.modulos_habilitados()}:
            return False
        # La institución del usuario debe ser la dueña del catálogo de destino (UNAB).
        return bool(u.organizacion) and u.organizacion.slug.lower() == _sigla_destino().lower()


def _sigla_destino() -> str:
    c = Carrera.objects.filter(universidad__es_destino=True).select_related("universidad").first()
    return c.universidad.sigla if c else ""


def _asig(a: Asignatura | None) -> dict | None:
    if a is None:
        return None
    return {
        "id": a.pk,
        "codigo": a.codigo,
        "nombre": a.nombre,
        "semestre": a.semestre,
        "creditos": a.creditos,
        "carrera": a.carrera.nombre,
        "universidad": a.carrera.universidad.sigla,
    }


def _resumen_solicitud(s: Solicitud) -> dict:
    return {
        "folio": s.folio,
        "estado": s.estado,
        "estado_texto": s.get_estado_display(),
        "postulante": f"{s.nombres} {s.apellidos}",
        "carrera_destino": s.carrera_destino.nombre,
        "carrera_destino_slug": s.carrera_destino.slug,
        "origen": str(s.carrera_origen) if s.carrera_origen else s.institucion_origen_texto,
        "creada_en": s.creada_en,
        "revisor": (s.revisor.get_full_name() or s.revisor.email) if s.revisor else None,
        "resumen": s.resumen,
    }


def _registrar_precedente(item: Item, usuario) -> None:
    """Toda decisión sobre una asignatura de catálogo queda como precedente trazable."""
    destino = item.asignatura_destino_final or item.asignatura_destino
    if not (item.asignatura_origen_id and destino):
        return
    estado = Equivalencia.Estado.APROBADA if item.decision == Item.Decision.APROBADA else Equivalencia.Estado.RECHAZADA
    Equivalencia.objects.update_or_create(
        origen_id=item.asignatura_origen_id,
        destino=destino,
        defaults={
            "estado": estado,
            "puntaje": item.puntaje,
            "decidida_por": usuario,
            "decidida_en": timezone.now(),
            "nota": f"{'Aprobada' if estado == Equivalencia.Estado.APROBADA else 'Rechazada'} "
            f"en solicitud {item.solicitud.folio}",
        },
    )


class BandejaView(GestionView):
    permission_classes = [EsGestorConvalidacion]

    @extend_schema(
        summary="Bandeja de solicitudes de convalidación",
        parameters=[OpenApiParameter("estado", str), OpenApiParameter("carrera", str), OpenApiParameter("q", str)],
    )
    def get(self, request):
        qs = Solicitud.objects.select_related("carrera_destino", "carrera_origen__universidad", "revisor")
        if estado := request.query_params.get("estado"):
            qs = qs.filter(estado=estado)
        if carrera := request.query_params.get("carrera"):
            qs = qs.filter(carrera_destino__slug=carrera)
        if q := (request.query_params.get("q") or "").strip():
            qs = qs.filter(
                Q(folio__icontains=q)
                | Q(nombres__icontains=q)
                | Q(apellidos__icontains=q)
                | Q(documento__icontains=q)
                | Q(correo__icontains=q)
            )
        totales = {e: Solicitud.objects.filter(estado=e).count() for e, _ in Solicitud.Estado.choices}
        return Response({"totales": totales, "solicitudes": [_resumen_solicitud(s) for s in qs[:200]]})


class DetalleSolicitudView(GestionView):
    permission_classes = [EsGestorConvalidacion]

    @extend_schema(summary="Detalle de una solicitud con sus asignaturas")
    def get(self, request, folio):
        s = get_object_or_404(
            Solicitud.objects.select_related("carrera_destino", "carrera_origen__universidad"), folio=folio.upper()
        )
        items = s.items.select_related(
            "asignatura_origen__carrera__universidad",
            "asignatura_destino__carrera__universidad",
            "asignatura_destino_final__carrera__universidad",
        )
        destino = s.carrera_destino.asignaturas.filter(generica=False).order_by("semestre", "nombre")
        return Response(
            {
                **_resumen_solicitud(s),
                "postulante_detalle": {
                    "documento": f"{s.get_tipo_documento_display()} {s.documento}",
                    "correo": s.correo,
                    "telefono": s.telefono,
                },
                "observaciones": s.observaciones,
                "certificado_verificacion": s.certificado_verificacion,
                "items": [
                    {
                        "id": i.pk,
                        "asignatura_origen": i.asignatura_origen_nombre,
                        "origen_catalogo": _asig(i.asignatura_origen),
                        "nota": float(i.nota) if i.nota is not None else None,
                        "aprobada_en_origen": i.aprobada_en_origen,
                        "sugerida": _asig(i.asignatura_destino),
                        "puntaje": i.puntaje,
                        "estado_sugerido": i.estado_sugerido,
                        "estado_sugerido_texto": i.get_estado_sugerido_display(),
                        "fuente_sugerencia": i.fuente_sugerencia,
                        "decision": i.decision,
                        "final": _asig(i.asignatura_destino_final),
                    }
                    for i in items
                ],
                "asignaturas_destino": [
                    {"id": a.pk, "codigo": a.codigo, "nombre": a.nombre, "semestre": a.semestre} for a in destino
                ],
            }
        )


class DecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=Item.Decision.choices)
    asignatura_destino_final = serializers.IntegerField(required=False, allow_null=True)


class DecisionItemView(GestionView):
    permission_classes = [EsGestorConvalidacion]

    @extend_schema(summary="Aprobar, rechazar o dejar pendiente una asignatura", request=DecisionSerializer)
    def post(self, request, folio, item_id):
        s = get_object_or_404(Solicitud, folio=folio.upper())
        if s.estado in CERRADAS:
            return Response({"detail": "La solicitud ya está cerrada."}, status=status.HTTP_409_CONFLICT)
        item = get_object_or_404(Item, pk=item_id, solicitud=s)
        entrada = DecisionSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        d = entrada.validated_data
        final = None
        if d["decision"] == Item.Decision.APROBADA:
            final_id = d.get("asignatura_destino_final") or item.asignatura_destino_id
            final = Asignatura.objects.filter(pk=final_id, carrera=s.carrera_destino).first()
            if final is None:
                return Response(
                    {"asignatura_destino_final": "Elige una asignatura de la carrera de destino."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        with transaction.atomic():
            item.decision = d["decision"]
            item.asignatura_destino_final = final
            item.save(update_fields=["decision", "asignatura_destino_final"])
            if item.decision != Item.Decision.PENDIENTE:
                _registrar_precedente(item, request.user)
            s.revisor = s.revisor or request.user
            if s.estado == Solicitud.Estado.RECIBIDA:
                s.estado = Solicitud.Estado.EN_REVISION
            s.save(update_fields=["revisor", "estado", "actualizada_en"])
        auditar(request._request, "convalidacion_decision", folio=s.folio, item=item.pk, decision=item.decision)
        return Response({"id": item.pk, "decision": item.decision, "final": _asig(final), "resumen": s.resumen})


class AceptarSugeridasView(GestionView):
    permission_classes = [EsGestorConvalidacion]

    @extend_schema(summary="Aprobar de una vez las sugerencias «Convalidable» aprobadas en origen")
    def post(self, request, folio):
        s = get_object_or_404(Solicitud, folio=folio.upper())
        if s.estado in CERRADAS:
            return Response({"detail": "La solicitud ya está cerrada."}, status=status.HTTP_409_CONFLICT)
        n = 0
        with transaction.atomic():
            for item in s.items.filter(
                estado_sugerido=Item.Sugerencia.CONVALIDABLE,
                decision=Item.Decision.PENDIENTE,
                asignatura_destino__isnull=False,
            ).exclude(aprobada_en_origen=False):
                item.decision = Item.Decision.APROBADA
                item.asignatura_destino_final = item.asignatura_destino
                item.save(update_fields=["decision", "asignatura_destino_final"])
                _registrar_precedente(item, request.user)
                n += 1
            s.revisor = s.revisor or request.user
            s.estado = Solicitud.Estado.EN_REVISION
            s.save(update_fields=["revisor", "estado", "actualizada_en"])
        return Response({"aprobados": n, "resumen": s.resumen})


class ResolverSerializer(serializers.Serializer):
    estado = serializers.ChoiceField(choices=[Solicitud.Estado.RESUELTA, Solicitud.Estado.DESCARTADA])
    observaciones = serializers.CharField(required=False, allow_blank=True, max_length=4000)


class ResolverSolicitudView(GestionView):
    permission_classes = [EsGestorConvalidacion]

    @extend_schema(summary="Cerrar la solicitud y avisar al postulante por correo", request=ResolverSerializer)
    def post(self, request, folio):
        s = get_object_or_404(Solicitud.objects.select_related("carrera_destino"), folio=folio.upper())
        if s.estado in CERRADAS:
            return Response({"detail": "La solicitud ya está cerrada."}, status=status.HTTP_409_CONFLICT)
        entrada = ResolverSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        d = entrada.validated_data
        pendientes = s.items.filter(decision=Item.Decision.PENDIENTE).count()
        if d["estado"] == Solicitud.Estado.RESUELTA and pendientes:
            return Response(
                {"detail": f"Quedan {pendientes} asignatura(s) sin decidir."}, status=status.HTTP_400_BAD_REQUEST
            )
        s.estado = d["estado"]
        s.observaciones = d.get("observaciones", s.observaciones)
        s.revisor = s.revisor or request.user
        s.save(update_fields=["estado", "observaciones", "revisor", "actualizada_en"])
        aprobadas = [
            f"  · {i.asignatura_origen_nombre} → {i.asignatura_destino_final}"
            for i in s.items.filter(decision=Item.Decision.APROBADA).select_related("asignatura_destino_final")
        ]
        rechazadas = [f"  · {i.asignatura_origen_nombre}" for i in s.items.filter(decision=Item.Decision.RECHAZADA)]
        if s.estado == Solicitud.Estado.RESUELTA:
            cuerpo = (
                f"Hola {s.nombres}:\n\nLa Dirección de Carrera de {s.carrera_destino.nombre} resolvió tu solicitud "
                f"{s.folio}.\n\nConvalidadas ({len(aprobadas)}):\n"
                + ("\n".join(aprobadas) or "  (ninguna)")
                + f"\n\nNo convalidadas ({len(rechazadas)}):\n"
                + ("\n".join(rechazadas) or "  (ninguna)")
                + (f"\n\nObservaciones:\n{s.observaciones}" if s.observaciones else "")
                + "\n\nPuedes revisar el detalle con tu folio y correo en la Suite."
            )
        else:
            cuerpo = f"Hola {s.nombres}:\n\nTu solicitud {s.folio} fue cerrada sin resolución." + (
                f"\n\nMotivo:\n{s.observaciones}" if s.observaciones else ""
            )
        send_mail(f"Resultado de tu solicitud de convalidación {s.folio}", cuerpo, None, [s.correo], fail_silently=True)
        auditar(request._request, "convalidacion_resuelta", folio=s.folio, estado=s.estado)
        return Response(_resumen_solicitud(s))


# ── Base de equivalencias ─────────────────────────────────────────────


def _equivalencia(e: Equivalencia) -> dict:
    return {
        "id": e.pk,
        "origen": _asig(e.origen),
        "destino": _asig(e.destino),
        "estado": e.estado,
        "estado_texto": e.get_estado_display(),
        "puntaje": e.puntaje,
        "criterio": e.nota,
        "decidida_por": (e.decidida_por.get_full_name() or e.decidida_por.email) if e.decidida_por else None,
        "decidida_en": e.decidida_en,
    }


class EquivalenciasView(GestionView):
    permission_classes = [EsGestorConvalidacion]

    @extend_schema(
        summary="Buscar en la base de equivalencias por código o nombre de la asignatura de origen",
        parameters=[OpenApiParameter("q", str, required=True), OpenApiParameter("carrera_destino", str)],
    )
    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        if len(q) < 2:
            return Response({"q": q, "asignaturas": []})
        destino_slug = request.query_params.get("carrera_destino") or ""
        carrera_destino = Carrera.objects.filter(slug=destino_slug, universidad__es_destino=True).first()
        origenes = (
            Asignatura.objects.filter(carrera__universidad__es_destino=False)
            .filter(Q(codigo__iexact=q) | Q(codigo__istartswith=q) | Q(nombre__icontains=q))
            .select_related("carrera__universidad")
            .order_by("carrera__universidad__sigla", "nombre")[:25]
        )
        salida = []
        for o in origenes:
            eqs = Equivalencia.objects.filter(origen=o).select_related("destino__carrera__universidad", "decidida_por")
            if carrera_destino:
                eqs = eqs.filter(destino__carrera=carrera_destino)
            fila = {"origen": _asig(o), "equivalencias": [_equivalencia(e) for e in eqs], "sugerencia": None}
            # Sin precedente aprobado: se muestra la sugerencia automática, marcada como tal.
            if carrera_destino and not any(e.estado == Equivalencia.Estado.APROBADA for e in eqs):
                mejor = servicio.sugerir(carrera_destino, [{"nombre": o.nombre, "texto": o.contenidos}])[0]["mejor"]
                fila["sugerencia"] = mejor
            salida.append(fila)
        return Response({"q": q, "asignaturas": salida})


class NuevaEquivalenciaSerializer(serializers.Serializer):
    origen = serializers.PrimaryKeyRelatedField(
        queryset=Asignatura.objects.filter(carrera__universidad__es_destino=False)
    )
    destino = serializers.PrimaryKeyRelatedField(
        queryset=Asignatura.objects.filter(carrera__universidad__es_destino=True)
    )
    estado = serializers.ChoiceField(choices=[Equivalencia.Estado.APROBADA, Equivalencia.Estado.RECHAZADA])
    criterio = serializers.CharField(max_length=300)


class RegistrarEquivalenciaView(GestionView):
    permission_classes = [EsGestorConvalidacion]

    @extend_schema(summary="Registrar o corregir una equivalencia a mano", request=NuevaEquivalenciaSerializer)
    def post(self, request):
        entrada = NuevaEquivalenciaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        d = entrada.validated_data
        e, creada = Equivalencia.objects.update_or_create(
            origen=d["origen"],
            destino=d["destino"],
            defaults={
                "estado": d["estado"],
                "nota": d["criterio"],
                "decidida_por": request.user,
                "decidida_en": timezone.now(),
            },
        )
        auditar(request._request, "convalidacion_equivalencia", equivalencia=e.pk, estado=e.estado)
        return Response(_equivalencia(e), status=status.HTTP_201_CREATED if creada else status.HTTP_200_OK)
