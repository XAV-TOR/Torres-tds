"""Plazos en días hábiles, como los cuenta el SRI en sus actos.

Regla de los actos (p. ej. requerimientos de información y oficios de ampliación): el plazo se cuenta «a partir
del siguiente día hábil de la notificación»; no cuentan sábados, domingos ni feriados (art. 12 del Código
Tributario). La ampliación no puede exceder la mitad del plazo original y debe pedirse antes de que venza
(art. 161 del Código Orgánico Administrativo); se cuenta desde la notificación del oficio que la concede.

Los feriados son datos (tabla `feriado`), nunca constantes en el código.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable


def es_habil(dia: date, feriados: set[date]) -> bool:
    return dia.weekday() < 5 and dia not in feriados


def vencimiento(notificacion: date, dias_habiles: int, feriados: Iterable[date] = ()) -> date:
    """Último día del plazo: se cuentan `dias_habiles` días hábiles desde el día siguiente a la notificación."""
    if dias_habiles < 1:
        raise ValueError("el plazo debe ser de al menos un día hábil")
    libres = set(feriados)
    dia, contados = notificacion, 0
    while contados < dias_habiles:
        dia += timedelta(days=1)
        if es_habil(dia, libres):
            contados += 1
    return dia


def dias_habiles_restantes(hoy: date, venc: date, feriados: Iterable[date] = ()) -> int:
    """Días hábiles que quedan desde mañana hasta el vencimiento inclusive (0 si vence hoy; negativo si venció)."""
    libres = set(feriados)
    if hoy > venc:
        return -sum(1 for n in range(1, (hoy - venc).days + 1) if es_habil(venc + timedelta(days=n), libres))
    return sum(1 for n in range(1, (venc - hoy).days + 1) if es_habil(hoy + timedelta(days=n), libres))


@dataclass
class ControlAmpliacion:
    procede: bool
    maximo: int
    motivo: str | None = None


def controlar_ampliacion(dias_originales: int, dias_pedidos_o_concedidos: int, solicitada: date | None,
                         vencimiento_original: date) -> ControlAmpliacion:
    """Verifica una ampliación contra el art. 161 COA: no más de la mitad y pedida antes del vencimiento."""
    maximo = dias_originales // 2
    if solicitada is not None and solicitada > vencimiento_original:
        return ControlAmpliacion(False, maximo, "se pidió después del vencimiento: un plazo vencido no se amplía")
    if dias_pedidos_o_concedidos > maximo:
        return ControlAmpliacion(False, maximo, f"excede la mitad del plazo original (máximo {maximo} días hábiles)")
    return ControlAmpliacion(True, maximo)
