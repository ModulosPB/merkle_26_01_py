"""Cliente de la Responses API de OpenAI (equivale a OpenAIService).

Solo se ocupa de la comunicación: no toca la base de datos, no espera turnos
y no reintenta. Los mensajes de error siguen el formato de la versión Java,
porque el cliente web los interpreta:

    OpenAI HTTP 401 (invalid_api_key): Incorrect API key provided: ...
"""
import httpx

from app.errors import OpenAIError

LONGITUD_MAXIMA_MENSAJE = 1000  # tamaño de prompt.mensaje_error


def _recortar(mensaje: str) -> str:
    if len(mensaje) <= LONGITUD_MAXIMA_MENSAJE:
        return mensaje
    return mensaje[: LONGITUD_MAXIMA_MENSAJE - 1] + "…"


def _describir_error(resp: httpx.Response) -> str:
    codigo_openai = ""
    detalle = ""
    cuerpo = resp.text
    if cuerpo and cuerpo.strip():
        try:
            error = resp.json().get("error", {})
            if isinstance(error, dict):
                codigo_openai = str(error.get("code") or error.get("type") or "")
                detalle = str(error.get("message") or "")
        except ValueError:
            detalle = cuerpo  # no es JSON: se guarda el texto tal cual
    mensaje = f"OpenAI HTTP {resp.status_code}"
    if codigo_openai.strip():
        mensaje += f" ({codigo_openai})"
    detalle = detalle.strip() or resp.reason_phrase or "sin detalle en la respuesta"
    return _recortar(f"{mensaje}: {detalle}")


def _extraer_texto(datos: dict) -> str:
    partes: list[str] = []
    for elemento in datos.get("output") or []:
        for parte in (elemento or {}).get("content") or []:
            if isinstance(parte, dict) and parte.get("type") == "output_text":
                partes.append(str(parte.get("text", "")))
    texto = "".join(partes)
    if not texto:
        raise OpenAIError("OpenAI HTTP 502: la respuesta no contiene texto", 502)
    return texto


class ClienteOpenAI:
    def __init__(
        self,
        api_key: str,
        model: str,
        url: str,
        timeout: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._model = model
        self._url = url
        self._http = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
            transport=transport,
        )

    async def enviar_prompt(self, texto: str) -> str:
        try:
            resp = await self._http.post(
                self._url, json={"model": self._model, "input": texto}
            )
        except httpx.HTTPError as e:
            raise OpenAIError(
                _recortar(
                    "No se ha podido establecer comunicación con OpenAI: "
                    f"{type(e).__name__}: {e}"
                ),
                503,
            ) from e

        if resp.is_error:
            raise OpenAIError(_describir_error(resp), resp.status_code)
        if not resp.content:
            raise OpenAIError("OpenAI HTTP 502: respuesta vacía", 502)
        try:
            datos = resp.json()
        except ValueError as e:
            raise OpenAIError(
                "OpenAI HTTP 502: no se ha podido interpretar la respuesta JSON", 502
            ) from e
        return _extraer_texto(datos)

    async def cerrar(self) -> None:
        await self._http.aclose()
