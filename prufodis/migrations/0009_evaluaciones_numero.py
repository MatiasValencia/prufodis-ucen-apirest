from django.db import migrations, models


def assign_grade_numbers(apps, schema_editor):
    Evaluaciones = apps.get_model("prufodis", "Evaluaciones")
    db_alias = schema_editor.connection.alias
    counts = {}

    for evaluation in Evaluaciones.objects.using(db_alias).order_by(
        "asignatura_id", "estudiante_id", "pk"
    ).iterator():
        key = (evaluation.asignatura_id, evaluation.estudiante_id)
        counts[key] = counts.get(key, 0) + 1
        Evaluaciones.objects.using(db_alias).filter(pk=evaluation.pk).update(
            numero=counts[key]
        )


class Migration(migrations.Migration):

    dependencies = [
        ("prufodis", "0008_alter_asignatura_estudiantes"),
    ]

    operations = [
        migrations.AddField(
            model_name="evaluaciones",
            name="numero",
            field=models.PositiveIntegerField(default=1),
        ),
        migrations.RunPython(assign_grade_numbers, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="evaluaciones",
            constraint=models.UniqueConstraint(
                fields=("asignatura", "estudiante", "numero"),
                name="unique_evaluation_grade_number",
            ),
        ),
    ]
