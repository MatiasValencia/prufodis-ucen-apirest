from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("prufodis", "0010_documentoasignatura_nombre"),
    ]

    operations = [
        migrations.AddField(
            model_name="documentoestudiante",
            name="nombre",
            field=models.CharField(blank=True, default="", max_length=150),
        ),
    ]
