import mimetypes

from django.http import FileResponse
from .models import *
from .serializers import *
from rest_framework import viewsets
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError as APIValidationError,
)
from rest_framework.permissions import BasePermission, IsAuthenticated, SAFE_METHODS
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.decorators import action
from prufodis_usuarios.models import Usuario
from prufodis_usuarios.permissions import (
    AsignaturaPermission,
    PERMISSION_DENIED_MESSAGE,
    RolRequiredPermission,
    get_user_profile,
)


class RolViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, RolRequiredPermission]
    required_role = None
    read_roles = (
        Usuario.Rol.ADMINISTRADOR,
        Usuario.Rol.PROFESOR,
        Usuario.Rol.PSICOLOGO,
        Usuario.Rol.CONSULTA,
    )


class ProfesorAsignaturaViewSet(RolViewSet):
    required_role = Usuario.Rol.PROFESOR

    def get_asignatura_ids(self):
        return self.request.usuario_perfil.asignaturas.values_list(
            "pk",
            flat=True,
        )

    def ensure_assigned_subject(self, asignatura):
        if asignatura is None or not self.request.usuario_perfil.asignaturas.filter(
            pk=asignatura.pk
        ).exists():
            raise PermissionDenied(PERMISSION_DENIED_MESSAGE)

    def perform_create(self, serializer):
        self.validate_write_scope(serializer.validated_data)
        serializer.save()

    def perform_update(self, serializer):
        self.validate_write_scope(
            serializer.validated_data,
            instance=serializer.instance,
        )
        serializer.save()

    def belongs_to_assigned_subject(self, obj):
        raise NotImplementedError

    def validate_write_scope(self, data, instance=None):
        raise NotImplementedError


class EstudianteViewSet(RolViewSet):
    queryset = Estudiante.objects.all()
    serializer_class = EstudianteSerializer
    required_role = Usuario.Rol.ADMINISTRADOR
    filterset_fields = (
        "nombres",
        "primerApellido",
        "segundoApellido",
        "rut",
        "apoderado",
        "telefono",
    )
    search_fields = (
        "nombres",
        "primerApellido",
        "segundoApellido",
        "rut",
        "apoderado",
        "telefono",
    )


class DocumentoEstudiantePermission(BasePermission):
    write_roles = (Usuario.Rol.ADMINISTRADOR, Usuario.Rol.PSICOLOGO)

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False

        perfil = get_user_profile(request.user)
        if perfil is None:
            raise PermissionDenied(PERMISSION_DENIED_MESSAGE)

        request.usuario_perfil = perfil
        if request.method in SAFE_METHODS or perfil.rol in self.write_roles:
            return True
        raise PermissionDenied(PERMISSION_DENIED_MESSAGE)

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS or request.usuario_perfil.rol in self.write_roles:
            return True
        raise PermissionDenied(PERMISSION_DENIED_MESSAGE)


class DocumentoEstudianteViewSet(RolViewSet):
    queryset = DocumentoEstudiante.objects.all()
    serializer_class = DocumentoEstudianteSerializer
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsAuthenticated, DocumentoEstudiantePermission]
    search_fields = (
        "nombre",
        "archivo",
        "estudiante__nombres",
        "estudiante__primerApellido",
        "estudiante__segundoApellido",
    )
    filterset_fields = ("estudiante", "fechaSubida")

    def get_queryset(self):
        queryset = super().get_queryset()
        estudiante_id = self.request.query_params.get("estudiante")
        if estudiante_id is None:
            return queryset

        try:
            estudiante_id = int(estudiante_id)
        except ValueError as error:
            raise APIValidationError({
                "estudiante": "Debe ser un identificador válido."
            }) from error

        return queryset.filter(estudiante_id=estudiante_id)

    @action(detail=True, methods=["get"], url_path="descargar")
    def descargar(self, request, pk=None):
        documento = self.get_object()
        filename = documento.archivo.name.rsplit("/", 1)[-1]
        content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        return FileResponse(
            documento.archivo.open("rb"),
            as_attachment=True,
            filename=filename,
            content_type=content_type,
        )


