# Catálogo nacional

Dice quién ocupa cada cargo, cómo escribirle y **con qué evidencia lo
sabemos**. Lo que no consta queda vacío y marcado como pendiente: nunca se
inventa un nombre, un correo, una foto ni una cuenta.

## Estado actual

Corte: 2026-12-24. Una prueba compara estas cifras con los datos.

| Dato | Cantidad |
|---|---|
| Nodos en total | 2,767 |
| Nodos de nivel federal | 90 |
| Nodos de nivel estatal | 102 |
| Nodos de nivel municipal | 2,478 |
| Nodos de nivel colonia | 97 |
| Personas en personas.json | 243 |
| Titular `verificado` | 162 |
| Titular `fuente_secundaria` | 71 |
| Titular `pendiente_confirmacion_oficial` | 10 |
| Municipios y alcaldías sin titular confirmado | 2,404 |
| Correos institucionales | 107 |
| Correo `verificado` | 68 |
| Correo `por_reverificar` | 29 |
| Correo `publicado_sin_url` | 10 |
| Fotos con imagen, crédito y página | 27 |

Un nodo es una institución o un territorio. `personas.json` tiene además 16
áreas del ayuntamiento de Nezahualcóyotl que no son nodos. Las colonias son
solo un piloto de Nezahualcóyotl.

## Niveles de evidencia

El nivel se calcula en `scripts/fuentes.py` a partir de la fuente citada.
Nadie puede declarar un dato como verificado a mano.

**Titular (`titular_estado`)**

- `verificado`: lo dice una página oficial (`.gob.mx` o una institución de la
  lista `HOSTS_OFICIALES`).
- `fuente_secundaria`: lo dicen la prensa, Wikipedia u otro sitio. El nombre
  se muestra, con el aviso de confirmarlo en el sitio oficial.
- `pendiente_confirmacion_oficial`: nombre probable. Por ejemplo, la única
  fuente es de un año anterior, o el encargo era de un mes, sesión o periodo
  sin fecha de fin publicada. No cuenta como titular en la cobertura.
- `pendiente_verificacion`: no hay nombre cargado.

**Correo (`contacto.email_estado`)**

- `verificado`: página oficial, con URL y fecha.
- `por_reverificar`: hay página, pero es de un año anterior, dudosa, o solo se
  vio en el buscador sin poder abrirla.
- `publicado_sin_url`: se tomó de un sitio oficial, pero no se guardó la
  página exacta.
- `pendiente_verificacion`: no hay correo cargado.

`contacto.email_uso` dice para qué sirve el correo: `titular`,
`secretaria_particular`, `atencion_ciudadana`, `general`, `transparencia`,
`quejas_oic`, `denuncia`, `tema_especifico` o `buzon_web`. Un correo de
transparencia, por ejemplo, solo recibe solicitudes de información.

**Vigencia y licencias**

- `vigente_hasta`: fin conocido del encargo, como una mesa directiva que rota.
  Una vez pasada esa fecha, el nombre puede ya no ser correcto.
- `en_funciones`: quién atiende mientras la persona titular tiene una licencia
  temporal. El escrito se dirige al cargo.

**Foto:** `verificada` exige imagen, crédito y página de origen. Una referencia
sin imagen queda como `referencia_sin_imagen`.

## Cómo se genera

```bash
python3 scripts/pipeline.py --sin-red   # regenera y valida, sin internet
python3 scripts/pipeline.py             # además vuelve a bajar los municipios del INEGI
```

El proceso es `data/` → `catalogo_nacional.json` → `personas.json` →
`catalogo_jev.json` → validadores. Los tres JSON de `src/` son resultado: no se
editan a mano. Con los mismos datos, el resultado es idéntico byte por byte.

| Archivo de `data/` | Contenido |
|---|---|
| `inegi-mgem.json` | Municipios y alcaldías, claves y población |
| `mapa-overview-*.json`, `mapa-colonias-neza-*.json` | Federación, estados y colonias piloto |
| `personas_mapa.json` | Alcaldías de CDMX y áreas de Nezahualcóyotl |
| `prioritarios_verificados.json`, `fragmento_capitales_grandes.json` | Municipios por `cvegeo` |
| `fragmento_estatal.json` | Congresos, poderes judiciales y dependencias estatales |
| `fragmento_federal_legislativo.json` | Dependencias federales y cámaras |
| `fragmento_verificacion_estados.json` | Lo aprobado por `aplicar_verificacion.py`, cuando existe |

## Corregir un dato

1. Edita el registro en el archivo de `data/` que le toca, con `fuente`,
   `fuente_url` y `verificado_en`. Si hay correo, agrega en `contacto`
   `email_fuente_url`, `email_verificado_en` y `email_uso`.
2. Corre `python3 scripts/pipeline.py --sin-red` y las pruebas.

Reglas al editar:

- Una clave con `null` **borra** el dato; una clave ausente lo conserva.
- Si cambia la persona titular, se borran el correo, el teléfono, la foto y la
  nota de la anterior. Solo quedan el sitio y el formulario. El registro debe
  traer su `rol`; si falta, el proceso se detiene. Para el proceso, un nombre
  escrito distinto es otra persona: si es la misma, no lo cambies sin volver a
  poner su contacto.
- Si el encargo es corto, como una mesa directiva, anota `vigente_hasta`. Si no
  se publicó la fecha, no la deduzcas: pide confirmarla en la `nota` y, si el
  periodo puede haber terminado, usa `pendiente_confirmacion_oficial`.
- Solo correos institucionales publicados. Nunca personales ni deducidos.
- Una clave desconocida o una URL con espacios detiene el proceso.

`scripts/validate_datos.py` también da avisos que no detienen nada: cargos
vencidos, suplencias terminadas, nombres por reconfirmar, encargos cortos sin
fecha de fin y páginas cuya dirección trae un año anterior. Para revisar muchos
registros por estado, usa [verificacion-por-estado.md](verificacion-por-estado.md).

## Uso responsable

Se manda un mensaje con folio, sin insultos ni datos personales. Si vence el
plazo, se escala citando el mismo folio. Solo se etiquetan cuentas
institucionales verificadas. Un acuse automático no cuenta como respuesta, y
el MCP no envía mensajes a autoridades. Más en
[guia-ciudadana.md](guia-ciudadana.md).
