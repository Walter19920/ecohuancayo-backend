"""Reglas de negocio de empleados."""

import re
from typing import Any

from fastapi import HTTPException, status
from psycopg import Connection

from ..core.paginacion import construir_respuesta_paginada
from ..repositories import catalogo_repo, empleado_repo
from ..schemas.empleado_schema import EmpleadoCreate

DNI_REGEX = re.compile(r"^\d{8}$")
TELEFONO_REGEX = re.compile(r"^9\d{8}$")

MENSAJE_DNI_OBLIGATORIO = "El DNI es obligatorio."
MENSAJE_DNI_INVALIDO = "El DNI debe tener exactamente 8 dígitos."
MENSAJE_DNI_DUPLICADO = "Ya existe un empleado registrado con ese DNI."
MENSAJE_NOMBRES_OBLIGATORIOS = "Los nombres son obligatorios."
MENSAJE_NOMBRES_CON_NUMEROS = "Los nombres no pueden contener números."
MENSAJE_APELLIDOS_OBLIGATORIOS = "Los apellidos son obligatorios."
MENSAJE_APELLIDOS_CON_NUMEROS = "Los apellidos no pueden contener números."
MENSAJE_TELEFONO_INVALIDO = (
    "El teléfono debe tener 9 dígitos numéricos e iniciar con 9."
)
MENSAJE_CARGO_REQUERIDO = "Selecciona un cargo."
MENSAJE_CARGO_INEXISTENTE = "El cargo seleccionado no existe."
MENSAJE_CARGO_INACTIVO = "El cargo seleccionado no está activo."


def _validar_nombre(
    valor: str | None,
    mensaje_obligatorio: str,
    mensaje_numeros: str,
) -> None:
    """Rechaza nombres o apellidos vacíos o con dígitos."""
    texto = (valor or "").strip()
    if not texto:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=mensaje_obligatorio,
        )
    if re.search(r"\d", texto):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=mensaje_numeros,
        )


def _validar_dni(valor: str | None) -> str:
    """Valida y normaliza el DNI: exactamente 8 dígitos numéricos."""
    dni = (valor or "").strip()
    if not dni:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=MENSAJE_DNI_OBLIGATORIO,
        )
    if not DNI_REGEX.fullmatch(dni):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=MENSAJE_DNI_INVALIDO,
        )
    return dni


def _validar_telefono(valor: str | None) -> str | None:
    """Valida el teléfono opcional: 9 dígitos iniciando en 9."""
    if valor is None:
        return None
    telefono = str(valor).strip()
    if not telefono:
        return None
    if not TELEFONO_REGEX.fullmatch(telefono):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=MENSAJE_TELEFONO_INVALIDO,
        )
    return telefono


def _id_cargo(cargo: dict[str, Any]) -> Any:
    """Obtiene el identificador de un cargo tolerando variantes del catálogo."""
    for clave in ("id", "id_cargo", "value", "codigo"):
        valor = cargo.get(clave)
        if valor is not None and valor != "":
            return valor
    return None


def _cargo_esta_activo(cargo: dict[str, Any]) -> bool:
    """Interpreta el estado del cargo; si no existe, se asume activo."""
    estado = cargo.get("estado")
    if estado is None:
        estado = cargo.get("activo")
    if estado is None:
        estado = cargo.get("habilitado")
    if estado is None:
        estado = cargo.get("id_estado")
    if estado is None:
        estado = cargo.get("estado_cargo")

    if estado is None:
        return True
    if isinstance(estado, bool):
        return estado
    if isinstance(estado, (int, float)):
        return estado != 0

    texto = str(estado).strip().upper()
    return texto not in {"0", "FALSE", "INACTIVO", "DESHABILITADO", "NO"}


def _validar_cargo(conn: Connection[Any], id_cargo: int | None) -> None:
    """Verifica que el cargo exista en el catálogo y esté activo."""
    try:
        numero = int(id_cargo)
    except (TypeError, ValueError):
        numero = 0

    if numero <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=MENSAJE_CARGO_REQUERIDO,
        )

    catalogos = catalogo_repo.listar_catalogos(conn)
    cargos = catalogos.get("cargos") if isinstance(catalogos, dict) else []
    cargo = next(
        (
            item
            for item in (cargos or [])
            if isinstance(item, dict) and str(_id_cargo(item)) == str(numero)
        ),
        None,
    )

    if cargo is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=MENSAJE_CARGO_INEXISTENTE,
        )
    if not _cargo_esta_activo(cargo):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=MENSAJE_CARGO_INACTIVO,
        )


def _validar_registro(conn: Connection[Any], data: EmpleadoCreate) -> None:
    """Valida el alta con los datos de `fn_listar_empleados()` antes del `CALL`."""
    empleados = empleado_repo.listar_empleados(conn)
    dni = _validar_dni(data.dni)

    if any(str(fila.get("dni") or "").strip() == dni for fila in empleados):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=MENSAJE_DNI_DUPLICADO,
        )

    _validar_nombre(
        data.nombres,
        MENSAJE_NOMBRES_OBLIGATORIOS,
        MENSAJE_NOMBRES_CON_NUMEROS,
    )
    _validar_nombre(
        data.apellidos,
        MENSAJE_APELLIDOS_OBLIGATORIOS,
        MENSAJE_APELLIDOS_CON_NUMEROS,
    )
    _validar_telefono(data.telefono)
    _validar_cargo(conn, data.id_cargo)


def listar_paginado(
    conn: Connection[Any],
    busqueda: str,
    pagina: int,
    tamanio_pagina: int,
) -> dict[str, Any]:
    filas = empleado_repo.listar_empleados(conn)
    texto = busqueda.strip().casefold()
    if texto:
        filas = [
            fila
            for fila in filas
            if texto in str(fila.get("nombres") or "").casefold()
            or texto in str(fila.get("apellidos") or "").casefold()
            or texto in str(fila.get("cargo_actual") or "").casefold()
        ]

    filas = sorted(
        filas,
        key=lambda fila: int(fila.get("id_empleado") or 0),
        reverse=True,
    )
    total = len(filas)
    inicio = (pagina - 1) * tamanio_pagina
    items = [
        {**fila, "total_registros": total}
        for fila in filas[inicio : inicio + tamanio_pagina]
    ]
    return construir_respuesta_paginada(items, pagina, tamanio_pagina)


def registrar(conn: Connection[Any], data: EmpleadoCreate) -> None:
    _validar_registro(conn, data)
    empleado_repo.registrar_empleado(
        conn,
        data.nombres,
        data.apellidos,
        data.dni,
        data.telefono,
        data.id_cargo,
    )


def asignar_cargo(
    conn: Connection[Any],
    id_empleado: int,
    id_cargo: int,
) -> None:
    _validar_cargo(conn, id_cargo)
    empleado_repo.asignar_cargo_empleado(conn, id_empleado, id_cargo)


def historial_cargos(
    conn: Connection[Any],
    id_empleado: int,
) -> list[dict[str, Any]]:
    return empleado_repo.historial_cargos_empleado(conn, id_empleado)


def historial_recojos(
    conn: Connection[Any],
    id_empleado: int,
) -> list[dict[str, Any]]:
    return empleado_repo.historial_recojos_empleado(conn, id_empleado)
