from django.core.exceptions import ValidationError


def validar_nombre_completo(valor: str) -> None:
    """Valida que el nombre completo contenga solo caracteres seguros.

    Lanza ValidationError si el valor tras strip() esta vacio, supera los 100
    caracteres o contiene caracteres distintos de letras Unicode, espacios,
    apostrofo, guion y punto.
    """
    if not isinstance(valor, str):
        raise ValidationError(
            'El nombre completo debe ser una cadena de texto.'
        )

    nombre_limpio = valor.strip()
    if not nombre_limpio:
        raise ValidationError('El nombre completo no puede estar vacío.')

    if len(nombre_limpio) > 100:
        raise ValidationError(
            'El nombre completo no puede superar los 100 caracteres.'
        )

    caracteres_permitidos = {' ', "'", '-', '.'}
    if not all(
        c.isalpha() or c in caracteres_permitidos for c in nombre_limpio
    ):
        raise ValidationError(
            'El nombre completo contiene caracteres no permitidos.'
        )
