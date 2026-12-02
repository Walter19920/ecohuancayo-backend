"""Schemas de clientes."""

from pydantic import BaseModel, field_validator


def _limpiar_obligatorio(valor: object) -> str:
    """Recorta espacios y conserva una cadena vacía para validarla en el servicio."""
    return "" if valor is None else str(valor).strip()


def _limpiar_opcional(valor: object) -> str | None:
    """Recorta espacios y normaliza los valores vacíos a ``None``."""
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None


class ClienteOut(BaseModel):
    id_cliente: int
    razon_social: str
    ruc: str | None = None
    direccion: str | None = None
    correo: str | None = None
    telefono: str | None = None
    estado: bool
    total_registros: int = 0


class ClienteCreate(BaseModel):
    razon_social: str
    ruc: str
    direccion: str | None = None
    correo: str | None = None
    telefono: str | None = None

    @field_validator("razon_social", "ruc", mode="before")
    @classmethod
    def limpiar_obligatorios(cls, valor: object) -> str:
        return _limpiar_obligatorio(valor)

    @field_validator("direccion", "correo", "telefono", mode="before")
    @classmethod
    def limpiar_opcionales(cls, valor: object) -> str | None:
        return _limpiar_opcional(valor)


class ClienteUpdate(BaseModel):
    razon_social: str
    direccion: str | None = None
    correo: str | None = None
    telefono: str | None = None
    estado: bool = True

    @field_validator("razon_social", mode="before")
    @classmethod
    def limpiar_obligatorios(cls, valor: object) -> str:
        return _limpiar_obligatorio(valor)

    @field_validator("direccion", "correo", "telefono", mode="before")
    @classmethod
    def limpiar_opcionales(cls, valor: object) -> str | None:
        return _limpiar_opcional(valor)
