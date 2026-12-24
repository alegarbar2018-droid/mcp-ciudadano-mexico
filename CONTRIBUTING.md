# Cómo colaborar

Gracias por ayudar. Puedes corregir un dato, reportar una orientación
equivocada o mejorar el código.

## Reglas que no cambian

1. **Nada inventado.** Ningún nombre, correo, teléfono, ley o dirección web
   entra sin una fuente oficial, su URL exacta y la fecha en que se revisó.
   Si no consta, se queda como `pendiente_verificacion`.
2. **Nada personal.** Solo contactos institucionales publicados. Nunca correos
   o cuentas personales, ni datos de quienes reportan.
3. **El mismo trato para todos.** Ni el código ni los textos distinguen por
   partido, gobierno o persona.
4. **La persona decide.** El servidor no envía mensajes, y todo registro de un
   envío, resultado o borrado exige su confirmación.

El detalle está en la [guía ciudadana](docs/guia-ciudadana.md).

## Reportar un error

Hay [dos formularios](https://github.com/alegarbar2018-droid/mcp-ciudadano-mexico/issues/new/choose):
uno para corregir un dato y otro para cuando la orientación o la carta
salieron mal. Pon la frase que escribiste, el estado y municipio, lo que
respondió y a quién le tocaba, con la fuente si la tienes. No pongas tu nombre,
domicilio ni folio.

## Corregir datos

El catálogo se genera: no edites a mano los JSON de
`src/mcp_ciudadano_mexico/`. Corrige los datos de origen en `data/` y corre:

```bash
python3 scripts/pipeline.py --sin-red
```

Cómo se arma y qué significa cada nivel de evidencia:
[docs/catalogo-nacional.md](docs/catalogo-nacional.md). Cómo verificar
funcionarios: [docs/verificacion-por-estado.md](docs/verificacion-por-estado.md).

## Trabajar en el código

Solo hace falta Python 3.10 o superior; no hay dependencias.

```bash
python3 -m unittest discover -s tests
python3 scripts/validate_datos.py
PYTHONPATH=src python3 -m mcp_ciudadano_mexico.server   # servidor por stdio
```

| Archivo | Qué contiene |
|---|---|
| `server.py` | Protocolo MCP, herramientas, prompts y validación |
| `temas.py`, `competencia.py`, `emergencias.py` | Reconocer el problema y las señales de peligro |
| `ruteo.py`, `responsables.py`, `territorio.py` | A quién le toca y dónde |
| `escritos.py`, `fundamentos.json` | Redacción de los escritos, tono por escalones y leyes que se citan |
| `textos_por_tema.py` | Cómo se dice cada tema en la carta: qué se pide, qué mejora, qué se pregunta y qué se adjunta |
| `delicado.py`, `privacidad.py` | Delitos y abusos contados con rodeos; datos personales y de menores que no deben salir |
| `senales.py` | Lo que pide más cuidado al escribir: delitos, insultos, cobros de una casa |
| `destinatarios.py` | A quién va cada escrito y a quién se copia |
| `casos.py`, `store.py` | Casos, plazos y base SQLite |
| `catalogo.py`, `jev.py` | Lectura del catálogo y clasificación |
| `api/mcp.py` | Servidor HTTP y sitio en Vercel |

- Para agregar una herramienta, define su esquema en `TOOLS` y un método con
  el mismo nombre en `Almacen`. Las pruebas revisan que coincidan.
- Si guarda o lee casos, no la agregues a `HERRAMIENTAS_REMOTAS`: el servidor
  público no tiene base ni autenticación.
- Las pruebas no usan la red. No llames desde ellas a sitios de gobierno ni a
  OpenRouter.
- Los textos para la gente van en español claro, sin tecnicismos.
- Todo cambio de conducta lleva una prueba y una línea en
  [CHANGELOG.md](CHANGELOG.md). La versión se cambia solo en `__init__.py`.

## Seguridad

No publiques llaves ni bases de casos. Si encuentras una falla que exponga
datos personales, usa «Report a vulnerability» en la pestaña *Security* de
GitHub si está disponible; si no, abre un *issue* sin los detalles y pide un
canal privado.