class AsignaturaViewSet(RolViewSet):
    queryset = Asignatura.objects.all()
    serializer_class = AsignaturaSerializer
    permission_classes = [IsAuthenticated, AsignaturaPermission]
    filterset_fields = ("nombre", "cantidadNotas", "estudiantes")
    search_fields = ("nombre",)

    def get_queryset(self):
        queryset = super().get_queryset()
        if (
            self.action == "list"
            and self.request.usuario_perfil.rol == Usuario.Rol.PROFESOR
        ):
            asignatura_ids = self.request.usuario_perfil.asignaturas.values_list(
                "pk",
                flat=True,
            )
            return queryset.filter(pk__in=asignatura_ids)
        return queryset

    def update(self, request, *args, **kwargs):
        if request.usuario_perfil.rol == Usuario.Rol.PROFESOR:
            if set(request.data) - {"estudiantes"}:
                raise PermissionDenied(PERMISSION_DENIED_MESSAGE)
            kwargs["partial"] = True
        return super().update(request, *args, **kwargs)


class DocumentoAsignaturaPermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False

        perfil = get_user_profile(request.user)
        if perfil is None:
            raise PermissionDenied(PERMISSION_DENIED_MESSAGE)

        request.usuario_perfil = perfil
        if request.method in SAFE_METHODS:
            return True
        if perfil.rol != Usuario.Rol.PROFESOR:
            raise PermissionDenied(PERMISSION_DENIED_MESSAGE)
        return True

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        if not request.usuario_perfil.asignaturas.filter(
            pk=obj.asignatura_id
        ).exists():
            raise PermissionDenied(PERMISSION_DENIED_MESSAGE)
        return True


class DocumentoAsignaturaViewSet(ProfesorAsignaturaViewSet):
    queryset = DocumentoAsignatura.objects.all()
    serializer_class = DocumentoAsignaturaSerializer
    permission_classes = [IsAuthenticated, DocumentoAsignaturaPermission]
    parser_classes = [MultiPartParser, FormParser]
    filterset_fields = ("asignatura", "fechaSubida")
    search_fields = ("nombre", "archivo", "asignatura__nombre")

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action != "list":
            return super().get_queryset()

        asignatura_id = self.request.query_params.get("asignatura")
        if asignatura_id is None:
            return queryset

        try:
            asignatura_id = int(asignatura_id)
        except ValueError as error:
            raise APIValidationError({
                "asignatura": "Debe ser un identificador válido."
            }) from error

        return queryset.filter(asignatura_id=asignatura_id)

    def validate_write_scope(self, data, instance=None):
        asignatura = data.get(
            "asignatura",
            instance.asignatura if instance is not None else None,
        )
        self.ensure_assigned_subject(asignatura)

    def belongs_to_assigned_subject(self, obj):
        return self.request.usuario_perfil.asignaturas.filter(
            pk=obj.asignatura_id
        ).exists()

    @action(detail=True, methods=["get"], url_path="descargar")
    def descargar(self, request, pk=None):
        recurso = self.get_object()
        filename = recurso.archivo.name.rsplit("/", 1)[-1]
        content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        return FileResponse(
            recurso.archivo.open("rb"),
            as_attachment=True,
            filename=filename,
            content_type=content_type,
        )


class AsistenciaViewSet(ProfesorAsignaturaViewSet):
    queryset = Asistencia.objects.all()
    serializer_class = AsistenciaSerializer
    filterset_fields = ("asignatura", "fecha", "horaInicio", "horaFin")
    search_fields = ("asignatura__nombre", "estudiantes__nombres")

    def get_queryset(self):
        queryset = super().get_queryset()
        if (
            self.action == "list"
            and self.request.usuario_perfil.rol == Usuario.Rol.PROFESOR
        ):
            return queryset.filter(asignatura_id__in=self.get_asignatura_ids())
        return queryset

    def validate_write_scope(self, data, instance=None):
        asignatura = data.get(
            "asignatura",
            instance.asignatura if instance is not None else None,
        )
        self.ensure_assigned_subject(asignatura)

    def belongs_to_assigned_subject(self, obj):
        return self.request.usuario_perfil.asignaturas.filter(
            pk=obj.asignatura_id
        ).exists()


