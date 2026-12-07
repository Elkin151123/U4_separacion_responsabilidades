"""Módulo refactorizado de evaluación de microcréditos.

Separa explícitamente las responsabilidades en tres fronteras arquitectónicas:
1. CAPA DE DATOS INMUTABLES: Estructuras congeladas sin mutación de estado.
2. NÚCLEO DE CÁLCULOS PUROS: Funciones deterministas con transparencia referencial.
3. CAPA CONTENEDORA DE ACCIONES: Orquestación de E/S, reloj, API externa y auditoría.
"""

from dataclasses import dataclass

# ==============================================================================
# FRONTERA 1: CAPA DE DATOS INMUTABLES
# ==============================================================================


@dataclass(frozen=True)
class SolicitudEvaluacion:
    """Datos inmutables de entrada necesarios para evaluar una solicitud."""

    cedula: str
    nombre: str
    ingresos: float
    deudas: float
    es_socio_vip: bool
    monto_solicitado: float
    plazo_meses: int
    score_buro: int
    fecha_evaluacion: str


@dataclass(frozen=True)
class DictamenCredito:
    """Resultado inmutable generado por el núcleo puro de evaluación."""

    cedula: str
    aprobado: bool
    cuota_mensual: float
    tasa_aplicada: float
    fecha: str


# ==============================================================================
# FRONTERA 2: NÚCLEO DE CÁLCULOS PUROS (100% determinista, sin E/S ni mutación)
# ==============================================================================

PORCENTAJE_CAPACIDAD: float = 0.40
TASA_ESTANDAR: float = 0.12
TASA_VIP: float = 0.09
SCORE_MINIMO: int = 650


def calcular_capacidad_pago(ingresos: float, deudas: float) -> float:
    """Calcula el 40% del ingreso neto disponible como capacidad máxima de cuota."""
    return (ingresos - deudas) * PORCENTAJE_CAPACIDAD


def calcular_cuota_estimada(monto_solicitado: float, plazo_meses: int) -> float:
    """Calcula la cuota estimada preliminar usando la tasa estándar del 12%."""
    if plazo_meses <= 0:
        raise ValueError("El plazo en meses debe ser mayor que cero")
    return (monto_solicitado / plazo_meses) * (1 + TASA_ESTANDAR)


def evaluar_aprobacion(
    score_buro: int,
    cuota_estimada: float,
    capacidad_pago: float,
) -> bool:
    """Determina si la solicitud cumple el score mínimo y la capacidad de pago."""
    return (score_buro >= SCORE_MINIMO) and (cuota_estimada <= capacidad_pago)


def determinar_tasa(aprobado: bool, es_socio_vip: bool) -> float:
    """Asigna la tasa preferencial VIP (9%) solo si está aprobado y es socio VIP."""
    return TASA_VIP if (aprobado and es_socio_vip) else TASA_ESTANDAR


def calcular_cuota_mensual(
    monto_solicitado: float,
    plazo_meses: int,
    tasa: float,
) -> float:
    """Calcula la cuota mensual final redondeada a 2 decimales."""
    if plazo_meses <= 0:
        raise ValueError("El plazo en meses debe ser mayor que cero")
    return round((monto_solicitado / plazo_meses) * (1 + tasa), 2)


def evaluar_solicitud(solicitud: SolicitudEvaluacion) -> DictamenCredito:
    """Evalúa de forma pura y determinista una solicitud de microcrédito."""
    capacidad = calcular_capacidad_pago(solicitud.ingresos, solicitud.deudas)
    cuota_estimada = calcular_cuota_estimada(
        solicitud.monto_solicitado,
        solicitud.plazo_meses,
    )
    aprobado = evaluar_aprobacion(
        solicitud.score_buro,
        cuota_estimada,
        capacidad,
    )
    tasa_final = determinar_tasa(aprobado, solicitud.es_socio_vip)
    cuota_mensual = calcular_cuota_mensual(
        solicitud.monto_solicitado,
        solicitud.plazo_meses,
        tasa_final,
    )

    return DictamenCredito(
        cedula=solicitud.cedula,
        aprobado=aprobado,
        cuota_mensual=cuota_mensual,
        tasa_aplicada=tasa_final,
        fecha=solicitud.fecha_evaluacion,
    )


# ==============================================================================
# FRONTERA 3: CAPA CONTENEDORA DE ACCIONES (E/S, reloj, API y estado global)
# ==============================================================================

from dataclasses import asdict
import datetime
import random

DB_CLIENTES: dict[str, dict] = {
    "0912345678": {
        "nombre": "Ana Torres",
        "ingresos": 1200.0,
        "deudas": 300.0,
        "es_socio_vip": True,
    },
    "0987654321": {
        "nombre": "Carlos Ruiz",
        "ingresos": 650.0,
        "deudas": 400.0,
        "es_socio_vip": False,
    },
}
HISTORIAL_AUDITORIA: list[dict] = []


def leer_cliente(cedula: str) -> dict:
    """Acción de lectura: consulta el registro del cliente en la BD simulada."""
    cliente = DB_CLIENTES.get(cedula)
    if not cliente:
        raise ValueError("Cliente no encontrado")
    return dict(cliente)


def consultar_api_buro(cedula: str) -> int:
    """Acción no determinista: simula consulta a una API externa de buró."""
    _ = cedula
    return random.choice([580, 720, 810])


def registrar_auditoria(cliente: dict, dictamen: DictamenCredito) -> None:
    """Acción de escritura: actualiza estado sin mutar el diccionario de entrada."""
    DB_CLIENTES[dictamen.cedula] = {
        **cliente,
        "ultima_evaluacion": dictamen.fecha,
    }
    HISTORIAL_AUDITORIA.append(asdict(dictamen))
    print(
        f"[LOG {dictamen.fecha}] Solicitud procesada para "
        f"{cliente['nombre']}: {dictamen.aprobado}"
    )


def ejecutar_flujo_credito(
    cedula: str,
    monto_solicitado: float,
    plazo_meses: int,
) -> DictamenCredito:
    """Orquestador frontera: Leer Estado -> Calcular Decisión -> Escribir Estado."""
    # 1. Leer Estado (Acciones de entrada)
    cliente = leer_cliente(cedula)
    score_buro = consultar_api_buro(cedula)
    fecha_actual = datetime.date.today().isoformat()

    solicitud = SolicitudEvaluacion(
        cedula=cedula,
        nombre=cliente["nombre"],
        ingresos=cliente["ingresos"],
        deudas=cliente["deudas"],
        es_socio_vip=cliente["es_socio_vip"],
        monto_solicitado=monto_solicitado,
        plazo_meses=plazo_meses,
        score_buro=score_buro,
        fecha_evaluacion=fecha_actual,
    )

    # 2. Calcular Decisión (Núcleo 100% puro)
    dictamen = evaluar_solicitud(solicitud)

    # 3. Escribir Estado (Acciones de salida)
    registrar_auditoria(cliente, dictamen)
    return dictamen


if __name__ == "__main__":
    resultado = ejecutar_flujo_credito("0912345678", 2400.0, 12)
    print("Dictamen:", resultado)
