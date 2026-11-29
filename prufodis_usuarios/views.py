import json
import secrets
import uuid

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth import update_session_auth_hash
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import HttpResponseNotFound, JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied

from .models import Usuario
from .permissions import RolRequiredPermission, get_user_profile
from .serializers import ManagedUserSerializer, UsuarioSerializer


User = get_user_model()


def _profile_data(user):
    profile = get_user_profile(user)
    if profile is None:
        return None

    return {
        "id": user.pk,
        "email": user.email,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "role": profile.rol,
    }


def _request_data(request):
    try:
        data = json.loads(request.body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None

    return data if isinstance(data, dict) else None


@require_GET
@ensure_csrf_cookie
def csrf_token(request):
    return JsonResponse({"csrfToken": get_token(request)})


@require_POST
@csrf_protect
def bootstrap_admin(request):
    configured_token = settings.DJANGO_ADMIN_BOOTSTRAP_TOKEN
    provided_token = request.headers.get("X-Admin-Bootstrap-Token", "")
    if len(configured_token) < 32:
        return HttpResponseNotFound()
    if not provided_token or not secrets.compare_digest(
        provided_token,
        configured_token,
    ):
        return JsonResponse({"detail": "Token de recuperación no válido."}, status=403)

    data = _request_data(request)
    if data is None:
        return JsonResponse({"detail": "El cuerpo debe ser un objeto JSON."}, status=400)

    email = data.get("email")
    password = data.get("password")
    first_name = data.get("firstName", "")
    last_name = data.get("lastName", "")
    if (
        not isinstance(email, str)
        or not isinstance(password, str)
        or not isinstance(first_name, str)
        or not isinstance(last_name, str)
    ):
        return JsonResponse({"detail": "Los datos de la cuenta no son válidos."}, status=400)

    email = email.strip().lower()
    first_name = first_name.strip()
    last_name = last_name.strip()
    if len(first_name) > 150 or len(last_name) > 150:
        return JsonResponse(
            {"detail": "El nombre y apellido no pueden superar 150 caracteres."},
            status=400,
        )

    username = uuid.uuid4().hex
    candidate = User(
        username=username,
        email=email,
        first_name=first_name,
        last_name=last_name,
    )
    try:
        validate_email(email)
        validate_password(password, candidate)
    except ValidationError as error:
        return JsonResponse({"detail": " ".join(error.messages)}, status=400)

    try:
        with transaction.atomic():
            ContentType.objects.select_for_update().get(
                app_label=User._meta.app_label,
                model=User._meta.model_name,
            )
            if User.objects.filter(is_superuser=True).exists():
                return JsonResponse(
                    {"detail": "Ya existe un superusuario; no se creó otra cuenta."},
                    status=409,
                )
            if User.objects.filter(email__iexact=email).exists():
                return JsonResponse(
                    {"detail": "Ese correo ya está asociado a otra cuenta."},
                    status=409,
                )

            user = User.objects.create_superuser(
                username=username,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
            )
            Usuario.objects.create(
                usuario=user,
                rol=Usuario.Rol.ADMINISTRADOR,
            )
    except IntegrityError:
        return JsonResponse({"detail": "No se pudo crear el superusuario."}, status=409)

    return JsonResponse(
        {
            "id": user.pk,
            "email": user.email,
            "firstName": user.first_name,
            "lastName": user.last_name,
            "role": Usuario.Rol.ADMINISTRADOR,
        },
        status=201,
    )


@require_POST
@csrf_protect
def session_login(request):
    data = _request_data(request)
    if data is None:
        return JsonResponse({"detail": "El cuerpo debe ser un objeto JSON."}, status=400)

    email = data.get("email")
    password = data.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        return JsonResponse(
            {"detail": "Introduce un correo y una contraseña."},
            status=400,
        )

    users = User.objects.filter(email__iexact=email.strip())
    if users.count() != 1:
        return JsonResponse(
            {"detail": "El correo electrónico o la contraseña no son correctos."},
            status=401,
        )

    user = authenticate(
        request,
        username=users.first().get_username(),
        password=password,
    )
    if user is None:
        return JsonResponse(
            {"detail": "El correo electrónico o la contraseña no son correctos."},
            status=401,
        )

    profile = _profile_data(user)
    if profile is None:
        return JsonResponse(
            {"detail": "La cuenta no tiene un rol asignado."},
            status=403,
        )

    login(request, user)
    return JsonResponse(profile)


@require_POST
@csrf_protect
def register_account(request):
    data = _request_data(request)
    if data is None:
        return JsonResponse({"detail": "El cuerpo debe ser un objeto JSON."}, status=400)

    email = data.get("email")
    password = data.get("password")
    first_name = data.get("firstName", "")
    last_name = data.get("lastName", "")
    if (
        not isinstance(email, str)
        or not isinstance(password, str)
        or not isinstance(first_name, str)
        or not isinstance(last_name, str)
    ):
        return JsonResponse({"detail": "Los datos de la cuenta no son válidos."}, status=400)

    email = email.strip().lower()
    first_name = first_name.strip()
    last_name = last_name.strip()
    try:
        validate_email(email)
        if User.objects.filter(email__iexact=email).exists():
            return JsonResponse(
                {"detail": "Este correo ya está registrado."},
                status=409,
            )
        validate_password(password)
    except ValidationError as error:
        return JsonResponse(
            {"detail": " ".join(error.messages)},
            status=400,
        )

    if len(first_name) > 150 or len(last_name) > 150:
        return JsonResponse(
            {"detail": "El nombre y apellido no pueden superar 150 caracteres."},
            status=400,
        )

    try:
        with transaction.atomic():
            ContentType.objects.select_for_update().get(
                app_label=User._meta.app_label,
                model=User._meta.model_name,
            )
            first_account = not User.objects.exists()
            user = User.objects.create_user(
                username=uuid.uuid4().hex,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
            )
            role = (
                Usuario.Rol.ADMINISTRADOR
                if first_account
                else Usuario.Rol.CONSULTA
            )
            Usuario.objects.create(usuario=user, rol=role)
    except IntegrityError:
        return JsonResponse({"detail": "No se pudo crear la cuenta."}, status=409)

    login(request, user)
    return JsonResponse(_profile_data(user), status=201)


@require_GET
def current_account(request):
    if not request.user.is_authenticated:
        return JsonResponse({"detail": "Debes iniciar sesión."}, status=401)

    profile = _profile_data(request.user)
    if profile is None:
        return JsonResponse(
            {"detail": "La cuenta no tiene un rol asignado."},
            status=403,
        )

    return JsonResponse(profile)


@require_POST
@csrf_protect
def logout_account(request):
    logout(request)
    return JsonResponse({"ok": True})


@require_POST
@csrf_protect
def update_account(request):
    if not request.user.is_authenticated:
        return JsonResponse({"detail": "Debes iniciar sesión."}, status=401)

    data = _request_data(request)
    if data is None:
        return JsonResponse({"detail": "El cuerpo debe ser un objeto JSON."}, status=400)

    email = data.get("email")
    first_name = data.get("firstName")
    last_name = data.get("lastName")
    current_password = data.get("currentPassword", "")
    new_password = data.get("newPassword", "")
    if (
        not isinstance(email, str)
        or not isinstance(first_name, str)
        or not isinstance(last_name, str)
        or not isinstance(current_password, str)
        or not isinstance(new_password, str)
    ):
        return JsonResponse({"detail": "Los datos del perfil no son válidos."}, status=400)

    user = request.user
    email = email.strip().lower()
    first_name = first_name.strip()
    last_name = last_name.strip()
    email_changed = email != user.email.lower()
    password_changed = bool(new_password)

    try:
        validate_email(email)
        if User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
            return JsonResponse(
                {"detail": "Ese correo electrónico ya está asociado a otra cuenta."},
                status=409,
            )
    except ValidationError as error:
        return JsonResponse({"detail": " ".join(error.messages)}, status=400)

    if len(first_name) > 150 or len(last_name) > 150:
        return JsonResponse(
            {"detail": "El nombre y apellido no pueden superar 150 caracteres."},
            status=400,
        )

    if email_changed or password_changed:
        if not current_password or not user.check_password(current_password):
            return JsonResponse(
                {"detail": "La contraseña actual no es correcta."},
                status=400,
            )

    if password_changed:
        try:
            validate_password(new_password, user)
        except ValidationError as error:
            return JsonResponse({"detail": " ".join(error.messages)}, status=400)
        user.set_password(new_password)

    user.email = email
    user.first_name = first_name
    user.last_name = last_name
    user.save()
    if password_changed:
        update_session_auth_hash(request, user)

    return JsonResponse(_profile_data(user))


class UsuarioViewSet(viewsets.ModelViewSet):
    queryset = Usuario.objects.select_related("usuario").prefetch_related(
        "asignaturas"
    )
    serializer_class = UsuarioSerializer
    permission_classes = [RolRequiredPermission]
    required_role = None
    read_roles = (
        Usuario.Rol.ADMINISTRADOR,
        Usuario.Rol.PROFESOR,
        Usuario.Rol.PSICOLOGO,
    )
    filterset_fields = ("rol", "asignaturas")
    search_fields = (
        "usuario__username",
        "usuario__first_name",
        "usuario__last_name",
        "rol",
    )


class ManagedUserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.select_related("perfil").prefetch_related(
        "perfil__asignaturas"
    ).order_by("pk")
    serializer_class = ManagedUserSerializer
    permission_classes = [RolRequiredPermission]
    required_role = Usuario.Rol.ADMINISTRADOR
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def destroy(self, request, *args, **kwargs):
        user = self.get_object()
        if user.pk == request.user.pk:
            raise PermissionDenied("No puedes eliminar tu propia cuenta.")
        if user.is_superuser:
            raise PermissionDenied(
                "Las cuentas superusuario solo se pueden eliminar desde Django Administration."
            )
        return super().destroy(request, *args, **kwargs)
