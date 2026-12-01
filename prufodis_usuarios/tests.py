import json

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from prufodis.models import Asignatura
from .forms import AdminUserCreationForm, UsuarioInlineForm
from .models import Usuario
from .serializers import UsuarioSerializer


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
})
class UsuarioTests(TestCase):
    """
    Agrupa las pruebas del perfil de usuario, sus roles y sus asignaturas.
    """
    def setUp(self):
        """
        Prepara los datos iniciales necesarios para ejecutar cada prueba de la clase.
        """
        self.asignatura = Asignatura.objects.create(
            nombre="Matemáticas",
            cantidadNotas=1,
            porcentajeNotas=[100],
        )

    def test_usuario_guarda_rol_y_multiple_asignaturas_para_profesor(self):
        """
        Verifica el comportamiento de: usuario guarda rol y multiple asignaturas para profesor.
        """
        otra_asignatura = Asignatura.objects.create(
            nombre="Historia",
            cantidadNotas=1,
            porcentajeNotas=[100],
        )
        user = get_user_model().objects.create_user(
            username="profesor",
            password="test-password",
            first_name="Ana",
            last_name="Pérez",
        )
        perfil = Usuario.objects.create(
            usuario=user,
            rol="profesor",
        )
        perfil.asignaturas.add(self.asignatura, otra_asignatura)

        self.assertEqual(perfil.rol, "profesor")
        self.assertEqual(
            set(perfil.asignaturas.all()),
            {self.asignatura, otra_asignatura},
        )
        self.assertTrue(user.check_password("test-password"))

    def test_profesor_debe_tener_al_menos_una_asignatura(self):
        """
        Verifica el comportamiento de: profesor debe tener al menos una asignatura.
        """
        serializer = UsuarioSerializer(
            data={"rol": Usuario.Rol.PROFESOR, "asignaturas": []},
            partial=True,
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("asignaturas", serializer.errors)

    def test_otros_roles_no_pueden_tener_asignaturas(self):
        """
        Verifica el comportamiento de: otros roles no pueden tener asignaturas.
        """
        serializer = UsuarioSerializer(
            data={
                "rol": Usuario.Rol.PSICOLOGO,
                "asignaturas": [self.asignatura.pk],
            },
            partial=True,
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("asignaturas", serializer.errors)

    def test_admin_form_requires_and_saves_multiple_professor_subjects(self):
        """
        Verifica el comportamiento de: admin form requires and saves multiple professor subjects.
        """
        user = get_user_model().objects.create_user(username="profesor")
        otra_asignatura = Asignatura.objects.create(
            nombre="Historia",
            cantidadNotas=1,
            porcentajeNotas=[100],
        )
        form_data = {
            "usuario": user.pk,
            "rol": Usuario.Rol.PROFESOR,
            "asignaturas": [self.asignatura.pk, otra_asignatura.pk],
        }

        form = UsuarioInlineForm(data=form_data)
        self.assertTrue(form.is_valid(), form.errors)
        perfil = form.save()
        self.assertEqual(
            set(perfil.asignaturas.all()),
            {self.asignatura, otra_asignatura},
        )

        form_data["asignaturas"] = []
        form = UsuarioInlineForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn("asignaturas", form.errors)

    def test_api_root_requires_login(self):
        """
        Verifica el comportamiento de: api root requires login.
        """
        client = APIClient()
        self.assertEqual(client.get("/").status_code, 403)
        login_page = client.get("/api-auth/login/")
        self.assertEqual(login_page.status_code, 200)
        self.assertContains(login_page, 'name="email"')
        self.assertNotContains(login_page, 'name="username"')

        user = get_user_model().objects.create_user(
            username="psicologo",
            password="test-password",
            email="psicologo@example.com",
        )
        perfil = Usuario.objects.create(usuario=user, rol="psicologo")
        response = client.post(
            "/api-auth/login/",
            {"username": user.username, "password": "test-password"},
        )
        self.assertEqual(response.status_code, 200)

        response = client.post(
            "/api-auth/login/",
            {"email": user.email, "password": "test-password"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/")

        response = client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("usuarios", response.data)
        response = client.get("/usuarios/")
        self.assertEqual(response.status_code, 200)
        response = client.post("/usuarios/", {}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.data["detail"],
            "Usted no tiene los permisos para realizar esta tarea",
        )

    def test_admin_can_open_user_creation_form_with_role_and_assignment(self):
        """
        Verifica el comportamiento de: admin can open user creation form with role and assignment.
        """
        admin = get_user_model().objects.create_superuser(
            username="administrador",
            password="test-password",
            email="admin@example.com",
        )
        Usuario.objects.create(usuario=admin, rol="administrador")
        client = APIClient()
        client.force_login(admin)

        response = client.get("/admin/auth/user/add/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="email"')
        self.assertContains(response, "Rol")
        self.assertContains(response, "Asignaturas")
        self.assertContains(
            response,
            'name="perfil-0-asignaturas"',
        )
        self.assertRegex(
            response.content.decode(),
            r'<select[^>]*name="perfil-0-asignaturas"[^>]*multiple',
        )

    def test_admin_account_form_requires_a_unique_email(self):
        """
        Verifica el comportamiento de: admin account form requires a unique email.
        """
        get_user_model().objects.create_user(
            username="existing",
            email="existing@example.com",
            password="test-password",
        )
        form = AdminUserCreationForm(data={
            "username": "new-user",
            "email": "EXISTING@example.com",
            "password1": "another-strong-password-5!",
            "password2": "another-strong-password-5!",
        })

        self.assertTrue(form.fields["email"].required)
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)


class SessionAuthApiTests(TestCase):
    """
    Agrupa las pruebas de autenticacion, registro y administracion de cuentas.
    """
    def setUp(self):
        """
        Prepara los datos iniciales necesarios para ejecutar cada prueba de la clase.
        """
        self.client = APIClient(enforce_csrf_checks=True)
        csrf_response = self.client.get("/auth/csrf/")
        self.csrf_token = csrf_response.json()["csrfToken"]
        self.headers = {"HTTP_X_CSRFTOKEN": self.csrf_token}

    def post_json(self, path, data):
        """
        Envia una solicitud POST con datos JSON y los encabezados configurados.
        """
        return self.client.post(
            path,
            data=json.dumps(data),
            content_type="application/json",
            **self.headers,
        )

    @override_settings(
        DJANGO_ADMIN_BOOTSTRAP_TOKEN="bootstrap-token-for-tests-that-is-at-least-32-chars"
    )
    def test_bootstrap_token_creates_first_superuser_and_profile(self):
        """
        Verifica el comportamiento de: bootstrap token creates first superuser and profile.
        """
        get_user_model().objects.create_user(
            username="existing-consulta",
            email="consulta@example.com",
            password="test-password",
        )
        Usuario.objects.create(
            usuario=get_user_model().objects.get(username="existing-consulta"),
            rol=Usuario.Rol.CONSULTA,
        )
        token = "bootstrap-token-for-tests-that-is-at-least-32-chars"

        response = self.client.post(
            "/auth/bootstrap-admin/",
            data=json.dumps({
                "email": "admin@example.com",
                "password": "unrelated-strong-password-4!",
                "firstName": "Admin",
                "lastName": "User",
            }),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
            HTTP_X_ADMIN_BOOTSTRAP_TOKEN=token,
        )

        self.assertEqual(response.status_code, 201)
        admin = get_user_model().objects.get(email="admin@example.com")
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.check_password("unrelated-strong-password-4!"))
        self.assertEqual(admin.perfil.rol, Usuario.Rol.ADMINISTRADOR)

        login_response = self.post_json(
            "/auth/login/",
            {
                "email": "admin@example.com",
                "password": "unrelated-strong-password-4!",
            },
        )
        self.assertEqual(login_response.status_code, 200)

    @override_settings(
        DJANGO_ADMIN_BOOTSTRAP_TOKEN="bootstrap-token-for-tests-that-is-at-least-32-chars"
    )
    def test_bootstrap_token_cannot_create_another_superuser(self):
        """
        Verifica el comportamiento de: bootstrap token cannot create another superuser.
        """
        existing_admin = get_user_model().objects.create_superuser(
            username="existing-admin",
            email="existing-admin@example.com",
            password="test-password",
        )
        Usuario.objects.create(
            usuario=existing_admin,
            rol=Usuario.Rol.ADMINISTRADOR,
        )

        response = self.client.post(
            "/auth/bootstrap-admin/",
            data=json.dumps({
                "email": "new-admin@example.com",
                "password": "unrelated-strong-password-4!",
            }),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
            HTTP_X_ADMIN_BOOTSTRAP_TOKEN=(
                "bootstrap-token-for-tests-that-is-at-least-32-chars"
            ),
        )

        self.assertEqual(response.status_code, 409)
        self.assertFalse(
            get_user_model().objects.filter(email="new-admin@example.com").exists()
        )

    @override_settings(DJANGO_ADMIN_BOOTSTRAP_TOKEN="")
    def test_bootstrap_route_is_hidden_without_temporary_token(self):
        """
        Verifica el comportamiento de: bootstrap route is hidden without temporary token.
        """
        response = self.post_json(
            "/auth/bootstrap-admin/",
            {
                "email": "admin@example.com",
                "password": "unrelated-strong-password-4!",
            },
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(get_user_model().objects.filter(is_superuser=True).exists())

    def test_registration_rejects_malformed_duplicate_and_weak_credentials(self):
        """
        Verifica el comportamiento de: registration rejects malformed duplicate and weak credentials.
        """
        response = self.client.post(
            "/auth/register/",
            data="{invalid json",
            content_type="application/json",
            **self.headers,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(get_user_model().objects.count(), 0)

        # Recorre los elementos definidos en el iterable.
        for data in (
            {"email": "not-an-email", "password": "unrelated-strong-password-4!"},
            {"email": "person@example.com", "password": "short"},
        ):
            with self.subTest(data=data):
                response = self.post_json("/auth/register/", data)
                self.assertEqual(response.status_code, 400)
        self.assertEqual(get_user_model().objects.count(), 0)

        existing = get_user_model().objects.create_user(
            username="existing",
            email="person@example.com",
            password="test-password",
        )
        Usuario.objects.create(usuario=existing, rol=Usuario.Rol.CONSULTA)
        response = self.post_json(
            "/auth/register/",
            {
                "email": "PERSON@example.com",
                "password": "another-strong-password-5!",
            },
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_login_reports_invalid_credentials_and_accounts_without_profile(self):
        """
        Verifica el comportamiento de: login reports invalid credentials and accounts without profile.
        """
        response = self.post_json(
            "/auth/login/",
            {"email": "missing@example.com", "password": "test-password"},
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.client.get("/auth/me/").status_code, 401)

        user = get_user_model().objects.create_user(
            username="no-profile",
            email="no-profile@example.com",
            password="test-password",
        )
        response = self.post_json(
            "/auth/login/",
            {"email": user.email, "password": "wrong-password"},
        )
        self.assertEqual(response.status_code, 401)

        response = self.post_json(
            "/auth/login/",
            {"email": user.email, "password": "test-password"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.post("/auth/logout/", **self.headers).status_code, 200)

    def test_first_public_account_is_admin_and_subsequent_accounts_are_consulta(self):
        """
        Verifica el comportamiento de: first public account is admin and subsequent accounts are consulta.
        """
        response = self.post_json(
            "/auth/register/",
            {
                "email": "admin@example.com",
                "password": "unrelated-strong-password-4!",
                "firstName": "Ana",
                "lastName": "Pérez",
            },
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["role"], Usuario.Rol.ADMINISTRADOR)
        self.assertEqual(response.json()["firstName"], "Ana")
        user = get_user_model().objects.get(email="admin@example.com")
        self.assertTrue(user.check_password("unrelated-strong-password-4!"))
        self.assertEqual(user.perfil.rol, Usuario.Rol.ADMINISTRADOR)
        self.assertEqual(self.client.get("/auth/me/").status_code, 200)

        self.csrf_token = self.client.get("/auth/csrf/").json()["csrfToken"]
        self.headers = {"HTTP_X_CSRFTOKEN": self.csrf_token}
        response = self.post_json(
            "/auth/register/",
            {
                "email": "consulta@example.com",
                "password": "another-strong-password-5!",
                "role": Usuario.Rol.ADMINISTRADOR,
            },
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["role"], Usuario.Rol.CONSULTA)
        self.assertEqual(
            get_user_model().objects.get(email="consulta@example.com").perfil.rol,
            Usuario.Rol.CONSULTA,
        )

    def test_existing_superuser_can_sign_in_without_a_profile(self):
        """
        Verifica el comportamiento de: existing superuser can sign in without a profile.
        """
        user = get_user_model().objects.create_superuser(
            username="root",
            email="root@example.com",
            password="test-password",
        )

        response = self.post_json(
            "/auth/login/",
            {"email": "root@example.com", "password": "test-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["role"], Usuario.Rol.ADMINISTRADOR)
        self.assertEqual(user.perfil.rol, Usuario.Rol.ADMINISTRADOR)

    def test_administrator_can_create_update_and_delete_django_accounts(self):
        """
        Verifica el comportamiento de: administrator can create update and delete django accounts.
        """
        admin = get_user_model().objects.create_superuser(
            username="root",
            email="root@example.com",
            password="test-password",
        )
        Usuario.objects.create(usuario=admin, rol=Usuario.Rol.ADMINISTRADOR)
        self.client.force_login(admin)

        response = self.post_json(
            "/auth/users/",
            {
                "email": "new@example.com",
                "firstName": "New",
                "lastName": "User",
                "role": Usuario.Rol.CONSULTA,
                "password": "another-strong-password-5!",
            },
        )
        self.assertEqual(response.status_code, 201)
        created_id = response.json()["id"]
        created_user = get_user_model().objects.get(pk=created_id)
        self.assertTrue(created_user.check_password("another-strong-password-5!"))
        self.assertEqual(created_user.perfil.rol, Usuario.Rol.CONSULTA)

        response = self.client.patch(
            f"/auth/users/{created_id}/",
            data=json.dumps({
                "email": "updated@example.com",
                "role": Usuario.Rol.PSICOLOGO,
            }),
            content_type="application/json",
            **self.headers,
        )
        self.assertEqual(response.status_code, 200)
        created_user.refresh_from_db()
        self.assertEqual(created_user.email, "updated@example.com")
        self.assertEqual(created_user.perfil.rol, Usuario.Rol.PSICOLOGO)

        response = self.client.delete(
            f"/auth/users/{created_id}/",
            **self.headers,
        )
        self.assertEqual(response.status_code, 204)
        self.assertFalse(get_user_model().objects.filter(pk=created_id).exists())

    def test_consulta_cannot_manage_accounts(self):
        """
        Verifica el comportamiento de: consulta cannot manage accounts.
        """
        user = get_user_model().objects.create_user(
            username="consulta",
            password="test-password",
        )
        Usuario.objects.create(usuario=user, rol=Usuario.Rol.CONSULTA)
        self.client.force_authenticate(user)

        self.assertEqual(self.client.get("/auth/users/").status_code, 403)

    def test_administrator_cannot_edit_or_delete_self_or_delete_superusers(self):
        """
        Verifica el comportamiento de: administrator cannot edit or delete self or delete superusers.
        """
        admin = get_user_model().objects.create_superuser(
            username="root",
            email="root@example.com",
            password="test-password",
        )
        Usuario.objects.create(usuario=admin, rol=Usuario.Rol.ADMINISTRADOR)
        other_superuser = get_user_model().objects.create_superuser(
            username="other-root",
            email="other-root@example.com",
            password="test-password",
        )
        Usuario.objects.create(
            usuario=other_superuser,
            rol=Usuario.Rol.ADMINISTRADOR,
        )
        self.client.force_login(admin)

        response = self.client.patch(
            f"/auth/users/{admin.pk}/",
            data=json.dumps({"firstName": "Changed"}),
            content_type="application/json",
            **self.headers,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            self.client.delete(f"/auth/users/{admin.pk}/", **self.headers).status_code,
            403,
        )
        self.assertEqual(
            self.client.delete(
                f"/auth/users/{other_superuser.pk}/",
                **self.headers,
            ).status_code,
            403,
        )
        response = self.client.patch(
            f"/auth/users/{other_superuser.pk}/",
            data=json.dumps({"firstName": "Changed"}),
            content_type="application/json",
            **self.headers,
        )
        self.assertEqual(response.status_code, 400)

    def test_login_requires_csrf_and_authenticates_by_email(self):
        """
        Verifica el comportamiento de: login requires csrf and authenticates by email.
        """
        user = get_user_model().objects.create_user(
            username="random-username",
            email="profesor@example.com",
            password="test-password",
        )
        Usuario.objects.create(usuario=user, rol=Usuario.Rol.PROFESOR)

        self.client.cookies.pop("csrftoken", None)
        response = self.client.post(
            "/auth/login/",
            data=json.dumps({
                "email": "profesor@example.com",
                "password": "test-password",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

        csrf_response = self.client.get("/auth/csrf/")
        self.csrf_token = csrf_response.json()["csrfToken"]
        self.headers = {"HTTP_X_CSRFTOKEN": self.csrf_token}
        response = self.post_json(
            "/auth/login/",
            {"email": "profesor@example.com", "password": "test-password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["role"], Usuario.Rol.PROFESOR)
        self.assertEqual(self.client.get("/auth/me/").status_code, 200)

    def test_profile_update_requires_current_password_for_credentials(self):
        """
        Verifica el comportamiento de: profile update requires current password for credentials.
        """
        user = get_user_model().objects.create_user(
            username="user",
            email="user@example.com",
            password="current-password",
        )
        Usuario.objects.create(usuario=user, rol=Usuario.Rol.CONSULTA)
        self.client.force_login(user)

        response = self.post_json(
            "/auth/profile/",
            {
                "email": "new@example.com",
                "firstName": "New",
                "lastName": "Name",
                "currentPassword": "wrong-password",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["detail"],
            "La contraseña actual no es correcta.",
        )

        response = self.post_json(
            "/auth/profile/",
            {
                "email": "new@example.com",
                "firstName": "New",
                "lastName": "Name",
                "currentPassword": "current-password",
                "newPassword": "another-strong-password-5!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["email"], "new@example.com")
        user.refresh_from_db()
        self.assertTrue(user.check_password("another-strong-password-5!"))
        self.assertEqual(self.client.get("/auth/me/").status_code, 200)

    def test_profile_update_rejects_duplicate_email_and_name_over_limit(self):
        """
        Verifica el comportamiento de: profile update rejects duplicate email and name over limit.
        """
        user = get_user_model().objects.create_user(
            username="user",
            email="user@example.com",
            password="current-password",
        )
        other_user = get_user_model().objects.create_user(
            username="other",
            email="other@example.com",
            password="test-password",
        )
        Usuario.objects.create(usuario=user, rol=Usuario.Rol.CONSULTA)
        Usuario.objects.create(usuario=other_user, rol=Usuario.Rol.CONSULTA)
        self.client.force_login(user)

        response = self.post_json(
            "/auth/profile/",
            {
                "email": "OTHER@example.com",
                "firstName": "Name",
                "lastName": "Surname",
            },
        )
        self.assertEqual(response.status_code, 409)

        response = self.post_json(
            "/auth/profile/",
            {
                "email": user.email,
                "firstName": "N" * 151,
                "lastName": "Surname",
            },
        )
        self.assertEqual(response.status_code, 400)
        user.refresh_from_db()
        self.assertEqual(user.first_name, "")
        self.assertEqual(user.email, "user@example.com")

    def test_consulta_role_can_read_but_cannot_write(self):
        """
        Verifica el comportamiento de: consulta role can read but cannot write.
        """
        user = get_user_model().objects.create_user(
            username="consulta",
            password="test-password",
        )
        Usuario.objects.create(usuario=user, rol=Usuario.Rol.CONSULTA)
        self.client.force_authenticate(user)

        self.assertEqual(self.client.get("/estudiantes/").status_code, 200)
        self.assertEqual(
            self.client.post("/estudiantes/", {}, format="json").status_code,
            403,
        )
