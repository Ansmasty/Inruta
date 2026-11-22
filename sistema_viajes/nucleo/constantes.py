"""Constantes institucionales y literales compartidos de InRuta."""
from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path
import re
import subprocess
from typing import Any

CARRERAS_INSTITUCIONALES: list[str] = [
    'Analista Programador',
    'Ingeniería en Informática',
    'Ingeniería en Ciberseguridad',
    'Ingeniería en Automatización',
    'Ingeniería en Administración',
]

SEDES_INSTITUCIONALES: list[str] = [
    'San Pedro de la Paz',
    'Concepción-Talcahuano',
    'Chillán',
    'Los Ángeles',
    'Temuco',
]

ESTACIONAMIENTO_POR_DEFECTO: str = 'Estacionamiento Principal'

ESTACIONAMIENTOS_POR_SEDE: dict[str, list[str]] = {
    'San Pedro de la Paz': [
        'Estacionamiento Torre A',
        'Estacionamiento Torre B',
    ],
    'Concepción-Talcahuano': [ESTACIONAMIENTO_POR_DEFECTO],
    'Chillán': [ESTACIONAMIENTO_POR_DEFECTO],
    'Los Ángeles': [ESTACIONAMIENTO_POR_DEFECTO],
    'Temuco': [ESTACIONAMIENTO_POR_DEFECTO],
}

# Prioridades de alerta repetidas 3 o mas veces en vistas y servicios
PRIORIDAD_ALERTA_MEDIA: str = 'media'
PRIORIDAD_ALERTA_ALTA: str = 'alta'

# Cabecera y valor estandar para deteccion de peticiones AJAX
CABECERA_SOLICITUD_AJAX: str = 'X-Requested-With'
VALOR_SOLICITUD_AJAX: str = 'XMLHttpRequest'

# Mensajes de validacion y HTTP repetidos 3 o mas veces
MENSAJE_VIAJE_NO_EXISTE: str = 'El viaje solicitado no existe.'
MENSAJE_METODO_NO_PERMITIDO_PUNTO: str = 'Método no permitido.'
MENSAJE_METODO_NO_PERMITIDO: str = 'Método no permitido'


VERSION_POR_DEFECTO: str = '7.1'


@lru_cache(maxsize=1)
def obtener_version_app() -> str:
    """Resuelve la version desde APP_VERSION, rama Git o valor base."""
    desde_env = os.environ.get('APP_VERSION', '').strip()
    if desde_env:
        return desde_env

    ruta_head = (
        Path(__file__).resolve().parent.parent.parent / '.git' / 'HEAD'
    )
    try:
        contenido = ruta_head.read_text(encoding='utf-8').strip()
        if contenido.startswith('ref:'):
            rama = contenido.split('/')[-1]
            decimal = re.search(r'(\d+\.\d+(?:\.\d+)?)', rama)
            if decimal:
                return decimal.group(1)
            entero = re.search(r'(\d+)', rama)
            if entero:
                return f'{int(entero.group(1))}.0'
    except OSError:
        pass

    return VERSION_POR_DEFECTO


VERSION_POR_DEFECTO: str = '7.1.1'


