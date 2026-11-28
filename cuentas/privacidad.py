"""Funciones para MOSTRAR datos personales de forma protegida.
No cambian lo guardado en la base de datos: solo generan el texto que se ve en pantalla.

Regla de nombres (ejemplo: «Cristian Kemy Cruz Soncco» -> «Cristian Cru****»):
  - solo el primer nombre;
  - las tres primeras letras del apellido paterno y asteriscos;
  - sin segundo nombre ni apellido materno.
"""
import re

PARTICULAS = {"de", "del", "la", "las", "los", "y", "san", "santa", "da", "di", "van", "von", "mc"}


def _limpiar(texto):
    return re.sub(r"\s*\((demo|DEMO)\)\s*", " ", texto or "").strip()


def nombre_protegido(nombres, apellidos=None):
    """Con nombres y apellidos por separado, o con el nombre completo en un solo texto (entonces se toma
    el primer nombre y el penúltimo apellido como paterno, como en «NOMBRES PATERNO MATERNO»)."""
    nombres, apellidos = _limpiar(nombres), _limpiar(apellidos) if apellidos is not None else None
    if apellidos is None:
        partes = nombres.split()
        if len(partes) <= 1:
            return nombres.title()
        nombres = partes[0]
        apellidos = " ".join(partes[-2:]) if len(partes) >= 3 else partes[1]
    primero = (nombres.split() or [""])[0].title()
    palabras = apellidos.split()
    particulas = []
    while palabras and palabras[0].lower() in PARTICULAS and len(palabras) > 1:
        particulas.append(palabras.pop(0).lower())
    if not palabras:
        return primero
    paterno = palabras[0].title()
    visible = " ".join(particulas + [paterno[:3]]) if particulas else paterno[:3]
    if particulas:
        visible = visible[0].upper() + visible[1:]
    return f"{primero} {visible}****".strip()


def dni_protegido(dni):
    """«71234567» -> «7123****»."""
    dni = (dni or "").strip()
    return f"{dni[:4]}{'*' * (len(dni) - 4)}" if len(dni) > 4 else dni


def ruc_protegido(ruc):
    """RUC 10 (persona natural: contiene su DNI) -> «10******7»; RUC 20 (empresa, dato público) se muestra."""
    ruc = (ruc or "").strip()
    if ruc.startswith("10") and len(ruc) == 11:
        return f"{ruc[:2]}{'*' * 8}{ruc[-1]}"
    return ruc


def correo_protegido(correo):
    """«ana.pari@gmail.com» -> «a*******@gmail.com»."""
    usuario, _, dominio = (correo or "").partition("@")
    if not dominio:
        return correo or ""
    return f"{usuario[:1]}{'*' * max(len(usuario) - 1, 3)}@{dominio}"


def celular_protegido(numero):
    """«987654321» -> «987 *** 321»."""
    n = (numero or "").strip()
    return f"{n[:3]} *** {n[-3:]}" if len(n) == 9 else n
