"""
URL configuration for prufodisucen project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth.views import LoginView
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from prufodis.views import *
from prufodis_usuarios.forms import EmailAuthenticationForm
from prufodis_usuarios.views import (
    UsuarioViewSet,
    bootstrap_admin,
    csrf_token,
    current_account,
    logout_account,
    ManagedUserViewSet,
    register_account,
    session_login,
    update_account,
)

router = DefaultRouter()
router
router.register('usuarios', UsuarioViewSet)
router.register('auth/users', ManagedUserViewSet, basename='managed-user')
router.register('estudiantes', EstudianteViewSet)
router.register('documentos-estudiante', DocumentoEstudianteViewSet)
router.register('asignaturas', AsignaturaViewSet)
router.register('documentos-asignatura', DocumentoAsignaturaViewSet)
router.register('asistencia', AsistenciaViewSet)
router.register('asistencia-estudiante', AsistenciaEstudianteViewSet)
router.register('tipo-competencias', TipoCompetenciaViewSet)
router.register('competencias', CompetenciaViewSet)
router.register('evaluaciones', EvaluacionesViewSet)

urlpatterns = [
    path("", include(router.urls)),
    path("auth/csrf/", csrf_token, name="auth-csrf"),
    path("auth/bootstrap-admin/", bootstrap_admin, name="auth-bootstrap-admin"),
    path("auth/login/", session_login, name="auth-login"),
    path("auth/register/", register_account, name="auth-register"),
    path("auth/me/", current_account, name="auth-current-account"),
    path("auth/logout/", logout_account, name="auth-logout"),
    path("auth/profile/", update_account, name="auth-update-account"),
    path("admin/", admin.site.urls),
    path(
        "api-auth/login/",
        LoginView.as_view(
            authentication_form=EmailAuthenticationForm,
            template_name="rest_framework/login.html",
        ),
        name="api_login",
    ),
    path("api-auth/", include("rest_framework.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)