@lru_cache(maxsize=1)
def obtener_version_app() -> str:
    """Obtiene la version desde APP_VERSION, rama actual o PR en Git."""
    desde_env = os.environ.get('APP_VERSION', '').strip()
    if desde_env:
        return desde_env
    try:
        historial = subprocess.check_output(
            ['git', 'log', '-n', '15', '--pretty=format:%D %s'],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
        coincidencia = re.search(
            r'INR-0*(\d+(?:\.\d+)?)', historial, re.IGNORECASE
        )
        if coincidencia:
            version = coincidencia.group(1)
            return version if '.' in version else f'{version}.0'
    except Exception:
        pass
    return VERSION_POR_DEFECTO


def contexto_version_app(request: Any) -> dict[str, str]:
    """Inyecta version_app en todas las plantillas de Django."""
    return {'version_app': obtener_version_app()}



TERMINOS_USO_INRUTA: tuple[dict[str, str], ...] = (

    {
        'titulo': '1. Aceptación de las Condiciones',
        'texto': (
            'Al registrarte y usar InRuta aceptas estas Condiciones y la '
            'Política de Privacidad. Si no estás de acuerdo, no puedes '
            'acceder ni usar el sistema. Estas Condiciones regulan la '
            'relación entre el usuario y el equipo desarrollador de '
            'InRuta (BugBuster Team).'
        ),
    },
    {
        'titulo': (
            '2. Rol de Intermediación y Exención de Responsabilidad'
        ),
        'texto': (
            'InRuta y su equipo desarrollador (BUGBUSTERS TEAM SpA) operan '
            'exclusivamente como un intermediario tecnológico de contacto '
            'entre estudiantes. Si bien la plataforma provee herramientas '
            'preventivas de mitigación de riesgos (verificación de correo '
            'institucional, aprobación previa del conductor, resguardo de '
            'patente y botón de emergencia 133), InRuta no presta servicios '
            'de transporte ni asume responsabilidad civil, penal o '
            'administrativa por accidentes de tránsito, fallas mecánicas, '
            'pérdida de objetos, retrasos, conflictos interpersonales o '
            'cualquier acontecimiento externo ocurrido antes, durante o '
            'después del viaje, el cual se realiza bajo acuerdo voluntario '
            'y exclusiva responsabilidad de los usuarios participantes.'
        ),
    },
    {
        'titulo': '3. Elegibilidad y Comunidad Exclusiva',
        'texto': (
            'El acceso a InRuta es exclusivo para miembros de la comunidad '
            'académica con correo institucional activo (@inacapmail.cl). '
            'La cuenta es personal, intransferible y requiere verificación '
            'mediante token criptográfico enviado al correo del titular.'
        ),
    },
    {
        'titulo': '4. Cuenta de Usuario y Veracidad de los Datos',
        'texto': (
            'Cada persona puede mantener una sola cuenta. Eres '
            'responsable de la actividad realizada con tu cuenta y de '
            'mantener tus datos (nombre, carrera, sede, teléfono y, si '
            'conduces, vehículo y patente) exactos y actualizados. No '
            'puedes ceder ni prestar tu cuenta a terceros.'
        ),
    },
    {
        'titulo': '5. Ciclo de Vida del Viaje y Solicitudes de Reserva',
        'texto': (
            'Todo viaje inicia en estado Programado (máximo 8 cupos y '
            'estacionamientos institucionales por sede). Al solicitar un '
            'cupo, la reserva queda Pendiente de confirmación reteniendo '
            'el asiento hasta que el conductor decida Aceptar o Rechazar '
            'la solicitud antes de iniciar la marcha.'
        ),
    },
    {
        'titulo': '6. Política de Cancelaciones y Penalizaciones',
        'texto': (
            'Las cancelaciones en estado Programado o sobre solicitudes '
            'pendientes liberan el cupo sin sanción. Las cancelaciones '
            'efectuadas con el viaje ya Iniciado en Sede o En Ruta quedan '
            'registradas en el historial de auditoría con penalización.'
        ),
    },
    {
        'titulo': '7. Convivencia, Seguridad y Prohibición de Uso Indebido',
        'texto': (
            'InRuta es una plataforma de coordinación comunitaria y no '
            'constituye transporte público remunerado. Los usuarios deben '
            'mantener un trato respetuoso, cumplir horarios y utilizar el '
            'botón de emergencia integrado (133) ante contingencias.'
        ),
    },
    {
        'titulo': '8. Servicio Gratuito y Sin Intercambio de Dinero',
        'texto': (
            'InRuta no cobra por su uso ni intermedia pagos entre '
            'usuarios. Cualquier acuerdo de gastos compartidos entre '
            'estudiantes es voluntario, se pacta fuera de la plataforma '
            'y es de exclusiva responsabilidad de quienes lo acuerdan.'
        ),
    },
    {
        'titulo': '9. Licencia de Uso y Restricciones',
        'texto': (
            'Se otorga una licencia personal, limitada, revocable y no '
            'transferible para usar InRuta con fines no comerciales. '
            'Está prohibido extraer datos de forma automatizada '
            '(scraping), realizar ingeniería inversa, sobrecargar el '
            'sistema, intentar accesos no autorizados o suplantar a '
            'otro usuario.'
        ),
    },
        {
        'titulo': '10. Calificaciones y Contenido Generado por Usuarios',
        'texto': (
            'Las calificaciones y comentarios que publiques deben ser '
            'veraces y respetuosos. Se mostrarán de forma agregada y '
            'sin revelar la identidad de quien evalúa. InRuta puede '
            'retirar contenido ofensivo o que infrinja estas '
            'Condiciones.'
        ),
    },
        {
        'titulo': '11. Disponibilidad del Servicio y Limitación de Garantías',
        'texto': (
            'InRuta se entrega tal cual y según disponibilidad, como '
            'proyecto académico en evolución. No se garantiza que el '
            'servicio sea ininterrumpido o libre de errores, ni la '
            'puntualidad, calidad o idoneidad de los viajes '
            'publicados por otros usuarios.'
        ),
    },
        {
        'titulo': '12. Limitación de Responsabilidad e Indemnidad',
        'texto': (
            'En la máxima medida permitida por la ley, InRuta no '
            'responde por daños directos o indirectos, lesiones, '
            'pérdidas materiales o conflictos derivados del uso del '
            'servicio o de la relación entre usuarios. El usuario se '
            'compromete a mantener indemne a InRuta frente a '
            'reclamaciones originadas en su incumplimiento de estas '
            'Condiciones o en su conducta durante un viaje.'
        ),
    },
    {
        'titulo': '13. Suspensión de Cuentas y Modificaciones',
        'texto': (
            'InRuta puede suspender o eliminar cuentas que incumplan '
            'estas Condiciones, informando al usuario. Las Condiciones '
            'pueden actualizarse; los cambios se publicarán en la '
            'plataforma y el uso posterior implica su aceptación en la '
            'medida que la ley lo permita.'
        ),
    },
    {
        'titulo': '14. Legislación Aplicable',
        'texto': (
            'Estas Condiciones se rigen por las leyes de la República '
            'de Chile. Cualquier controversia se someterá a los '
            'tribunales ordinarios de justicia competentes.'
        ),
    },
)

POLITICA_PRIVACIDAD_INRUTA: tuple[dict[str, str], ...] = (
    {
        'titulo': '1. Privacidad Previa a la Reserva (Ley N° 19.628)',
        'texto': (
            'InRuta garantiza que los datos sensibles de contacto (número '
            'telefónico y WhatsApp) y del vehículo (placa patente) no son '
            'públicos. La patente permanece protegida con candado y el '
            'contacto oculto mientras la solicitud esté pendiente.'
        ),
    },
    {
        'titulo': '2. Consentimiento de Divulgación Condicionada',
        'texto': (
            'El Conductor autoriza expresamente que, al presionar Aceptar '
            'sobre una solicitud, su teléfono/WhatsApp y placa patente '
            '(con revelado temporal de 5 segundos y máximo 2 aperturas en '
            'tarjeta) sean visibles para ese pasajero aceptado. El Pasajero '
            'autoriza que su nombre, carrera, sede y calificación sean '
            'presentados al conductor para evaluar su solicitud.'
        ),
    },
    {
        'titulo': '3. Finalidad Exclusiva y Prohibición de Scraping',
        'texto': (
            'Los datos liberados solo pueden utilizarse para coordinar el '
            'punto de encuentro y seguridad del viaje en curso. Queda '
            'prohibido el almacenamiento, difusión, extracción automatizada '
            '(scraping) o contacto posterior ajeno al servicio.'
        ),
    },
    {
        'titulo': '4. Anonimización Criptográfica en Reportes ESG',
        'texto': (
            'Quedan excluidos de todo reporte administrativo o exportación '
            '(CSV/PDF) los nombres, correos, teléfonos o patentes. El '
            'módulo administrativo reemplaza toda identidad por referencias '
            'irreversibles HMAC-SHA256 (USR-XXXXXXXXXXXX) para métricas '
            'de impacto ambiental (CO2 evitado y ahorro energético).'
        ),
    },
    {
        'titulo': '5. Datos que Recopilamos',
        'texto': (
            'Datos que entregas: nombre, usuario, correo '
            'institucional, carrera, sede, teléfono y, si eres '
            'conductor, vehículo y patente. Datos de uso: viajes '
            'publicados, solicitudes, reservas, cancelaciones y '
            'alertas. InRuta no usa GPS ni recopila tu ubicación en '
            'tiempo real: el mapa muestra trayectos referenciales '
            'entre comunas.'
        ),
    },
    {
        'titulo': '6. Cookies y Tecnologías Similares',
        'texto': (
            'InRuta usa únicamente cookies técnicas necesarias: sesión '
            'y protección contra falsificación de solicitudes (CSRF). '
            'No usa cookies publicitarias ni de seguimiento de '
            'terceros.'
        ),
    },
    {
        'titulo': '7. Con Quién Compartimos tus Datos',
        'texto': (
            'Solo con los usuarios involucrados en un viaje confirmado, '
            'según la Cláusula 2, y con el proveedor de correo '
            'transaccional para enviar enlaces de activación y '
            'recuperación. No vendemos ni cedemos datos para '
            'publicidad. Podremos entregar información a la autoridad '
            'competente si la ley lo exige.'
        ),
    },
    {
        'titulo': '8. Seguridad de la Información',
        'texto': (
            'Las contraseñas se almacenan con hash, los enlaces de '
            'activación se guardan como huellas SHA-256 con vencimiento '
            'y un solo uso, el inicio de sesión tiene límite de '
            'intentos y las comunicaciones usan HTTPS en producción.'
        ),
    },
    {
        'titulo': '9. Conservación y Eliminación de Datos',
        'texto': (
            'Conservamos tus datos mientras tu cuenta esté activa. Al '
            'eliminar la cuenta, tus datos personales se anonimizan de '
            'forma irreversible. Se mantiene el historial de viajes sin '
            'identificación, y solo la sede, para preservar las '
            'estadísticas agregadas del sistema.'
        ),
    },
    {
        'titulo': '10. Tus Derechos',
        'texto': (
            'Puedes acceder y rectificar tus datos desde tu perfil, '
            'cambiar tu contraseña y eliminar tu cuenta desde '
            'Configuración. Para otras solicitudes sobre tus datos '
            'personales, usa el canal de contacto que la institución '
            'defina para el proyecto.'
        ),
    },
    {
        'titulo': '11. Actualizaciones de esta Política',
        'texto': (
            'Esta Política puede actualizarse. Si hay cambios '
            'relevantes, se informará en la plataforma. El uso '
            'posterior del servicio implica la aceptación de la '
            'versión vigente.'
        ),
    },
)

FICHA_CONSENTIMIENTO_INRUTA: tuple[dict[str, str], ...] = (
    {
        'etiqueta': 'Alcance del Servicio',
        'detalle': 'Plataforma cerrada InRuta (Sedes Institucionales).',
    },
    {
        'etiqueta': 'Datos Requeridos',
        'detalle': (
            'Nombre completo, correo @inacapmail.cl, sede, carrera, '
            'teléfono y (opcional conductor) vehículo y patente.'
        ),
    },
    {
        'etiqueta': 'Finalidad del Tratamiento',
        'detalle': (
            'Validación estudiantil, coordinación logística entre usuarios '
            'confirmados y métricas agregadas de sostenibilidad (ESG).'
        ),
    },
    {
        'etiqueta': 'Transferencia a Terceros',
        'detalle': (
            'No comparte, no cede ni comercializa datos personales con '
            'terceros fuera del alcance del servicio.'
        ),
    },
    {
        'etiqueta': 'Duración y Derecho al Olvido (Autogestión)',
        'detalle': (
            'Vigente mientras la cuenta esté activa. El titular puede '
            'eliminar su cuenta en cualquier momento desde Configuración, '
            'ejecutando la anonimización irreversible de sus datos.'
        ),
    },
)


def contexto_version_app(request: Any) -> dict[str, Any]:
    """Inyecta version_app y textos legales en las plantillas de Django."""
    return {
        'version_app': obtener_version_app(),
        'terminos_uso_inruta': TERMINOS_USO_INRUTA,
        'politica_privacidad_inruta': POLITICA_PRIVACIDAD_INRUTA,
        'ficha_consentimiento_inruta': FICHA_CONSENTIMIENTO_INRUTA,
    }