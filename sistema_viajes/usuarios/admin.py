from django.contrib import admin

from .models import (
    Alerta,
    Carrera,
    DefinicionMetrica,
    EvaluacionUsuario,
    HistorialCancelacionViaje,
    HistorialExportacion,
    OtorgamientoRecompensa,
    Recompensa,
    RegistroEventoViaje,
    ReservaViaje,
    Sede,
    TokenUsuario,
    TrayectoGeografico,
    Usuario,
    Viaje,
)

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
admin.site.register(ReservaViaje)
admin.site.register(HistorialCancelacionViaje)
admin.site.register(Sede)
admin.site.register(Carrera)
