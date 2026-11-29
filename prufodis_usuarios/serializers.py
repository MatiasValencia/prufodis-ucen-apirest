import uuid

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from prufodis.models import Asignatura

from .models import Usuario


User = get_user_model()


class UsuarioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Usuario
        fields = "__all__"

    def validate(self, attrs):
        perfil = self.instance or Usuario()
        rol = attrs.get("rol", perfil.rol)
        if "asignaturas" in attrs:
            asignaturas = attrs["asignaturas"]
        elif self.instance is not None and self.instance.pk:
            asignaturas = self.instance.asignaturas.all()
        else:
            asignaturas = ()

        tiene_asignaturas = bool(asignaturas)
        if rol == Usuario.Rol.PROFESOR and not tiene_asignaturas:
            raise serializers.ValidationError({
                "asignaturas": (
                    "Todo profesor debe tener al menos una asignatura asignada."
                )
            })
        if rol != Usuario.Rol.PROFESOR and tiene_asignaturas:
            raise serializers.ValidationError({
                "asignaturas": "Solo los profesores pueden tener asignaturas."
            })

        return attrs


class ManagedUserSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    email = serializers.EmailField()
    firstName = serializers.CharField(
        source="first_name",
        max_length=150,
        allow_blank=True,
    )
    lastName = serializers.CharField(
        source="last_name",
        max_length=150,
        allow_blank=True,
    )
    role = serializers.ChoiceField(choices=Usuario.Rol.choices)
    asignaturas = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Asignatura.objects.all(),
        required=False,
    )
    password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=False,
        trim_whitespace=False,
    )
    isSuperuser = serializers.BooleanField(read_only=True)

    def to_representation(self, user):
        profile = Usuario.objects.filter(usuario=user).first()
        return {
            "id": user.pk,
            "email": user.email,
            "firstName": user.first_name,
            "lastName": user.last_name,
            "role": (
                profile.rol
                if profile is not None
                else Usuario.Rol.ADMINISTRADOR
                if user.is_superuser
                else Usuario.Rol.CONSULTA
            ),
            "asignaturas": (
                list(profile.asignaturas.values_list("pk", flat=True))
                if profile is not None
                else []
            ),
            "isSuperuser": user.is_superuser,
        }

    def validate(self, attrs):
        email = attrs.get(
            "email",
            self.instance.email if self.instance is not None else "",
        )
        if "email" in attrs:
            email = email.strip().lower()
            attrs["email"] = email
        email_users = User.objects.filter(email__iexact=email)
        if self.instance is not None:
            email_users = email_users.exclude(pk=self.instance.pk)
        if email_users.exists():
            raise serializers.ValidationError({
                "email": "Ese correo electrónico ya está asociado a otra cuenta."
            })

        current_profile = (
            Usuario.objects.filter(usuario=self.instance).first()
            if self.instance is not None
            else None
        )
        role = attrs.get(
            "role",
            current_profile.rol
            if current_profile is not None
            else Usuario.Rol.ADMINISTRADOR
            if self.instance is not None and self.instance.is_superuser
            else Usuario.Rol.CONSULTA,
        )
        subjects = attrs.get("asignaturas")
        if subjects is None:
            subjects = (
                current_profile.asignaturas.all()
                if current_profile is not None
                else ()
            )

        if role == Usuario.Rol.PROFESOR and not subjects:
            raise serializers.ValidationError({
                "asignaturas": (
                    "Todo profesor debe tener al menos una asignatura asignada."
                )
            })
        if role != Usuario.Rol.PROFESOR and subjects:
            raise serializers.ValidationError({
                "asignaturas": "Solo los profesores pueden tener asignaturas."
            })

        password = attrs.get("password")
        if self.instance is None and password is None:
            raise serializers.ValidationError({
                "password": "La contraseña es obligatoria para crear una cuenta."
            })
        if password is not None:
            candidate = User(
                username=(
                    self.instance.username
                    if self.instance is not None
                    else uuid.uuid4().hex
                ),
                email=email,
                first_name=attrs.get(
                    "first_name",
                    self.instance.first_name if self.instance is not None else "",
                ),
                last_name=attrs.get(
                    "last_name",
                    self.instance.last_name if self.instance is not None else "",
                ),
            )
            try:
                validate_password(password, candidate)
            except DjangoValidationError as error:
                raise serializers.ValidationError({
                    "password": error.messages
                }) from error

        if self.instance is not None and self.instance.is_superuser:
            raise serializers.ValidationError(
                "Las cuentas superusuario se administran desde Django Administration."
            )

        request = self.context.get("request")
        if (
            self.instance is not None
            and request is not None
            and request.user.pk == self.instance.pk
        ):
            raise serializers.ValidationError(
                "Usa la configuración de usuario para editar tu propia cuenta."
            )

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        subjects = validated_data.pop("asignaturas", [])
        password = validated_data.pop("password")
        role = validated_data.pop("role")
        user = User.objects.create_user(
            username=uuid.uuid4().hex,
            password=password,
            **validated_data,
        )
        profile = Usuario.objects.create(usuario=user, rol=role)
        profile.asignaturas.set(subjects)
        return user

    @transaction.atomic
    def update(self, instance, validated_data):
        subjects = validated_data.pop("asignaturas", None)
        role = validated_data.pop("role", None)
        password = validated_data.pop("password", None)

        for field in ("email", "first_name", "last_name"):
            if field in validated_data:
                setattr(instance, field, validated_data[field])
        if password is not None:
            instance.set_password(password)
        instance.save()

        default_role = (
            Usuario.Rol.ADMINISTRADOR
            if instance.is_superuser
            else Usuario.Rol.CONSULTA
        )
        profile, _ = Usuario.objects.get_or_create(
            usuario=instance,
            defaults={"rol": role or default_role},
        )
        if role is not None:
            profile.rol = role
            profile.save(update_fields=["rol"])
        if subjects is not None:
            profile.asignaturas.set(subjects)
        return instance
