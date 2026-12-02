"""Schemas de empleados."""

from datetime import date, time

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


class EmpleadoOut(BaseModel):
    id_empleado: int
    nombres: str
    apellidos: str
    dni: str | None = None
    telefono: str | None = None
    id_cargo_actual: int | None = None
    cargo_actual: str | None = None
    estado: bool
    total_registros: int = 0


class EmpleadoCreate(BaseModel):
    nombres: str
    apellidos: str
    dni: str
    telefono: str | None = None
    id_cargo: int

    @field_validator("nombres", "apellidos", "dni", mode="before")
    @classmethod
    def limpiar_obligatorios(cls, valor: object) -> str:
        return _limpiar_obligatorio(valor)

    @field_validator("telefono", mode="before")
    @classmethod
    def limpiar_opcional(cls, valor: object) -> str | None:
        return _limpiar_opcional(valor)


class CargoAsignacion(BaseModel):
    id_cargo: int


class HistorialCargoOut(BaseModel):
    id_empleado_cargo: int
    nombre_cargo: str
    fecha_inicio: date | None = None
    fecha_fin: date | None = None
    estado: str


class HistorialRecojoEmpleadoOut(BaseModel):
    id_recojo: int
    fecha_recojo: date | None = None
    hora_recojo: str | time | None = None
    cliente: str | None = None
    centro_reciclaje: str | None = None
    vehiculo_placa: str | None = None
    rol_en_recojo: str | None = None
    estado_recojo: str | None = None
    total_kg: float | None = None
