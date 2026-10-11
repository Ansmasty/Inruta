from django.contrib import admin
from .models import (
	Alerta,
	DefinicionMetrica,
	EvaluacionUsuario,
	HistorialExportacion,
	OtorgamientoRecompensa,
	Recompensa,
	RegistroEventoViaje,
	TrayectoGeografico,
	TokenUsuario,
	Usuario,
	Viaje,
)

# Register your models here.

admin.site.register(Usuario)
admin.site.register(Viaje)
admin.site.register(Alerta)
admin.site.register(TokenUsuario)
admin.site.register(RegistroEventoViaje)
admin.site.register(DefinicionMetrica)
admin.site.register(HistorialExportacion)
admin.site.register(EvaluacionUsuario)
admin.site.register(Recompensa)
admin.site.register(OtorgamientoRecompensa)
admin.site.register(TrayectoGeografico)