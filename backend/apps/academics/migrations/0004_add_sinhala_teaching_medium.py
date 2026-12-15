from django.db import migrations


def add_sinhala_medium(apps, schema_editor):
    medium = apps.get_model("academics", "TeachingMedium")
    medium.objects.using(schema_editor.connection.alias).get_or_create(
        code="si", defaults={"name_en": "Sinhala", "name_si": "සිංහල"}
    )


class Migration(migrations.Migration):
    dependencies = [("academics", "0003_subject_demo_seed_key")]

    operations = [
        migrations.RunPython(add_sinhala_medium, migrations.RunPython.noop),
    ]
