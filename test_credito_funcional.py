"""Pruebas unitarias deterministas sin mocks sobre el núcleo de cálculos puros.

Verifica exclusivamente las fronteras de Datos Inmutables y Cálculos Puros
de `credito_funcional`, sin utilizar mocks, stubs ni parches de BD, red o reloj.
"""

from dataclasses import FrozenInstanceError
import unittest

from credito_funcional import (
    DictamenCredito,
    SolicitudEvaluacion,
    calcular_capacidad_pago,
    calcular_cuota_estimada,
    calcular_cuota_mensual,
    determinar_tasa,
    evaluar_aprobacion,
    evaluar_solicitud,
)


def _crear_solicitud(
    *,
    cedula: str = "0912345678",
    nombre: str = "Ana Torres",
    ingresos: float = 1200.0,
    deudas: float = 300.0,
    es_socio_vip: bool = True,
    monto_solicitado: float = 2400.0,
    plazo_meses: int = 12,
    score_buro: int = 750,
    fecha_evaluacion: str = "2026-12-07",
) -> SolicitudEvaluacion:
    """Fábrica pura auxiliar para construir datos de prueba inmutables."""
    return SolicitudEvaluacion(
        cedula=cedula,
        nombre=nombre,
        ingresos=ingresos,
        deudas=deudas,
        es_socio_vip=es_socio_vip,
        monto_solicitado=monto_solicitado,
        plazo_meses=plazo_meses,
        score_buro=score_buro,
        fecha_evaluacion=fecha_evaluacion,
    )


class TestNucleoCreditoPuro(unittest.TestCase):
    """Suite determinista sobre la capa de datos y núcleo puro."""

    def test_aprobada_con_tasa_vip(self) -> None:
        solicitud = _crear_solicitud(score_buro=750, es_socio_vip=True)
        dictamen = evaluar_solicitud(solicitud)

        self.assertEqual(
            dictamen,
            DictamenCredito(
                cedula="0912345678",
                aprobado=True,
                cuota_mensual=218.0,
                tasa_aplicada=0.09,
                fecha="2026-12-07",
            ),
        )

    def test_aprobada_estandar(self) -> None:
        solicitud = _crear_solicitud(score_buro=720, es_socio_vip=False)
        dictamen = evaluar_solicitud(solicitud)

        self.assertTrue(dictamen.aprobado)
        self.assertEqual(dictamen.tasa_aplicada, 0.12)
        self.assertEqual(dictamen.cuota_mensual, 224.0)

    def test_rechazada_por_score_insuficiente(self) -> None:
        solicitud = _crear_solicitud(score_buro=580, es_socio_vip=True)
        dictamen = evaluar_solicitud(solicitud)

        self.assertFalse(dictamen.aprobado)
        self.assertEqual(dictamen.tasa_aplicada, 0.12)
        self.assertEqual(dictamen.cuota_mensual, 224.0)

    def test_rechazada_por_capacidad_excedida(self) -> None:
        solicitud = _crear_solicitud(
            cedula="0987654321",
            nombre="Carlos Ruiz",
            ingresos=650.0,
            deudas=400.0,
            es_socio_vip=False,
            monto_solicitado=2400.0,
            plazo_meses=12,
            score_buro=810,
        )
        dictamen = evaluar_solicitud(solicitud)

        self.assertFalse(dictamen.aprobado)
        self.assertEqual(dictamen.tasa_aplicada, 0.12)
        self.assertEqual(dictamen.cuota_mensual, 224.0)

    def test_limites_score_650_y_649(self) -> None:
        aprobado = evaluar_solicitud(_crear_solicitud(score_buro=650, es_socio_vip=False))
        rechazado = evaluar_solicitud(_crear_solicitud(score_buro=649, es_socio_vip=False))

        self.assertTrue(aprobado.aprobado)
        self.assertFalse(rechazado.aprobado)

    def test_limite_capacidad_exacta(self) -> None:
        # (1200 - 500) * 0.40 = 280.0 == cuota_estimada(3000, 12) = 280.0
        solicitud_exacta = _crear_solicitud(
            ingresos=1200.0,
            deudas=500.0,
            monto_solicitado=3000.0,
            plazo_meses=12,
            score_buro=700,
            es_socio_vip=False,
        )
        solicitud_excedida = _crear_solicitud(
            ingresos=1200.0,
            deudas=500.0,
            monto_solicitado=3000.12,
            plazo_meses=12,
            score_buro=700,
            es_socio_vip=False,
        )

        self.assertTrue(evaluar_solicitud(solicitud_exacta).aprobado)
        self.assertFalse(evaluar_solicitud(solicitud_excedida).aprobado)

    def test_transparencia_referencial_determinismo(self) -> None:
        solicitud = _crear_solicitud(score_buro=750, es_socio_vip=True)
        resultados = [evaluar_solicitud(solicitud) for _ in range(5)]

        for resultado in resultados[1:]:
            self.assertEqual(resultado, resultados[0])

    def test_inmutabilidad_datos(self) -> None:
        solicitud = _crear_solicitud()
        dictamen = evaluar_solicitud(solicitud)

        with self.assertRaises(FrozenInstanceError):
            solicitud.ingresos = 9999.0  # type: ignore[misc]

        with self.assertRaises(FrozenInstanceError):
            dictamen.aprobado = False  # type: ignore[misc]

    def test_funciones_puras_individuales(self) -> None:
        self.assertAlmostEqual(calcular_capacidad_pago(1200.0, 300.0), 360.0)
        self.assertAlmostEqual(calcular_cuota_estimada(2400.0, 12), 224.0)
        self.assertTrue(evaluar_aprobacion(650, 224.0, 224.0))
        self.assertFalse(evaluar_aprobacion(649, 224.0, 224.0))
        self.assertEqual(determinar_tasa(True, True), 0.09)
        self.assertEqual(determinar_tasa(True, False), 0.12)
        self.assertEqual(determinar_tasa(False, True), 0.12)
        self.assertEqual(calcular_cuota_mensual(2400.0, 12, 0.09), 218.0)

        with self.assertRaises(ValueError):
            calcular_cuota_estimada(2400.0, 0)

        with self.assertRaises(ValueError):
            calcular_cuota_mensual(2400.0, -3, 0.12)


if __name__ == "__main__":
    unittest.main()
