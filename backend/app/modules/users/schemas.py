"""Contratos de entrada y salida del módulo de usuarios."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

VALID_ROLES = frozenset({"viewer", "analyst", "admin"})


class RoleAssignment(BaseModel):
    """Conjunto de roles a asignar a un usuario."""

    roles: list[str] = Field(min_length=1, max_length=len(VALID_ROLES))

    @field_validator("roles")
    @classmethod
    def validate_roles(cls, value: list[str]) -> list[str]:
        """Rechaza roles desconocidos y duplicados."""
        if len(set(value)) != len(value) or not set(value).issubset(VALID_ROLES):
            raise ValueError("roles debe contener valores únicos entre viewer, analyst y admin")
        return value
