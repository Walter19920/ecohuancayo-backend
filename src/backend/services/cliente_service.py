"""Reglas de negocio de clientes."""

import re
from typing import Any

from fastapi import HTTPException, status
from psycopg import Connection

from ..core.paginacion import construir_respuesta_paginada
from ..repositories import cliente_repo, usuario_repo
from ..schemas.cliente_schema import ClienteCreate, ClienteUpdate

RUC_REGEX = re.compile(r"^\d{11}$")
TELEFONO_REGEX = re.compile(r"^9\d{8}$")
# Formato completo `usuario@dominio.extensión`. Se rechaza la extensión
# incompleta `.co` (por ejemplo `usuario@gmail.co`) y se aceptan extensiones
# de dos letras como `.pe`.
CORREO_REGEX = re.compile(
    r"^(?!.*\.co$)[^\s@]+@[^\s@]+\.[^\s@]{2,}$",
    re.IGNORECASE,
)

DOMINIO_INTERNO = "@ecohuancayo.pe"

MENSAJE_RAZON_SOCIAL_OBLIGATORIA = "La razón social es obligatoria."
MENSAJE_DIRECCION_OBLIGATORIA = "La dirección es obligatoria."
MENSAJE_RUC_OBLIGATORIO = "El RUC es obligatorio."
MENSAJE_RUC_SOLO_DIGITOS = "El RUC solo debe contener dígitos."
MENSAJE_RUC_INVALIDO = "El RUC debe tener exactamente 11 dígitos numéricos."
MENSAJE_RUC_DUPLICADO = "Ya existe un cliente registrado con ese RUC."
MENSAJE_CORREO_OBLIGATORIO = "El correo electrónico es obligatorio."
MENSAJE_CORREO_INVALIDO = "Ingresa un correo electrónico válido."
MENSAJE_TELEFONO_INVALIDO = (
    "El teléfono debe tener 9 dígitos numéricos e iniciar con 9."
)
MENSAJE_DOMINIO_RESERVADO = (
    "El correo @ecohuancayo.pe está reservado para usuarios internos."
)
MENSAJE_CLIENTE_DUPLICADO = "El correo ya pertenece a otro cliente."
MENSAJE_USUARIO_DUPLICADO = "El correo ya pertenece a un usuario del sistema."


def _validar_requerido(valor: str | None, mensaje: str) -> None:
    """Rechaza valores ausentes o compuestos únicamente por espacios."""
    if valor is None or not str(valor).strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=mensaje,
        )


def _validar_ruc(valor: str | None) -> str:
    """Valida y normaliza el RUC: exactamente 11 dígitos numéricos."""
    ruc = (valor or "").strip()
    if not ruc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=MENSAJE_RUC_OBLIGATORIO,
        )
    if not ruc.isdigit():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=MENSAJE_RUC_SOLO_DIGITOS,
        )
    if not RUC_REGEX.fullmatch(ruc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=MENSAJE_RUC_INVALIDO,
        )
    return ruc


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


def _validar_formato_correo(valor: str | None) -> str:
    """Valida el correo obligatorio y devuelve su valor normalizado."""
    correo = (valor or "").strip()
    if not correo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=MENSAJE_CORREO_OBLIGATORIO,
        )
    if not CORREO_REGEX.fullmatch(correo):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=MENSAJE_CORREO_INVALIDO,
        )
    return correo


def _validar_correo_disponible(
    conn: Connection[Any],
    correo: str,
    id_cliente_excluido: int | None = None,
) -> None:
    """Rechaza el dominio interno y correos ya usados por clientes o usuarios."""
    normalizado = correo.strip().casefold()
    if normalizado.endswith(DOMINIO_INTERNO):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=MENSAJE_DOMINIO_RESERVADO,
        )

    for fila in cliente_repo.listar_clientes(conn, normalizado):
        correo_cliente = str(fila.get("correo") or "").strip().casefold()
        if (
            correo_cliente == normalizado
            and fila.get("id_cliente") != id_cliente_excluido
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=MENSAJE_CLIENTE_DUPLICADO,
            )

    for fila in usuario_repo.listar_usuarios(conn):
        correo_usuario = str(fila.get("correo") or "").strip().casefold()
        if correo_usuario == normalizado:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=MENSAJE_USUARIO_DUPLICADO,
            )


def _validar_ruc_duplicado(conn: Connection[Any], ruc: str) -> None:
    """Rechaza un RUC ya registrado por otro cliente."""
    for fila in cliente_repo.listar_clientes(conn, ""):
        if str(fila.get("ruc") or "").strip() == ruc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=MENSAJE_RUC_DUPLICADO,
            )


def listar_paginado(
    conn: Connection[Any],
    busqueda: str,
    pagina: int,
    tamanio_pagina: int,
) -> dict[str, Any]:
    filas = cliente_repo.listar_clientes_paginado(
        conn, busqueda, pagina, tamanio_pagina
    )
    return construir_respuesta_paginada(filas, pagina, tamanio_pagina)


def registrar(conn: Connection[Any], data: ClienteCreate) -> None:
    _validar_requerido(data.razon_social, MENSAJE_RAZON_SOCIAL_OBLIGATORIA)
    _validar_requerido(data.direccion, MENSAJE_DIRECCION_OBLIGATORIA)
    ruc = _validar_ruc(data.ruc)
    telefono = _validar_telefono(data.telefono)
    correo = _validar_formato_correo(data.correo)
    _validar_correo_disponible(conn, correo)
    _validar_ruc_duplicado(conn, ruc)
    cliente_repo.registrar_cliente(
        conn,
        data.razon_social,
        ruc,
        data.direccion,
        correo,
        telefono,
    )


def actualizar(
    conn: Connection[Any],
    id_cliente: int,
    data: ClienteUpdate,
) -> None:
    _validar_requerido(data.razon_social, MENSAJE_RAZON_SOCIAL_OBLIGATORIA)
    _validar_requerido(data.direccion, MENSAJE_DIRECCION_OBLIGATORIA)
    telefono = _validar_telefono(data.telefono)
    correo = _validar_formato_correo(data.correo)
    _validar_correo_disponible(conn, correo, id_cliente)
    cliente_repo.actualizar_cliente(
        conn,
        id_cliente,
        data.razon_social,
        data.direccion,
        correo,
        telefono,
        data.estado,
    )
