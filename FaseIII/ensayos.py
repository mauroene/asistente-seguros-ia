"""Controles de interfaz y recuperación para el despliegue académico."""

from contextlib import contextmanager
import json
import logging
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from alertas import AlertaFallos
from modelo import RAIZ
from servicio import servidor


@contextmanager
def servicio_temporal(api, puerto=0):
    with servidor(api, puerto) as http:
        hilo = Thread(target=http.serve_forever)
        hilo.start()
        try:
            yield http
        finally:
            http.shutdown()
            hilo.join()


def verificar_interfaz(base, salud):
    from streamlit.testing.v1 import AppTest

    with patch.dict("os.environ", {"VIDASEGURA_API": base}):
        app = AppTest.from_file(str(Path(__file__).with_name("interfaz.py"))).run()
        assert not app.exception and not app.error
        assert salud["revision"] in app.caption[0].value
        app.text_area[0].set_value("¿Cuánto cuesta el seguro de vida?")
        app.button[0].click().run()
        assert not app.exception and not app.error
        assert app.success[0].value == "QUOTE"
    return {"revision": salud["revision"], "categoria": "QUOTE"}


def ensayar_recuperacion(api_estable, salud, solicitar, verificar_http):
    candidata = {**salud, "revision": f"{salud['revision']}-ensayo"}
    ruta_politica = RAIZ.parent / "Actividad8/codigo/configuracion/alertas_configuracion_final.json"
    politica = json.loads(ruta_politica.read_text(encoding="utf-8"))
    alerta = AlertaFallos(politica)
    bitacora = []
    solicitudes = 0
    cuerpo = json.dumps({"texto": "¿Cuánto cuesta el seguro de vida?"}).encode()

    def observar(codigo, revision):
        nonlocal solicitudes
        solicitudes += 1
        evento = alerta.observar(codigo, revision, solicitudes)
        if evento:
            bitacora.append(evento)
            logging.info("%s", json.dumps(evento))


    def api_candidata(entorno, responder):
        if entorno["PATH_INFO"] == "/salud":
            salida = json.dumps(candidata).encode()
            responder("200 OK", [("Content-Type", "application/json")])
        else:
            salida = b'{"error":"Fallo simulado"}'
            responder("503 Service Unavailable", [("Content-Type", "application/json")])
        return [salida]

    with servicio_temporal(api_candidata) as http:
        puerto = http.server_port
        base = f"http://127.0.0.1:{puerto}"
        assert solicitar(base, "/salud") == (200, candidata)
        # Una observación adicional comprueba que un episodio activo no se vuelve a abrir.
        for _ in range(alerta.regla["minimo"] + 1):
            codigo, _ = solicitar(base, "/clasificar", cuerpo)
            assert codigo == 503
            observar(codigo, candidata["revision"])
        assert [evento["estado"] for evento in bitacora] == ["abierta"]
        assert alerta.suprimidas == 1

    with servicio_temporal(api_estable, puerto) as http:
        controles, _ = verificar_http(http, salud)
        for _ in range(alerta.regla["ventana_larga"] + alerta.sanas_para_cerrar - 1):
            codigo, resultado = solicitar(base, "/clasificar", cuerpo)
            assert codigo == 200 and resultado["categoria"] == "QUOTE"
            observar(codigo, salud["revision"])
            if alerta.alerta_id is None:
                break

    assert [evento["estado"] for evento in bitacora] == ["abierta", "cerrada"]
    assert bitacora[0]["alerta_id"] == bitacora[1]["alerta_id"]
    return {
        "modo": "simulacion",
        "politica": str(ruta_politica.relative_to(RAIZ.parent)),
        "eventos": bitacora,
        "solicitudes_evaluadas": solicitudes,
        "duplicados_suprimidos": alerta.suprimidas,
        "controles_recuperacion": controles,
    }
