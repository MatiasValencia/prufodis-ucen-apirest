from collections.abc import Mapping

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers
from .models import *

class EstudianteSerializer(serializers.ModelSerializer):
    fotografia = serializers.ImageField(required=False, allow_null=True)

    class Meta:
        model = Estudiante
        fields = '__all__'
        extra_kwargs = {
            field: {
                "error_messages": {
                    "blank": REQUIRED_FIELD_ERROR,
                    "null": REQUIRED_FIELD_ERROR,
                    "required": REQUIRED_FIELD_ERROR,
                }
            }
            for field in (
                "nombres",
                "primerApellido",
                "segundoApellido",
                "rut",
                "apoderado",
                "telefono",
            )
        }

    def create(self, validated_data):
        if validated_data.get("fotografia") is None:
            validated_data.pop("fotografia", None)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        clear_photo = validated_data.pop("fotografia", serializers.empty) is None
        if clear_photo and instance.fotografia:
            instance.fotografia.delete(save=False)

        instance = super().update(instance, validated_data)
        if clear_photo:
            instance.fotografia = ""
            instance.save(update_fields=["fotografia"])
        return instance


class DocumentoEstudianteSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(max_length=150, required=True, allow_blank=False)
    archivo = serializers.FileField(
        use_url=False,
        max_length=100,
        validators=DocumentoEstudiante._meta.get_field("archivo").validators,
    )

    class Meta:
        model = DocumentoEstudiante
        fields = "__all__"

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["archivo"] = instance.archivo.name.rsplit("/", 1)[-1]
        return representation


class AsignaturaSerializer(serializers.ModelSerializer):
    profesores = serializers.SerializerMethodField()
    estudiantes = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Estudiante.objects.all(),
        required=False,
    )

    class Meta:
        model = Asignatura
        fields = '__all__'
        read_only_fields = ("profesores",)

    def get_profesores(self, asignatura):
        return [
            {
                "id": perfil.usuario_id,
                "nombre": (
                    perfil.usuario.get_full_name()
                    or perfil.usuario.username
                ),
            }
            for perfil in asignatura.profesores.select_related("usuario").all()
        ]

    def to_internal_value(self, data):
        if (
            isinstance(data, Mapping)
            and data.get("estudiantes", serializers.empty) is None
        ):
            data = data.copy()
            data["estudiantes"] = []

        return super().to_internal_value(data)

    def validate(self, attrs):
        asignatura = self.instance or Asignatura()
        for campo in ("cantidadNotas", "porcentajeNotas"):
            if campo in attrs:
                setattr(asignatura, campo, attrs[campo])

        try:
            asignatura.clean()
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.message_dict) from error

        return attrs

class DocumentoAsignaturaSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(max_length=150, required=True)

    class Meta:
        model = DocumentoAsignatura
        fields = "__all__"

class AsistenciaSerializer(serializers.ModelSerializer):
    class EstudianteAsistenciaInputSerializer(serializers.Serializer):
        estudiante = serializers.PrimaryKeyRelatedField(
            queryset=Estudiante.objects.all()
        )
        presente = serializers.BooleanField()

    estudiantes = EstudianteAsistenciaInputSerializer(
        many=True,
        required=False,
        write_only=True,
    )

    horaInicio = serializers.TimeField(
        format="%I:%M %p",
        input_formats=["iso-8601", "%I:%M %p"],
        style={"input_type": "text", "placeholder": "hh:mm AM/PM"},
    )
    horaFin = serializers.TimeField(
        format="%I:%M %p",
        input_formats=["iso-8601", "%I:%M %p"],
        style={"input_type": "text", "placeholder": "hh:mm AM/PM"},
    )

    class Meta:
        model = Asistencia
        fields = '__all__'

    def validate(self, attrs):
        asistencia = self.instance or Asistencia()
        for campo in ("horaInicio", "horaFin"):
            if campo in attrs:
                setattr(asistencia, campo, attrs[campo])

        try:
            asistencia.clean()
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.message_dict) from error

        asignatura = attrs.get("asignatura")
        if asignatura is None and self.instance is not None:
            asignatura = self.instance.asignatura
        estudiantes = attrs.get("estudiantes", [])
        if any(
            asignatura is None
            or not asignatura.estudiantes.filter(pk=item["estudiante"].pk).exists()
            for item in estudiantes
        ):
            raise serializers.ValidationError({
                "estudiantes": "Solo se puede marcar asistencia a alumnos de la asignatura."
            })

        return attrs

    def create(self, validated_data):
        estudiantes = validated_data.pop("estudiantes", [])
        with transaction.atomic():
            asistencia = Asistencia.objects.create(**validated_data)
            AsistenciaEstudiante.objects.bulk_create(
                [
                    AsistenciaEstudiante(
                        asistencia=asistencia,
                        estudiante=item["estudiante"],
                        presente=item["presente"],
                    )
                    for item in estudiantes
                ]
            )
        return asistencia

    def update(self, instance, validated_data):
        estudiantes = validated_data.pop("estudiantes", serializers.empty)
        with transaction.atomic():
            for field, value in validated_data.items():
                setattr(instance, field, value)
            instance.save()

            if estudiantes is not serializers.empty:
                AsistenciaEstudiante.objects.filter(asistencia=instance).delete()
                AsistenciaEstudiante.objects.bulk_create(
                    [
                        AsistenciaEstudiante(
                            asistencia=instance,
                            estudiante=item["estudiante"],
                            presente=item["presente"],
                        )
                        for item in estudiantes
                    ]
                )
        return instance

class AsistenciaEstudianteSerializer(serializers.ModelSerializer):
    class Meta:
        model = AsistenciaEstudiante
        fields = '__all__'

class TipoCompetenciaSerializer(serializers.ModelSerializer):
    class Meta:
        model = TipoCompetencia
        fields = '__all__'

class CompetenciaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Competencia
        fields = '__all__'

class EvaluacionesSerializer(serializers.ModelSerializer):
    class Meta:
        model = Evaluaciones
        fields = '__all__'
        validators = []

    def validate(self, attrs):
        evaluacion = self.instance or Evaluaciones()
        for campo in ("nota", "asignatura", "estudiante", "numero"):
            if campo in attrs:
                setattr(evaluacion, campo, attrs[campo])

        try:
            evaluacion.clean()
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.message_dict) from error

        return attrs
