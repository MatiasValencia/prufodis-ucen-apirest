import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from prufodis_usuarios.models import Usuario

from .models import (
    Asignatura,
    Asistencia,
    AsistenciaEstudiante,
    Competencia,
    DocumentoAsignatura,
    Estudiante,
    Evaluaciones,
    TipoCompetencia,
)


class DomainApiTests(TestCase):
    """
    Agrupa las pruebas de integracion de las APIs de los modelos del dominio.
    """
    def setUp(self):
        """
        Prepara los datos iniciales necesarios para ejecutar cada prueba de la clase.
        """
        user_model = get_user_model()
        self.admin = user_model.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="test-password",
        )
        Usuario.objects.create(usuario=self.admin, rol=Usuario.Rol.ADMINISTRADOR)

        self.profesor = user_model.objects.create_user(
            username="profesor",
            email="profesor@example.com",
            password="test-password",
        )
        self.perfil_profesor = Usuario.objects.create(
            usuario=self.profesor,
            rol=Usuario.Rol.PROFESOR,
        )

        self.psicologo = user_model.objects.create_user(
            username="psicologo",
            email="psicologo@example.com",
            password="test-password",
        )
        Usuario.objects.create(
            usuario=self.psicologo,
            rol=Usuario.Rol.PSICOLOGO,
        )

        self.estudiante = self.create_student()
        self.asignatura = Asignatura.objects.create(
            nombre="Matemáticas",
            cantidadNotas=2,
            porcentajeNotas=[50, 50],
        )
        self.asignatura.estudiantes.add(self.estudiante)
        self.perfil_profesor.asignaturas.add(self.asignatura)

    @staticmethod
    def create_student(**overrides):
        """
        Crea y devuelve un estudiante a partir de datos predeterminados y sobrescrituras.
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
        return Estudiante.objects.create(**data)

    def client_as(self, user):
        """
        Crea un cliente API autenticado con el usuario indicado.
        """
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def test_student_api_accepts_field_limits_and_rejects_invalid_data(self):
        """
        Verifica el comportamiento de: student api accepts field limits and rejects invalid data.
        """
        client = self.client_as(self.admin)
        response = client.post(
            "/estudiantes/",
            {
                "nombres": "N" * 100,
                "primerApellido": "A" * 100,
                "segundoApellido": "B" * 100,
                "rut": "12345678-9",
                "apoderado": "P" * 100,
                "telefono": "012345678",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(len(response.data["nombres"]), 100)
        self.assertEqual(response.data["telefono"], "012345678")

        response = client.post(
            "/estudiantes/",
            {
                "nombres": "N" * 101,
                "primerApellido": "Apellido",
                "segundoApellido": "Apellido",
                "rut": "123456-K",
                "apoderado": "Responsable",
                "telefono": "12345678",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("nombres", response.data)
        self.assertIn("rut", response.data)
        self.assertIn("telefono", response.data)
        self.assertEqual(Estudiante.objects.count(), 2)

    def test_subject_api_accepts_exact_percentages_and_rejects_invalid_limits(self):
        """
        Verifica el comportamiento de: subject api accepts exact percentages and rejects invalid limits.
        """
        client = self.client_as(self.admin)
        response = client.post(
            "/asignaturas/",
            {
                "nombre": "Ciencias",
                "cantidadNotas": 2,
                "porcentajeNotas": [0, 100],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["porcentajeNotas"], [0, 100])

        # Recorre los elementos definidos en el iterable.
        for data, field in (
            (
                {
                    "nombre": "Sin notas",
                    "cantidadNotas": 0,
                    "porcentajeNotas": [],
                },
                "cantidadNotas",
            ),
            (
                {
                    "nombre": "Porcentajes inválidos",
                    "cantidadNotas": 2,
                    "porcentajeNotas": [40, 40],
                },
                "porcentajeNotas",
            ),
        ):
            with self.subTest(data=data):
                response = client.post("/asignaturas/", data, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data)

        self.assertEqual(Asignatura.objects.count(), 2)

    def test_attendance_api_saves_student_status_and_rejects_invalid_conditions(self):
        """
        Verifica el comportamiento de: attendance api saves student status and rejects invalid conditions.
        """
        client = self.client_as(self.profesor)
        response = client.post(
            "/asistencia/",
            {
                "asignatura": self.asignatura.pk,
                "fecha": "2026-11-30",
                "horaInicio": "09:00:00",
                "horaFin": "10:00:00",
                "estudiantes": [
                    {"estudiante": self.estudiante.pk, "presente": True},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        asistencia = Asistencia.objects.get(pk=response.data["id"])
        self.assertEqual(asistencia.asistenciaestudiante_set.get().presente, True)

        outsider = self.create_student(
            nombres="Luis",
            rut="12345678-9",
            telefono="912345679",
        )
        invalid_requests = (
            {
                "asignatura": self.asignatura.pk,
                "fecha": "2026-11-30",
                "horaInicio": "09:00:00",
                "horaFin": "09:00:00",
            },
            {
                "asignatura": self.asignatura.pk,
                "fecha": "2026-11-30",
                "horaInicio": "09:00:00",
                "horaFin": "10:00:00",
                "estudiantes": [
                    {"estudiante": outsider.pk, "presente": True},
                ],
            },
        )
        # Recorre los elementos definidos en el iterable.
        for data in invalid_requests:
            with self.subTest(data=data):
                response = client.post("/asistencia/", data, format="json")
                self.assertEqual(response.status_code, 400, response.data)

        self.assertEqual(Asistencia.objects.count(), 1)
        self.assertEqual(AsistenciaEstudiante.objects.count(), 1)

    def test_attendance_student_api_rejects_duplicate_and_unassigned_student(self):
        """
        Verifica el comportamiento de: attendance student api rejects duplicate and unassigned student.
        """
        client = self.client_as(self.profesor)
        asistencia = Asistencia.objects.create(
            asignatura=self.asignatura,
            fecha="2026-11-30",
            horaInicio="09:00",
            horaFin="10:00",
        )
        data = {
            "asistencia": asistencia.pk,
            "estudiante": self.estudiante.pk,
            "presente": True,
        }

        response = client.post("/asistencia-estudiante/", data, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(
            AsistenciaEstudiante.objects.get().presente
        )

        response = client.post("/asistencia-estudiante/", data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(AsistenciaEstudiante.objects.count(), 1)

        outsider = self.create_student(
            nombres="Luis",
            rut="12345678-9",
            telefono="912345679",
        )
        data["estudiante"] = outsider.pk
        response = client.post("/asistencia-estudiante/", data, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(AsistenciaEstudiante.objects.count(), 1)

    def test_evaluation_api_enforces_grade_and_configured_note_boundaries(self):
        """
        Verifica el comportamiento de: evaluation api enforces grade and configured note boundaries.
        """
        client = self.client_as(self.profesor)
        # Recorre los elementos definidos en el iterable.
        for numero, nota in ((1, "1.0"), (2, "7.0")):
            with self.subTest(numero=numero):
                response = client.post(
                    "/evaluaciones/",
                    {
                        "asignatura": self.asignatura.pk,
                        "estudiante": self.estudiante.pk,
                        "numero": numero,
                        "nota": nota,
                    },
                    format="json",
                )
                self.assertEqual(response.status_code, 201, response.data)

        # Recorre los elementos definidos en el iterable.
        for numero, nota in ((1, "5.0"), (3, "5.0"), (1, "7.1")):
            with self.subTest(numero=numero, nota=nota):
                response = client.post(
                    "/evaluaciones/",
                    {
                        "asignatura": self.asignatura.pk,
                        "estudiante": self.estudiante.pk,
                        "numero": numero,
                        "nota": nota,
                    },
                    format="json",
                )
                self.assertEqual(response.status_code, 400)

        self.assertEqual(Evaluaciones.objects.count(), 2)

    def test_competency_api_accepts_valid_relations_and_rejects_missing_type(self):
        """
        Verifica el comportamiento de: competency api accepts valid relations and rejects missing type.
        """
        client = self.client_as(self.psicologo)
        tipo = TipoCompetencia.objects.create(nombreTipoCompetencia="Social")
        response = client.post(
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

        response = client.post(
            "/competencias/",
            {
                "nombreCompetencia": "Sin tipo",
                "tipoCompetencia": tipo.pk + 100,
                "estudiante": self.estudiante.pk,
                "descripcion": "Descripción",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("tipoCompetencia", response.data)
        self.assertEqual(Competencia.objects.count(), 1)

    def test_subject_document_api_accepts_allowed_file_and_checks_role_scope(self):
        """
        Verifica el comportamiento de: subject document api accepts allowed file and checks role scope.
        """
        client = self.client_as(self.profesor)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = client.post(
                    "/documentos-asignatura/",
                    {
                        "asignatura": self.asignatura.pk,
                        "nombre": "Material de clase",
                        "archivo": SimpleUploadedFile(
                            "material.pdf",
                            b"contenido",
                            content_type="application/pdf",
                        ),
                    },
                    format="multipart",
                )
                self.assertEqual(response.status_code, 201, response.data)
                self.assertEqual(response.data["nombre"], "Material de clase")
                documento = DocumentoAsignatura.objects.get(pk=response.data["id"])
                self.assertTrue(documento.archivo.storage.exists(documento.archivo.name))

                response = client.post(
                    "/documentos-asignatura/",
                    {
                        "asignatura": self.asignatura.pk,
                        "nombre": "Script",
                        "archivo": SimpleUploadedFile("script.exe", b"no permitido"),
                    },
                    format="multipart",
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("archivo", response.data)

                another_subject = Asignatura.objects.create(
                    nombre="Historia",
                    cantidadNotas=1,
                    porcentajeNotas=[100],
                )
                response = client.post(
                    "/documentos-asignatura/",
                    {
                        "asignatura": another_subject.pk,
                        "nombre": "Otro material",
                        "archivo": SimpleUploadedFile("otro.pdf", b"contenido"),
                    },
                    format="multipart",
                )
                self.assertEqual(response.status_code, 403)
                self.assertEqual(DocumentoAsignatura.objects.count(), 1)
