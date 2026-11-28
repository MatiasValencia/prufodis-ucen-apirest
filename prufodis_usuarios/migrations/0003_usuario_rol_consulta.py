from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("prufodis_usuarios", "0002_remove_usuario_asignatura_usuario_asignaturas"),
    ]

    operations = [
        migrations.AlterField(
            model_name="usuario",
            name="rol",
            field=models.CharField(
                choices=[
                    ("administrador", "Administrador"),
                    ("profesor", "Profesor"),
                    ("psicologo", "Psicólogo"),
                    ("consulta", "Consulta"),
                ],
                max_length=20,
            ),
        ),
    ]
