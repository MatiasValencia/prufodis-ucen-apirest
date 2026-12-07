import tempfile
from datetime import time

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from prufodis_usuarios.models import Usuario
from .models import (
    Asignatura,
    Asistencia,
    AsistenciaEstudiante,
    Competencia,
    DocumentoEstudiante,
    DocumentoAsignatura,
    Estudiante,
    Evaluaciones,
    REQUIRED_FIELD_ERROR,
    TipoCompetencia,
)
from .serializers import (
    AsignaturaSerializer,
    AsistenciaSerializer,
    DocumentoEstudianteSerializer,
    EstudianteSerializer,
    EvaluacionesSerializer,
)


class EstudianteValidationTests(TestCase):
    """
    Agrupa las pruebas de validacion de los datos de estudiantes.
    """
    def estudiante_data(self, **overrides):
        """
        Construye un conjunto base de datos valido para crear o serializar un estudiante.
        """
        data = {
            "nombres": "Ana",
            "primerApellido": "Pérez",
            "segundoApellido": "González",
            "rut": "1234567-K",
            "apoderado": "María Pérez",
            "telefono": "912345678",
        }
        data.update(overrides)
        return data

    def test_required_fields_reject_missing_and_blank_values(self):
        """
        Verifica el comportamiento de: required fields reject missing and blank values.
        """
        serializer = EstudianteSerializer(data={})

        self.assertFalse(serializer.is_valid())
        self.assertEqual(set(serializer.errors), {
            "nombres",
            "primerApellido",
            "segundoApellido",
            "rut",
            "apoderado",
            "telefono",
        })
        # Recorre los elementos definidos en el iterable.
        for field_errors in serializer.errors.values():
            self.assertEqual(str(field_errors[0]), REQUIRED_FIELD_ERROR)

        serializer = EstudianteSerializer(data=self.estudiante_data(nombres=""))

        self.assertFalse(serializer.is_valid())
        self.assertEqual(
            str(serializer.errors["nombres"][0]),
            REQUIRED_FIELD_ERROR,
        )

    def test_rut_accepts_supported_formats_and_rejects_invalid_format(self):
        """
        Verifica el comportamiento de: rut accepts supported formats and rejects invalid format.
        """
        # Recorre los elementos definidos en el iterable.
        for rut in ("1234567-K", "12345678-9"):
            with self.subTest(rut=rut):
                serializer = EstudianteSerializer(
                    data=self.estudiante_data(rut=rut)
                )
                self.assertTrue(serializer.is_valid(), serializer.errors)

        serializer = EstudianteSerializer(
            data=self.estudiante_data(rut="123456-K")
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("Ingrese un RUT válido.", str(serializer.errors["rut"][0]))

    def test_phone_requires_nine_digits_and_preserves_leading_zero(self):
        """
        Verifica el comportamiento de: phone requires nine digits and preserves leading zero.
        """
        serializer = EstudianteSerializer(
            data=self.estudiante_data(telefono="012345678")
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["telefono"], "012345678")

        # Recorre los elementos definidos en el iterable.
        for telefono in ("12345678", "1234567890"):
            with self.subTest(telefono=telefono):
                serializer = EstudianteSerializer(
                    data=self.estudiante_data(telefono=telefono)
                )
                self.assertFalse(serializer.is_valid())
                self.assertIn(
                    "Inserte un número de teléfono de 9 dígitos.",
                    str(serializer.errors["telefono"][0]),
                )

    def test_model_full_clean_rejects_missing_required_fields(self):
        """
        Verifica el comportamiento de: model full clean rejects missing required fields.
        """
        estudiante = Estudiante()

        with self.assertRaises(ValidationError) as error:
            estudiante.full_clean()

        self.assertEqual(
            set(error.exception.message_dict),
            {
                "nombres",
                "primerApellido",
                "segundoApellido",
                "rut",
                "apoderado",
                "telefono",
            },
        )
        # Recorre los elementos definidos en el iterable.
        for field_errors in error.exception.message_dict.values():
            self.assertEqual(field_errors, [REQUIRED_FIELD_ERROR])

    def test_existing_rut_is_rejected(self):
        """
        Verifica el comportamiento de: existing rut is rejected.
        """
        data = self.estudiante_data()
        Estudiante.objects.create(**data)

        serializer = EstudianteSerializer(
            data=self.estudiante_data(telefono="912345679")
        )

        self.assertFalse(serializer.is_valid())
        self.assertEqual(
            str(serializer.errors["rut"][0]),
            "Este RUT ya está registrado.",
        )

    def test_existing_phone_is_rejected(self):
        """
        Verifica el comportamiento de: existing phone is rejected.
        """
        data = self.estudiante_data()
        Estudiante.objects.create(**data)

        serializer = EstudianteSerializer(
            data=self.estudiante_data(rut="12345678-9")
        )

        self.assertFalse(serializer.is_valid())
        self.assertEqual(
            str(serializer.errors["telefono"][0]),
            "Este teléfono ya está registrado.",
        )


class DocumentoEstudianteTests(TestCase):
    """
    Agrupa las pruebas de carga y validacion de documentos asociados a estudiantes.
    """
    def setUp(self):
        """
        Prepara los datos iniciales necesarios para ejecutar cada prueba de la clase.
        """
        usuario = get_user_model().objects.create_user(
            username="psicologo",
            password="test-password",
            email="psicologo@example.com",
        )
        Usuario.objects.create(usuario=usuario, rol="psicologo")
        self.client = APIClient()
        self.client.force_authenticate(user=usuario)
        self.estudiante = Estudiante.objects.create(
            nombres="Ana",
            primerApellido="Pérez",
            segundoApellido="González",
            rut="1234567-K",
            apoderado="María Pérez",
            telefono="912345678",
        )

    def test_api_uploads_document_linked_to_student(self):
        """
        Verifica el comportamiento de: api uploads document linked to student.
        """
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    "/documentos-estudiante/",
                    {
                        "estudiante": self.estudiante.pk,
                        "nombre": "Informe de discapacidad",
                        "archivo": SimpleUploadedFile(
                            "informe.pdf",
                            b"contenido del informe",
                            content_type="application/pdf",
                        ),
                    },
                    format="multipart",
                )

                self.assertEqual(response.status_code, 201, response.data)
                documento = DocumentoEstudiante.objects.get(pk=response.data["id"])
                self.assertEqual(documento.estudiante, self.estudiante)
                self.assertEqual(documento.nombre, "Informe de discapacidad")
                self.assertTrue(documento.archivo.storage.exists(documento.archivo.name))
                self.assertEqual(response.data["archivo"], "informe.pdf")
                self.assertNotIn("/media/", response.data["archivo"])

                listado = self.client.get(
                    "/documentos-estudiante/",
                    {"estudiante": self.estudiante.pk},
                )
                self.assertEqual(listado.status_code, 200)
                self.assertEqual([item["id"] for item in listado.data], [documento.pk])

                descarga = self.client.get(
                    f"/documentos-estudiante/{documento.pk}/descargar/"
                )
                self.assertEqual(descarga.status_code, 200)
                self.assertIn("attachment", descarga["Content-Disposition"])
                self.assertEqual(b"".join(descarga.streaming_content), b"contenido del informe")

    def test_api_requires_document_name_and_file(self):
        response = self.client.post(
            "/documentos-estudiante/",
            {"estudiante": self.estudiante.pk, "nombre": "Informe"},
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("archivo", response.data)

        response = self.client.post(
            "/documentos-estudiante/",
            {
                "estudiante": self.estudiante.pk,
                "nombre": "   ",
                "archivo": SimpleUploadedFile("informe.pdf", b"contenido"),
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("nombre", response.data)

    def test_serializer_rejects_unsupported_file_extensions(self):
        """
        Verifica el comportamiento de: serializer rejects unsupported file extensions.
        """
        serializer = DocumentoEstudianteSerializer(
            data={
                "estudiante": self.estudiante.pk,
                "nombre": "Documento",
                "archivo": SimpleUploadedFile("programa.exe", b"no permitido"),
            }
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("archivo", serializer.errors)


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
})
class RolPermissionsTests(TestCase):
    """
    Agrupa las pruebas de permisos y alcance segun el rol del usuario autenticado.
    """
    def setUp(self):
        """
        Prepara los datos iniciales necesarios para ejecutar cada prueba de la clase.
        """
        self.estudiante = Estudiante.objects.create(
            nombres="Ana",
            primerApellido="Pérez",
            segundoApellido="González",
            rut="1234567-K",
            apoderado="María Pérez",
            telefono="912345678",
        )
        self.otro_estudiante = Estudiante.objects.create(
            nombres="Luis",
            primerApellido="Soto",
            segundoApellido="Díaz",
            rut="12345678-9",
            apoderado="Juan Soto",
            telefono="912345679",
        )
        self.asignatura = Asignatura.objects.create(
            nombre="Matemáticas",
            cantidadNotas=2,
            porcentajeNotas=[50, 50],
        )
        self.asignatura.estudiantes.add(self.estudiante)
        self.otra_asignatura = Asignatura.objects.create(
            nombre="Historia",
            cantidadNotas=2,
            porcentajeNotas=[50, 50],
        )
        self.otra_asignatura.estudiantes.add(self.otro_estudiante)
        self.perfiles = {}
        # Recorre los elementos definidos en el iterable.
        for rol in Usuario.Rol.values:
            user = get_user_model().objects.create_user(
                username=rol,
                password="test-password",
            )
            perfil = Usuario.objects.create(
                usuario=user,
                rol=rol,
            )
            # Evalua si la condicion definida en esta instruccion se cumple.
            if rol == Usuario.Rol.PROFESOR:
                perfil.asignaturas.add(self.asignatura)
            self.perfiles[rol] = perfil

    def client_for(self, rol):
        """
        Obtiene un cliente autenticado como el usuario que posee el rol solicitado.
        """
        client = APIClient()
        client.force_authenticate(user=self.perfiles[rol].usuario)
        return client

    def assert_forbidden(self, response):
        """
        Comprueba que una respuesta corresponda a una denegacion de permisos.
        """
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(
            response.data["detail"],
            "Usted no tiene los permisos para realizar esta tarea",
        )

    def test_roles_can_read_all_resources_but_only_write_allowed_resources(self):
        """
        Verifica el comportamiento de: roles can read all resources but only write allowed resources.
        """
        cases = (
            (
                Usuario.Rol.ADMINISTRADOR,
                ("/estudiantes/", "/asignaturas/"),
                (
                    "/documentos-asignatura/",
                    "/asistencia/",
                    "/asistencia-estudiante/",
                    "/tipo-competencias/",
                    "/competencias/",
                    "/evaluaciones/",
                    "/usuarios/",
                ),
            ),
            (
                Usuario.Rol.PROFESOR,
                (
                    "/asistencia/",
                    "/asistencia-estudiante/",
                    "/evaluaciones/",
                    "/documentos-asignatura/",
                    "/asignaturas/",
                ),
                (
                    "/estudiantes/",
                    "/tipo-competencias/",
                    "/competencias/",
                    "/usuarios/",
                ),
            ),
            (
                Usuario.Rol.PSICOLOGO,
                (

                    "/tipo-competencias/",
                    "/competencias/",
                ),
                (
                    "/estudiantes/",
                    "/documentos-asignatura/",
                    "/asignaturas/",
                    "/asistencia/",
                    "/asistencia-estudiante/",
                    "/evaluaciones/",
                    "/usuarios/",
                ),
            ),
        )

        # Recorre los elementos definidos en el iterable.
        for rol, permitidas, denegadas in cases:
            client = self.client_for(rol)
            # Recorre los elementos definidos en el iterable.
            for path in permitidas:
                with self.subTest(rol=rol, path=path):
                    self.assertEqual(client.get(path).status_code, 200)
            # Recorre los elementos definidos en el iterable.
            for path in denegadas:
                with self.subTest(rol=rol, path=path):
                    self.assertEqual(client.get(path).status_code, 200)
                    # Recorre los elementos definidos en el iterable.
                    for method in ("post", "put", "patch", "delete"):
                        with self.subTest(method=method):
                            response = getattr(client, method)(
                                path,
                                {},
                                format="json",
                            )
                            self.assert_forbidden(response)

    def test_consulta_can_read_frontend_resources_but_not_sensitive_resources(self):
        """
        Verifica el comportamiento de: consulta can read frontend resources but not sensitive resources.
        """
        client = self.client_for(Usuario.Rol.CONSULTA)

        # Recorre los elementos definidos en el iterable.
        for path in (
            "/estudiantes/",
            "/asignaturas/",
            "/asistencia/",
            "/asistencia-estudiante/",
            "/evaluaciones/",
            "/documentos-asignatura/",
            "/documentos-estudiante/",
            "/tipo-competencias/",
            "/competencias/",
        ):
            with self.subTest(path=path):
                self.assertEqual(client.get(path).status_code, 200)

        # Recorre los elementos definidos en el iterable.
        for path in ("/usuarios/",):
            with self.subTest(path=path):
                self.assert_forbidden(client.get(path))

        self.assert_forbidden(
            client.post(
                "/estudiantes/",
                {
                    "nombres": "Nueva",
                    "primerApellido": "Persona",
                    "segundoApellido": "Prueba",
                    "rut": "11111111-1",
                    "apoderado": "Responsable",
                    "telefono": "911111111",
                },
                format="json",
            )
        )

    def test_only_admin_and_psychologist_can_manage_student_documents(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                documento = DocumentoEstudiante.objects.create(
                    estudiante=self.estudiante,
                    nombre="Expediente",
                    archivo=SimpleUploadedFile("informe.pdf", b"contenido"),
                )

                for role in Usuario.Rol.values:
                    client = self.client_for(role)
                    listing = client.get(
                        "/documentos-estudiante/",
                        {"estudiante": self.estudiante.pk},
                    )
                    self.assertEqual(listing.status_code, 200, listing.data)
                    download = client.get(
                        f"/documentos-estudiante/{documento.pk}/descargar/"
                    )
                    self.assertEqual(download.status_code, 200, role)

                    if role in (
                        Usuario.Rol.ADMINISTRADOR,
                        Usuario.Rol.PSICOLOGO,
                    ):
                        response = client.patch(
                            f"/documentos-estudiante/{documento.pk}/",
                            {"nombre": "Expediente actualizado"},
                            format="multipart",
                        )
                        self.assertEqual(response.status_code, 200, response.data)
                        created = client.post(
                            "/documentos-estudiante/",
                            {
                                "estudiante": self.estudiante.pk,
                                "nombre": "Nuevo expediente",
                                "archivo": SimpleUploadedFile(
                                    "nuevo.pdf",
                                    b"nuevo contenido",
                                ),
                            },
                            format="multipart",
                        )
                        self.assertEqual(created.status_code, 201, created.data)
                        deleted = client.delete(
                            f"/documentos-estudiante/{created.data['id']}/"
                        )
                        self.assertEqual(deleted.status_code, 204, deleted.data)
                    else:
                        self.assert_forbidden(
                            client.patch(
                                f"/documentos-estudiante/{documento.pk}/",
                                {"nombre": "No autorizado"},
                                format="multipart",
                            )
                        )
                        self.assert_forbidden(
                            client.delete(
                                f"/documentos-estudiante/{documento.pk}/"
                            )
                        )

    def test_all_roles_can_download_resources_but_only_assigned_professors_manage_them(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                resource = DocumentoAsignatura.objects.create(
                    asignatura=self.otra_asignatura,
                    nombre="Guía de historia",
                    archivo=SimpleUploadedFile("guia.pdf", b"contenido"),
                )

                for role in Usuario.Rol.values:
                    client = self.client_for(role)
                    response = client.get(
                        "/documentos-asignatura/",
                        {"asignatura": self.otra_asignatura.pk},
                    )
                    self.assertEqual(response.status_code, 200, response.data)
                    self.assertEqual(response.data[0]["nombre"], "Guía de historia")

                    download = client.get(
                        f"/documentos-asignatura/{resource.pk}/descargar/"
                    )
                    self.assertEqual(download.status_code, 200)
                    self.assertIn("attachment", download["Content-Disposition"])

                professor = self.client_for(Usuario.Rol.PROFESOR)
                self.assert_forbidden(
                    professor.patch(
                        f"/documentos-asignatura/{resource.pk}/",
                        {"nombre": "No autorizado"},
                        format="multipart",
                    )
                )
                self.assert_forbidden(
                    professor.delete(f"/documentos-asignatura/{resource.pk}/")
                )

                response = professor.post(
                    "/documentos-asignatura/",
                    {
                        "asignatura": self.asignatura.pk,
                        "nombre": "Apuntes",
                        "archivo": SimpleUploadedFile("apuntes.docx", b"contenido"),
                    },
                    format="multipart",
                )
                self.assertEqual(response.status_code, 201, response.data)
                self.assertEqual(response.data["nombre"], "Apuntes")
                resource_id = response.data["id"]

                response = professor.patch(
                    f"/documentos-asignatura/{resource_id}/",
                    {"nombre": "Apuntes actualizados"},
                    format="multipart",
                )
                self.assertEqual(response.status_code, 200, response.data)
                self.assertEqual(response.data["nombre"], "Apuntes actualizados")

                response = professor.delete(
                    f"/documentos-asignatura/{resource_id}/"
                )
                self.assertEqual(response.status_code, 204)

    def test_assignment_resource_requires_name_and_a_supported_document_extension(self):
        professor = self.client_for(Usuario.Rol.PROFESOR)
        url = "/documentos-asignatura/"

        missing_name = professor.post(
            url,
            {
                "asignatura": self.asignatura.pk,
                "archivo": SimpleUploadedFile("guia.pdf", b"contenido"),
            },
            format="multipart",
        )
        self.assertEqual(missing_name.status_code, 400)
        self.assertIn("nombre", missing_name.data)

        unsupported_file = professor.post(
            url,
            {
                "asignatura": self.asignatura.pk,
                "nombre": "Programa",
                "archivo": SimpleUploadedFile("programa.exe", b"no permitido"),
            },
            format="multipart",
        )
        self.assertEqual(unsupported_file.status_code, 400)
        self.assertIn("archivo", unsupported_file.data)

    def test_professor_can_only_read_and_write_assigned_subject_records(self):
        """
        Verifica el comportamiento de: professor can only read and write assigned subject records.
        """
        cliente = self.client_for(Usuario.Rol.PROFESOR)
        asistencia_otra_asignatura = Asistencia.objects.create(
            asignatura=self.otra_asignatura,
            fecha="2026-11-15",
            horaInicio="09:00:00",
            horaFin="10:00:00",
        )
        response = cliente.get("/asistencia/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])
        self.assert_forbidden(
            cliente.get(f"/asistencia/{asistencia_otra_asignatura.pk}/")
        )

        response = cliente.post(
            "/asistencia/",
            {
                "asignatura": self.asignatura.pk,
                "fecha": "2026-11-16",
                "horaInicio": "09:00:00",
                "horaFin": "10:00:00",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        asistencia = Asistencia.objects.get(pk=response.data["id"])

        response = cliente.post(
            "/asistencia-estudiante/",
            {
                "asistencia": asistencia.pk,
                "estudiante": self.otro_estudiante.pk,
                "presente": True,
            },
            format="json",
        )
        self.assert_forbidden(response)
        self.assertFalse(AsistenciaEstudiante.objects.exists())

        # Recorre los elementos definidos en el iterable.
        for asignatura, estudiante in (
            (self.asignatura, self.otro_estudiante),
            (self.otra_asignatura, self.otro_estudiante),
        ):
            response = cliente.post(
                "/evaluaciones/",
                {
                    "asignatura": asignatura.pk,
                    "estudiante": estudiante.pk,
                    "nota": "6.0",
                },
                format="json",
            )
            self.assert_forbidden(response)
        self.assertFalse(Evaluaciones.objects.exists())

        response = cliente.post(
            "/evaluaciones/",
            {
                "asignatura": self.asignatura.pk,
                "estudiante": self.estudiante.pk,
                "nota": "6.0",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)

    def test_professor_can_access_records_for_each_assigned_subject(self):
        """
        Verifica el comportamiento de: professor can access records for each assigned subject.
        """
        perfil = self.perfiles[Usuario.Rol.PROFESOR]
        perfil.asignaturas.add(self.otra_asignatura)
        cliente = self.client_for(Usuario.Rol.PROFESOR)

        asistencia = Asistencia.objects.create(
            asignatura=self.otra_asignatura,
            fecha="2026-11-16",
            horaInicio="09:00:00",
            horaFin="10:00:00",
        )

        response = cliente.get("/asistencia/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([item["id"] for item in response.data], [asistencia.pk])

        response = cliente.get(f"/asistencia/{asistencia.pk}/")
        self.assertEqual(response.status_code, 200, response.data)

        response = cliente.post(
            "/evaluaciones/",
            {
                "asignatura": self.otra_asignatura.pk,
                "estudiante": self.otro_estudiante.pk,
                "nota": "6.0",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)

    def test_admin_can_create_subject_without_students(self):
        """
        Verifica el comportamiento de: admin can create subject without students.
        """
        response = self.client_for(Usuario.Rol.ADMINISTRADOR).post(
            "/asignaturas/",
            {
                "nombre": "Ciencias",
                "cantidadNotas": 1,
                "porcentajeNotas": [100],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        asignatura = Asignatura.objects.get(pk=response.data["id"])
        self.assertFalse(asignatura.estudiantes.exists())

    def test_professor_can_only_manage_students_in_assigned_subject(self):
        """
        Verifica el comportamiento de: professor can only manage students in assigned subject.
        """
        cliente = self.client_for(Usuario.Rol.PROFESOR)

        response = cliente.get("/asignaturas/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [item["id"] for item in response.data],
            [self.asignatura.pk],
        )
        self.assert_forbidden(cliente.get(f"/asignaturas/{self.otra_asignatura.pk}/"))
        self.assert_forbidden(
            cliente.post(
                "/asignaturas/",
                {
                    "nombre": "Ciencias",
                    "cantidadNotas": 1,
                    "porcentajeNotas": [100],
                },
                format="json",
            )
        )
        self.assert_forbidden(
            cliente.patch(
                f"/asignaturas/{self.asignatura.pk}/",
                {"nombre": "Otro nombre"},
                format="json",
            )
        )
        self.assert_forbidden(
            cliente.delete(f"/asignaturas/{self.asignatura.pk}/")
        )
        self.assertEqual(self.asignatura.nombre, "Matemáticas")
        self.assertTrue(Asignatura.objects.filter(pk=self.asignatura.pk).exists())

        response = cliente.patch(
            f"/asignaturas/{self.asignatura.pk}/",
            {"estudiantes": [self.otro_estudiante.pk]},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            list(self.asignatura.estudiantes.all()),
            [self.otro_estudiante],
        )

        response = cliente.patch(
            f"/asignaturas/{self.asignatura.pk}/",
            {"estudiantes": None},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(self.asignatura.estudiantes.exists())

    def test_psychologist_can_create_competencies_and_admin_cannot_manage_users(self):
        """
        Verifica el comportamiento de: psychologist can create competencies and admin cannot manage users.
        """
        cliente = self.client_for(Usuario.Rol.PSICOLOGO)
        tipo = TipoCompetencia.objects.create(nombreTipoCompetencia="Social")
        response = cliente.post(
            "/competencias/",
            {
                "nombreCompetencia": "Trabajo en equipo",
                "tipoCompetencia": tipo.pk,
                "estudiante": self.estudiante.pk,
                "descripcion": "Colabora con sus compañeros",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(Competencia.objects.filter(pk=response.data["id"]).exists())

        # Recorre los elementos definidos en el iterable.
        for rol in Usuario.Rol.values:
            with self.subTest(rol=rol):
                client = self.client_for(rol)
                # Evalua si la condicion definida en esta instruccion se cumple.
                if rol == Usuario.Rol.CONSULTA:
                    self.assert_forbidden(client.get("/usuarios/"))
                    self.assert_forbidden(
                        client.post("/usuarios/", {}, format="json")
                    )
                    continue
                self.assertEqual(client.get("/usuarios/").status_code, 200)
                self.assert_forbidden(
                    client.post("/usuarios/", {}, format="json")
                )

    def test_psychologist_can_manage_competency_types(self):
        """
        Verifica el comportamiento de: psychologist can manage competency types.
        """
        cliente = self.client_for(Usuario.Rol.PSICOLOGO)
        response = cliente.post(
            "/tipo-competencias/",
            {"nombreTipoCompetencia": "Social"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        tipo_id = response.data["id"]

        response = cliente.get("/tipo-competencias/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([tipo["id"] for tipo in response.data], [tipo_id])

        response = cliente.get(f"/tipo-competencias/{tipo_id}/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["nombreTipoCompetencia"], "Social")

        response = cliente.put(
            f"/tipo-competencias/{tipo_id}/",
            {"nombreTipoCompetencia": "Emocional"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["nombreTipoCompetencia"], "Emocional")

        response = cliente.delete(f"/tipo-competencias/{tipo_id}/")
        self.assertEqual(response.status_code, 204, response.data)
        self.assertFalse(TipoCompetencia.objects.filter(pk=tipo_id).exists())

    def test_authenticated_user_without_role_is_denied(self):
        """
        Verifica el comportamiento de: authenticated user without role is denied.
        """
        usuario = get_user_model().objects.create_user(username="sin-rol")
        client = APIClient()
        client.force_authenticate(user=usuario)

        self.assert_forbidden(client.get("/estudiantes/"))

    def test_filter_and_search_controls_respect_route_permissions(self):
        """
        Verifica el comportamiento de: filter and search controls respect route permissions.
        """
        accessible_routes = (
            (Usuario.Rol.ADMINISTRADOR, "/estudiantes/", "rut"),
            (Usuario.Rol.ADMINISTRADOR, "/asignaturas/", "nombre"),
            (Usuario.Rol.PROFESOR, "/documentos-asignatura/", "asignatura"),
            (Usuario.Rol.PROFESOR, "/asistencia/", "fecha"),
            (Usuario.Rol.PROFESOR, "/asistencia-estudiante/", "presente"),
            (Usuario.Rol.PROFESOR, "/evaluaciones/", "nota"),
            (Usuario.Rol.PSICOLOGO, "/documentos-estudiante/", "estudiante"),
            (Usuario.Rol.PSICOLOGO, "/competencias/", "tipoCompetencia"),
        )
        # Recorre los elementos definidos en el iterable.
        for rol, path, filter_field in accessible_routes:
            with self.subTest(rol=rol, path=path):
                response = self.client_for(rol).get(
                    path,
                    HTTP_ACCEPT="text/html",
                )
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'name="search"')
                self.assertContains(response, f'name="{filter_field}"')

        response = self.client_for(Usuario.Rol.PSICOLOGO).get(
            "/estudiantes/",
            HTTP_ACCEPT="text/html",
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="search"')
        self.assertContains(response, 'name="rut"')

    def test_filter_and_search_controls_are_absent_from_root_and_login(self):
        """
        Verifica el comportamiento de: filter and search controls are absent from root and login.
        """
        response = self.client_for(Usuario.Rol.PSICOLOGO).get(
            "/",
            HTTP_ACCEPT="text/html",
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'name="search"')
        self.assertNotContains(response, 'name="rut"')

        response = APIClient().get(
            "/api-auth/login/",
            HTTP_ACCEPT="text/html",
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'name="search"')
        self.assertNotContains(response, 'name="rut"')

    def test_filter_and_search_query_params_filter_list_results(self):
        """
        Verifica el comportamiento de: filter and search query params filter list results.
        """
        response = self.client_for(Usuario.Rol.ADMINISTRADOR).get(
            "/estudiantes/?rut=1234567-K&search=Ana"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data], [self.estudiante.pk])


class AsignaturaValidationTests(TestCase):
    """
    Agrupa las pruebas de validacion de asignaturas y porcentajes de notas.
    """
    def asignatura(self, **overrides):
        """
        Construye una asignatura con los valores indicados o con datos predeterminados.
        """
        data = {
            "nombre": "Matemáticas",
            "cantidadNotas": 3,
            "porcentajeNotas": [30, 30, 40],
        }
        data.update(overrides)
        return Asignatura(**data)

    def test_cantidad_notas_must_be_greater_than_zero(self):
        """
        Verifica el comportamiento de: cantidad notas must be greater than zero.
        """
        asignatura = self.asignatura(cantidadNotas=0)

        with self.assertRaises(ValidationError) as error:
            asignatura.full_clean()

        self.assertEqual(
            error.exception.message_dict["cantidadNotas"],
            ["Ingrese una cantidad válida de notas, mayor a 0"],
        )

    def test_porcentajes_report_each_invalid_combination(self):
        """
        Verifica el comportamiento de: porcentajes report each invalid combination.
        """
        cases = (
            (
                {"cantidadNotas": 2, "porcentajeNotas": [50, 50, 0]},
                "La cantidad de porcentajes debe ser la misma cantidad de notas "
                "de la asignatura.",
            ),
            (
                {"cantidadNotas": 2, "porcentajeNotas": [40, 40]},
                "El total de los porcentajes debe ser 100.",
            ),
            (
                {"cantidadNotas": 3, "porcentajeNotas": [20, 20]},
                "La cantidad de porcentajes y cantidad de notas deben coincidir, "
                "y también deben sumar 100.",
            ),
        )

        # Recorre los elementos definidos en el iterable.
        for overrides, mensaje in cases:
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValidationError) as error:
                    self.asignatura(**overrides).full_clean()

                self.assertEqual(
                    error.exception.message_dict["porcentajeNotas"],
                    [mensaje],
                )

    def test_serializer_allows_empty_or_null_students_and_preserves_relation(self):
        """
        Verifica el comportamiento de: serializer allows empty or null students and preserves relation.
        """
        estudiante = Estudiante.objects.create(
            nombres="Ana",
            primerApellido="Pérez",
            segundoApellido="González",
            rut="1234567-K",
            apoderado="María Pérez",
            telefono="912345678",
        )
        data = {
            "nombre": "Matemáticas",
            "cantidadNotas": 3,
            "porcentajeNotas": [30, 30, 40],
            "estudiantes": [],
        }
        serializer = AsignaturaSerializer(data=data)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        asignatura_sin_estudiantes = serializer.save()
        self.assertFalse(asignatura_sin_estudiantes.estudiantes.exists())

        data["estudiantes"] = None
        serializer = AsignaturaSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["estudiantes"], [])

        data["estudiantes"] = [estudiante.pk]
        serializer = AsignaturaSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        asignatura = serializer.save()
        self.assertEqual(list(asignatura.estudiantes.all()), [estudiante])


class AsistenciaValidationTests(TestCase):
    """
    Agrupa las pruebas de validacion y formato de las asistencias.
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

    def test_end_time_must_be_later_than_start_time(self):
        """
        Verifica el comportamiento de: end time must be later than start time.
        """
        # Recorre los elementos definidos en el iterable.
        for hora_fin in ("08:00:00", "09:00:00"):
            with self.subTest(hora_fin=hora_fin):
                asistencia = Asistencia(
                    asignatura=self.asignatura,
                    fecha="2026-11-15",
                    horaInicio="09:00:00",
                    horaFin=hora_fin,
                )

                with self.assertRaises(ValidationError) as error:
                    asistencia.full_clean()

                self.assertEqual(
                    error.exception.message_dict["horaFin"],
                    [
                        "La hora de fin de la clase debe ser mayor a la hora de inicio"
                    ],
                )

    def test_serializer_accepts_later_end_time_and_rejects_earlier_end_time(self):
        """
        Verifica el comportamiento de: serializer accepts later end time and rejects earlier end time.
        """
        data = {
            "asignatura": self.asignatura.pk,
            "fecha": "2026-11-15",
            "horaInicio": "09:00:00",
            "horaFin": "10:00:00",
        }
        serializer = AsistenciaSerializer(data=data)

        self.assertTrue(serializer.is_valid(), serializer.errors)

        data["horaFin"] = "08:00:00"
        serializer = AsistenciaSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertEqual(
            str(serializer.errors["horaFin"][0]),
            "La hora de fin de la clase debe ser mayor a la hora de inicio",
        )

    def test_serializer_formats_times_as_twelve_hour_and_accepts_iso_input(self):
        """
        Verifica el comportamiento de: serializer formats times as twelve hour and accepts iso input.
        """
        serializer = AsistenciaSerializer()
        hora_inicio = serializer.fields["horaInicio"]

        self.assertEqual(hora_inicio.to_representation(time(18, 0)), "06:00 PM")
        self.assertEqual(hora_inicio.to_internal_value("18:00:00"), time(18, 0))
        self.assertEqual(hora_inicio.to_internal_value("6:00 pm"), time(18, 0))
        self.assertEqual(hora_inicio.style["input_type"], "text")
        self.assertEqual(
            hora_inicio.style["placeholder"],
            "hh:mm AM/PM",
        )


class EvaluacionesValidationTests(TestCase):
    """
    Agrupa las pruebas de validacion de notas y posiciones de evaluaciones.
    """
    def setUp(self):
        """
        Prepara los datos iniciales necesarios para ejecutar cada prueba de la clase.
        """
        self.estudiante = Estudiante.objects.create(
            nombres="Ana",
            primerApellido="Pérez",
            segundoApellido="González",
            rut="1234567-K",
            apoderado="María Pérez",
            telefono="912345678",
        )
        self.asignatura = Asignatura.objects.create(
            nombre="Matemáticas",
            cantidadNotas=3,
            porcentajeNotas=[30, 30, 40],
        )

    def serializer(self, nota, asignatura=None, numero=1, estudiante=None):
        """
        Construye un serializador de evaluacion con los datos y relaciones indicados.
        """
        return EvaluacionesSerializer(data={
            "asignatura": (asignatura or self.asignatura).pk,
            "estudiante": (estudiante or self.estudiante).pk,
            "numero": numero,
            "nota": nota,
        })

    def test_nota_must_be_between_one_and_seven_inclusive(self):
        """
        Verifica el comportamiento de: nota must be between one and seven inclusive.
        """
        # Recorre los elementos definidos en el iterable.
        for nota in ("1.0", "7.0"):
            with self.subTest(nota=nota):
                serializer = self.serializer(nota)
                self.assertTrue(serializer.is_valid(), serializer.errors)

        # Recorre los elementos definidos en el iterable.
        for nota in ("0.0", "0.9", "7.1", "10.0"):
            with self.subTest(nota=nota):
                serializer = self.serializer(nota)
                self.assertFalse(serializer.is_valid())
                self.assertEqual(
                    str(serializer.errors["nota"][0]),
                    "La nota debe ser entre un 1.0 y un 7.0",
                )

    def test_model_full_clean_rejects_note_outside_range(self):
        """
        Verifica el comportamiento de: model full clean rejects note outside range.
        """
        evaluacion = Evaluaciones(
            asignatura=self.asignatura,
            estudiante=self.estudiante,
            nota=10.0,
        )

        with self.assertRaises(ValidationError) as error:
            evaluacion.full_clean()

        self.assertEqual(
            error.exception.message_dict["nota"],
            ["La nota debe ser entre un 1.0 y un 7.0"],
        )

    def test_assignment_note_count_limits_each_student(self):
        """
        Verifica el comportamiento de: assignment note count limits each student.
        """
        # Recorre los elementos definidos en el iterable.
        for numero, nota in enumerate(("4.0", "5.0", "6.0"), start=1):
            serializer = self.serializer(nota, numero=numero)
            self.assertTrue(serializer.is_valid(), serializer.errors)
            serializer.save()

        serializer = self.serializer("7.0", numero=4)
        self.assertFalse(serializer.is_valid())
        self.assertEqual(
            str(serializer.errors["numero"][0]),
            "El número de nota supera la cantidad configurada.",
        )

        otra_asignatura = Asignatura.objects.create(
            nombre="Historia",
            cantidadNotas=1,
            porcentajeNotas=[100],
        )
        serializer = self.serializer("7.0", otra_asignatura)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_model_full_clean_rejects_excess_evaluations(self):
        """
        Verifica el comportamiento de: model full clean rejects excess evaluations.
        """
        evaluacion = Evaluaciones(
            asignatura=self.asignatura,
            estudiante=self.estudiante,
            numero=4,
            nota="7.0",
        )
        with self.assertRaises(ValidationError) as error:
            evaluacion.full_clean()

        self.assertEqual(
            error.exception.message_dict["numero"],
            ["El número de nota supera la cantidad configurada."],
        )

    def test_editing_existing_evaluation_does_not_consume_another_slot(self):
        """
        Verifica el comportamiento de: editing existing evaluation does not consume another slot.
        """
        evaluacion = Evaluaciones.objects.create(
            asignatura=self.asignatura,
            estudiante=self.estudiante,
            numero=1,
            nota="4.0",
        )
        # Recorre los elementos definidos en el iterable.
        for numero, nota in enumerate(("5.0", "6.0"), start=2):
            serializer = self.serializer(nota, numero=numero)
            self.assertTrue(serializer.is_valid(), serializer.errors)
            serializer.save()

        serializer = EvaluacionesSerializer(
            evaluacion,
            data={"nota": "7.0"},
            partial=True,
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_grade_positions_are_unique_per_student_not_per_subject(self):
        """
        Verifica el comportamiento de: grade positions are unique per student not per subject.
        """
        # Recorre los elementos definidos en el iterable.
        for numero in (1, 2, 3):
            serializer = self.serializer("5.0", numero=numero)
            self.assertTrue(serializer.is_valid(), serializer.errors)
            serializer.save()

        other_student = Estudiante.objects.create(
            nombres="Luis",
            primerApellido="Soto",
            segundoApellido="Díaz",
            rut="12345678-9",
            apoderado="Juan Soto",
            telefono="912345679",
        )
        # Recorre los elementos definidos en el iterable.
        for numero in (1, 2, 3):
            serializer = self.serializer(
                "6.0",
                numero=numero,
                estudiante=other_student,
            )
            self.assertTrue(serializer.is_valid(), serializer.errors)
            serializer.save()

        duplicate = self.serializer("4.0", numero=2)
        self.assertFalse(duplicate.is_valid())
        self.assertIn(
            "El alumno ya tiene una nota registrada en esa posición.",
            str(duplicate.errors),
        )
