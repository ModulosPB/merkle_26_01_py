"""OpenAI simulado para las pruebas (POST /v1/responses).

El comportamiento depende de una marca dentro del texto del prompt:

    [401]          -> 401 invalid_api_key
    [429-siempre]  -> 429 siempre
    [429-una-vez]  -> 429 la primera vez, 200 después
    [sin-texto]    -> 200 pero sin texto en output
    [lento]        -> tarda 1,5 s
    (otro)         -> 200 con "Respuesta a: <texto>"

Cada petición recibida se anota (hora, pid, texto) en memoria y, si existe la
variable FAKE_LOG, también en ese fichero (una línea JSON por petición).
"""
import asyncio
import json
import os
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

RECIBIDAS: list[dict] = []
_vistas_429: set[str] = set()


def _anotar(texto: str) -> None:
    reg = {"t": time.time(), "pid": os.getpid(), "input": texto}
    RECIBIDAS.append(reg)
    ruta = os.environ.get("FAKE_LOG")
    if ruta:
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(json.dumps(reg) + "\n")


def _error(estado: int, codigo: str, mensaje: str) -> JSONResponse:
    return JSONResponse(
        {"error": {"message": mensaje, "type": codigo, "code": codigo}}, status_code=estado
    )


app = FastAPI()


@app.post("/v1/responses")
async def responses(request: Request):
    cuerpo = await request.json()
    texto = str(cuerpo.get("input", ""))
    _anotar(texto)

    if "[lento]" in texto:
        await asyncio.sleep(1.5)
    if "[401]" in texto:
        return _error(401, "invalid_api_key", "Incorrect API key provided: sk-***")
    if "[429-siempre]" in texto:
        return _error(429, "rate_limit_exceeded", "Rate limit reached")
    if "[429-una-vez]" in texto and texto not in _vistas_429:
        _vistas_429.add(texto)
        return _error(429, "rate_limit_exceeded", "Rate limit reached")
    if "[sin-texto]" in texto:
        return {"output": []}
    return {
        "output": [
            {"content": [{"type": "output_text", "text": f"Respuesta a: {texto}"}]}
        ]
    }
