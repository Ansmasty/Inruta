from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('usuarios', '0006_reward_userevaluation_rewardgrant_and_more'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RenameModel(old_name='TripEventLog', new_name='RegistroEventoViaje'),
                migrations.RenameModel(old_name='MetricDefinition', new_name='DefinicionMetrica'),
                migrations.RenameModel(old_name='ExportHistory', new_name='HistorialExportacion'),
                migrations.RenameModel(old_name='UserEvaluation', new_name='EvaluacionUsuario'),
                migrations.RenameModel(old_name='Reward', new_name='Recompensa'),
                migrations.RenameModel(old_name='RewardGrant', new_name='OtorgamientoRecompensa'),
                migrations.RenameField(
                    model_name='registroeventoviaje',
                    old_name='actor',
                    new_name='usuario_actor',
                ),
                migrations.RenameField(
                    model_name='recompensa',
                    old_name='partner',
                    new_name='socio_comercial',
                ),
                migrations.AlterModelOptions(
                    name='alerta',
                    options={'ordering': ['-fecha_creacion'], 'verbose_name': 'alerta', 'verbose_name_plural': 'alertas'},
                ),
                migrations.AlterModelOptions(
                    name='definicionmetrica',
                    options={'ordering': ['codigo', '-version'], 'verbose_name': 'definicion de metrica', 'verbose_name_plural': 'definiciones de metricas'},
                ),
                migrations.AlterModelOptions(
                    name='evaluacionusuario',
                    options={'ordering': ['-creado_en'], 'permissions': [('consultar_ranking', 'Puede consultar el ranking de colaboradores')], 'verbose_name': 'evaluacion de usuario', 'verbose_name_plural': 'evaluaciones de usuarios'},
                ),
                migrations.AlterModelOptions(
                    name='historialexportacion',
                    options={'ordering': ['-creado_en'], 'verbose_name': 'historial de exportacion', 'verbose_name_plural': 'historiales de exportaciones'},
                ),
                migrations.AlterModelOptions(
                    name='otorgamientorecompensa',
                    options={'permissions': [('otorgar_recompensas', 'Puede otorgar recompensas')], 'verbose_name': 'otorgamiento de recompensa', 'verbose_name_plural': 'otorgamientos de recompensas'},
                ),
                migrations.AlterModelOptions(
                    name='recompensa',
                    options={'ordering': ['vigente_hasta', 'nombre'], 'permissions': [('administrar_recompensas', 'Puede administrar recompensas')], 'verbose_name': 'recompensa', 'verbose_name_plural': 'recompensas'},
                ),
                migrations.AlterModelOptions(
                    name='registroeventoviaje',
                    options={'ordering': ['-ocurrido_en'], 'verbose_name': 'registro de evento de viaje', 'verbose_name_plural': 'registros de eventos de viaje'},
                ),
                migrations.AlterModelOptions(
                    name='tokenusuario',
                    options={'verbose_name': 'token de usuario', 'verbose_name_plural': 'tokens de usuario'},
                ),
                migrations.AlterModelOptions(
                    name='usuario',
                    options={'verbose_name': 'usuario', 'verbose_name_plural': 'usuarios'},
                ),
                migrations.AlterModelOptions(
                    name='viaje',
                    options={'verbose_name': 'viaje', 'verbose_name_plural': 'viajes'},
                ),
                migrations.RemoveConstraint(
                    model_name='definicionmetrica',
                    name='metric_definition_codigo_version_unico',
                ),
                migrations.AddConstraint(
                    model_name='definicionmetrica',
                    constraint=models.UniqueConstraint(
                        fields=('codigo', 'version'),
                        name='definicion_metrica_codigo_version_unico',
                    ),
                ),
                migrations.AlterModelTable(name='alerta', table='usuarios_alerta'),
                migrations.AlterModelTable(name='definicionmetrica', table='usuarios_definicion_metrica'),
                migrations.AlterModelTable(name='evaluacionusuario', table='usuarios_evaluacion_usuario'),
                migrations.AlterModelTable(name='historialexportacion', table='usuarios_historial_exportacion'),
                migrations.AlterModelTable(name='otorgamientorecompensa', table='usuarios_otorgamiento_recompensa'),
                migrations.AlterModelTable(name='recompensa', table='usuarios_recompensa'),
                migrations.AlterModelTable(name='registroeventoviaje', table='usuarios_registro_evento_viaje'),
                migrations.AlterModelTable(name='tokenusuario', table='usuarios_token_usuario'),
                migrations.AlterModelTable(name='usuario', table='usuarios_usuario'),
                migrations.AlterModelTable(name='viaje', table='usuarios_viaje'),
                migrations.RenameIndex(model_name='definicionmetrica', old_name='usuarios_me_codigo_cc87b3_idx', new_name='usuarios_de_codigo_5284d2_idx'),
                migrations.RenameIndex(model_name='definicionmetrica', old_name='usuarios_me_periodi_103172_idx', new_name='usuarios_de_periodi_f5ccec_idx'),
                migrations.RenameIndex(model_name='evaluacionusuario', old_name='usuarios_us_evaluad_6ef026_idx', new_name='usuarios_ev_evaluad_8a6220_idx'),
                migrations.RenameIndex(model_name='evaluacionusuario', old_name='usuarios_us_viaje_i_4fabdf_idx', new_name='usuarios_ev_viaje_i_cececd_idx'),
                migrations.RenameIndex(model_name='historialexportacion', old_name='usuarios_ex_adminis_2d053b_idx', new_name='usuarios_hi_adminis_eafea5_idx'),
                migrations.RenameIndex(model_name='historialexportacion', old_name='usuarios_ex_formato_cf2074_idx', new_name='usuarios_hi_formato_559430_idx'),
                migrations.RenameIndex(model_name='otorgamientorecompensa', old_name='usuarios_re_usuario_747dce_idx', new_name='usuarios_ot_usuario_5dfd17_idx'),
                migrations.RenameIndex(model_name='otorgamientorecompensa', old_name='usuarios_re_recompe_6ec9e8_idx', new_name='usuarios_ot_recompe_68a529_idx'),
                migrations.RenameIndex(model_name='recompensa', old_name='usuarios_re_activa_b38387_idx', new_name='usuarios_re_activa_e658f3_idx'),
                migrations.RenameIndex(model_name='registroeventoviaje', old_name='usuarios_tr_viaje_i_8ccff2_idx', new_name='usuarios_re_viaje_i_e6ae32_idx'),
                migrations.RenameIndex(model_name='registroeventoviaje', old_name='usuarios_tr_tipo_ev_5df41d_idx', new_name='usuarios_re_tipo_ev_b1a5eb_idx'),
                migrations.RemoveIndex(model_name='registroeventoviaje', name='usuarios_tr_actor_i_8104bd_idx'),
                migrations.AddIndex(
                    model_name='registroeventoviaje',
                    index=models.Index(fields=['usuario_actor', 'ocurrido_en'], name='usuarios_re_usuario_693174_idx'),
                ),
                migrations.RenameIndex(model_name='tokenusuario', old_name='usuarios_to_token_87eb23_idx', new_name='usuarios_to_token_03b322_idx'),
            ],
            database_operations=[
                migrations.RunSQL(
                    sql=[
                        'ALTER TABLE `usuarios_registro_evento_viaje` RENAME INDEX `usuarios_tr_viaje_i_8ccff2_idx` TO `usuarios_re_viaje_i_e6ae32_idx`',
                        'ALTER TABLE `usuarios_registro_evento_viaje` RENAME INDEX `usuarios_tr_tipo_ev_5df41d_idx` TO `usuarios_re_tipo_ev_b1a5eb_idx`',
                        'ALTER TABLE `usuarios_registro_evento_viaje` RENAME INDEX `usuarios_tr_actor_i_8104bd_idx` TO `usuarios_re_usuario_693174_idx`',
                        'ALTER TABLE `usuarios_token_usuario` RENAME INDEX `usuarios_to_token_87eb23_idx` TO `usuarios_to_token_03b322_idx`',
                    ],
                    reverse_sql=[
                        'ALTER TABLE `usuarios_registro_evento_viaje` RENAME INDEX `usuarios_re_viaje_i_e6ae32_idx` TO `usuarios_tr_viaje_i_8ccff2_idx`',
                        'ALTER TABLE `usuarios_registro_evento_viaje` RENAME INDEX `usuarios_re_tipo_ev_b1a5eb_idx` TO `usuarios_tr_tipo_ev_5df41d_idx`',
                        'ALTER TABLE `usuarios_registro_evento_viaje` RENAME INDEX `usuarios_re_usuario_693174_idx` TO `usuarios_tr_actor_i_8104bd_idx`',
                        'ALTER TABLE `usuarios_token_usuario` RENAME INDEX `usuarios_to_token_03b322_idx` TO `usuarios_to_token_87eb23_idx`',
                    ],
                ),
            ],
        ),
    ]
