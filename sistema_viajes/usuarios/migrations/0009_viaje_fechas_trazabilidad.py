import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('usuarios', '0008_agregar_trayectos_geograficos_esg'),
    ]

    operations = [
        migrations.AddField(
            model_name='viaje',
            name='creado_en',
            field=models.DateTimeField(auto_now_add=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='viaje',
            name='actualizado_en',
            field=models.DateTimeField(auto_now=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
        migrations.AddIndex(
            model_name='viaje',
            index=models.Index(fields=['creado_en'], name='usuarios_vi_creado__a6653e_idx'),
        ),
    ]