class AsistenciaEstudianteViewSet(ProfesorAsignaturaViewSet):
    queryset = AsistenciaEstudiante.objects.all()
    serializer_class = AsistenciaEstudianteSerializer
    filterset_fields = ("asistencia", "estudiante", "presente")
    search_fields = (
        "asistencia__asignatura__nombre",
        "estudiante__nombres",
        "estudiante__primerApellido",
        "estudiante__segundoApellido",
    )

    def get_queryset(self):
        queryset = super().get_queryset()
        if (
            self.action == "list"
            and self.request.usuario_perfil.rol == Usuario.Rol.PROFESOR
        ):
            return queryset.filter(
                asistencia__asignatura_id__in=self.get_asignatura_ids()
            )
        return queryset

    def validate_write_scope(self, data, instance=None):
        asistencia = data.get(
            "asistencia",
            instance.asistencia if instance is not None else None,
        )
        estudiante = data.get(
            "estudiante",
            instance.estudiante if instance is not None else None,
        )
        asignatura = asistencia.asignatura if asistencia is not None else None
        self.ensure_assigned_subject(asignatura)
        if estudiante is None or not asignatura.estudiantes.filter(
            pk=estudiante.pk
        ).exists():
            raise PermissionDenied(PERMISSION_DENIED_MESSAGE)

    def belongs_to_assigned_subject(self, obj):
        return (
            self.request.usuario_perfil.asignaturas.filter(
                pk=obj.asistencia.asignatura_id
            ).exists()
            and obj.asistencia.asignatura.estudiantes.filter(
                pk=obj.estudiante_id
            ).exists()
        )


class TipoCompetenciaViewSet(RolViewSet):
    queryset = TipoCompetencia.objects.all()
    serializer_class = TipoCompetenciaSerializer
    required_role = Usuario.Rol.PSICOLOGO
    filterset_fields = ("nombreTipoCompetencia",)
    search_fields = ("nombreTipoCompetencia",)


class CompetenciaViewSet(RolViewSet):
    queryset = Competencia.objects.all()
    serializer_class = CompetenciaSerializer
    required_role = Usuario.Rol.PSICOLOGO
    filterset_fields = ("tipoCompetencia", "estudiante")
    search_fields = (
        "nombreCompetencia",
        "descripcion",
        "tipoCompetencia__nombreTipoCompetencia",
        "estudiante__nombres",
        "estudiante__primerApellido",
        "estudiante__segundoApellido",
    )


class EvaluacionesViewSet(ProfesorAsignaturaViewSet):
    queryset = Evaluaciones.objects.all()
    serializer_class = EvaluacionesSerializer
    filterset_fields = ("asignatura", "estudiante", "nota")
    search_fields = (
        "asignatura__nombre",
        "estudiante__nombres",
        "estudiante__primerApellido",
        "estudiante__segundoApellido",
    )

    def get_queryset(self):
        queryset = super().get_queryset()
        if (
            self.action == "list"
            and self.request.usuario_perfil.rol == Usuario.Rol.PROFESOR
        ):
            return queryset.filter(asignatura_id__in=self.get_asignatura_ids())
        return queryset

    def validate_write_scope(self, data, instance=None):
        asignatura = data.get(
            "asignatura",
            instance.asignatura if instance is not None else None,
        )
        estudiante = data.get(
            "estudiante",
            instance.estudiante if instance is not None else None,
        )
        self.ensure_assigned_subject(asignatura)
        if estudiante is None or not asignatura.estudiantes.filter(
            pk=estudiante.pk
        ).exists():
            raise PermissionDenied(PERMISSION_DENIED_MESSAGE)

    def belongs_to_assigned_subject(self, obj):
        return (
            self.request.usuario_perfil.asignaturas.filter(
                pk=obj.asignatura_id
            ).exists()
            and obj.asignatura.estudiantes.filter(pk=obj.estudiante_id).exists()
        )
