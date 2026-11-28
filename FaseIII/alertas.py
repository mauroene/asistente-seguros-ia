"""Evaluación de AL_FALLOS con la política operativa de Actividad 8."""

from collections import deque
from datetime import datetime, timezone
from uuid import uuid4


class AlertaFallos:
    def __init__(self, politica):
        self.regla = politica["reglas"]["fallos_internos"]
        self.sanas_para_cerrar = politica["control_ruido"]["evaluaciones_sanas_para_cerrar"]
        self.ventana = deque(maxlen=self.regla["ventana_larga"])
        self.alerta_id = None
        self.sanas = 0
        self.suprimidas = 0

    def observar(self, codigo, revision, solicitud_id):
        """Evalúa una nueva consulta válida y devuelve una transición cuando corresponde."""
        self.ventana.append(200 <= codigo < 300)
        regla = self.regla
        if len(self.ventana) < regla["minimo"]:
            return None

        larga = list(self.ventana)
        corta = larga[-regla["ventana_corta"]:]
        malas_corta = corta.count(False)
        malas_larga = larga.count(False)
        presupuesto = 1 - regla["slo"]
        burn_corto = malas_corta / len(corta) / presupuesto
        burn_largo = malas_larga / len(larga) / presupuesto
        condicion = (
            burn_corto >= regla["burn_rate_corto"] - 1e-9
            and burn_largo >= regla["burn_rate_largo"] - 1e-9
        )
        sana = len(larga) == regla["ventana_larga"] and 1 - malas_larga / len(larga) >= regla["slo"] - 1e-12

        if condicion:
            self.sanas = 0
            if self.alerta_id is not None:
                self.suprimidas += 1
                return None
            self.alerta_id = uuid4().hex
            estado = "abierta"
        elif self.alerta_id is not None:
            self.sanas = self.sanas + 1 if sana else 0
            if self.sanas < self.sanas_para_cerrar:
                return None
            estado = "cerrada"
        else:
            return None

        evento = {
            "fecha_utc": datetime.now(timezone.utc).isoformat(),
            "regla": regla["id"],
            "prioridad": regla["prioridad"],
            "runbook": regla["runbook"],
            "alerta_id": self.alerta_id,
            "solicitud": solicitud_id,
            "estado": estado,
            "revision": revision,
            "http": codigo,
            "n_corta": len(corta),
            "n_larga": len(larga),
            "fallos_corta": malas_corta,
            "fallos_larga": malas_larga,
            "burn_corto": round(burn_corto, 6),
            "burn_largo": round(burn_largo, 6),
        }
        if estado == "cerrada":
            self.alerta_id = None
            self.sanas = 0
        return evento
