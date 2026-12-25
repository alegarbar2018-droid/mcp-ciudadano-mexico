# Jev (TypeSafe) vía OpenRouter

Jev decide; el catálogo pone los hechos. Jev clasifica tema, nivel, tipo de
caso, urgencia y riesgo con opciones acotadas. Funcionario, rol, contacto,
fuente y fecha salen de `catalogo_jev.json`, nunca de la imaginación del
modelo.

## Configuración decidida

- Modelo: `typesafe/jev-1.16`
- Endpoint principal: `POST https://openrouter.ai/api/v1/decisions`
- Endpoint alternativo: `POST https://openrouter.ai/api/v1/systemone`
- Llave: `OPENROUTER_API_KEY`, **solo** variable de entorno local o de
  Vercel. Nunca en repo, chat, README, cliente público ni logs.
- Interruptor de gasto: `MCP_JEV_ENABLED=1`. Sin ese valor el cliente no
  llama aunque exista llave, para que el MCP público no gaste por abuso.

En Vercel: Project → Settings → Environment Variables → agregar
`OPENROUTER_API_KEY` (Production) y, solo cuando se quiera activar gasto,
`MCP_JEV_ENABLED=1`. Redeploy después de cambiar variables. No pegar la
llave en chat para “probar”: se carga en el panel seguro o en el entorno.

Local:

```bash
export OPENROUTER_API_KEY="…"   # en tu terminal, no en archivos del repo
export MCP_JEV_ENABLED=1
```

## Estado actual

Corte: 2026-12-24. Una prueba compara estas cifras con `catalogo_jev.json`.

| Dato | Cantidad |
|---|---|
| Temas | 47 |
| Roles | 307 |
| Palabras clave | 1,649 |
| Ejemplos ciudadanos | 107 |
| Anti-ejemplos | 141 |
| Funcionarios enlazados | 255 |
| Nodos sin titular confirmado | 2,550 |

Cada funcionario trae `titular_estado`, y su contacto trae `email_estado` y
`email_uso`: dicen con qué evidencia consta el nombre y para qué sirve el
correo. El significado está en [catalogo-nacional.md](catalogo-nacional.md).
Los nodos no se repiten aquí: viven en `catalogo_nacional.json`.

El archivo se genera junto con los demás:

```bash
python3 scripts/pipeline.py --sin-red
python3 -m unittest discover -s tests
```

Si cambias `TEMAS` en `temas.py`, vuelve a correr el proceso: el
validador falla mientras `catalogo_jev.json` esté desactualizado.

## Preguntas y dos etapas

Etapa 1 (`preguntas_jev.etapa1.questions`): Choice `tema` (los temas
más `otro_no_claro`), Choice `nivel`, Choice `tipo_caso`, Score
`urgencia` (5 niveles), Noul `riesgo_inmediato`, `falta_territorio`,
`hay_corrupcion`. Todas ≤255 opciones.

Etapa 2: Choice de funcionario/rol generado filtrando el catálogo por
tema y territorio, opciones = id del catálogo + `sin_candidato_verificado`,
máximo 255. Si los candidatos exceden 255 (ej. 570 municipios de Oaxaca),
se filtra primero por estado/municipio declarado y luego por bloques
≤255. Nunca se mandan los 2,478 municipios en un solo Choice.

## Fallback

Sin llave, con `MCP_JEV_ENABLED` apagado, error de red/HTTP, respuesta
inválida o confianza Jev < 0.60: fallback determinista por las
palabras clave del catálogo (`jev.fallback_palabras_clave`), con score y
alternativas. Si el tema es `otro_no_claro`, se pide el dato faltante en
vez de adivinar responsable.

## Herramienta MCP

Jev solo actúa en `catalogo_jev`. `identificar_competencia`, que es la que
usa el sitio, clasifica siempre por palabras clave y no lo llama, aunque haya
llave.

`catalogo_jev` devuelve resumen, endpoints/modelo, request etapa 1 listo
sin llave, clasificación (Jev solo si llave + habilitado; si no,
fallback) y candidatos etapa 2. Disponible en local y en el remoto
público; el remoto quita la llave al arrancar y no gasta, salvo que quien
lo opera ponga además `MCP_JEV_REMOTO=1`.

## Prueba real verificada

El 2026-12-24 se probó una llamada real vía conector
`custom.openrouter-jev` (Secure Vault, sin llave en repo/chat) a
`POST https://openrouter.ai/api/v1/decisions` con
`typesafe/jev-1.16` para luminaria en Prados de Aragón, Nezahualcóyotl
57179. Resultado: modelo `typesafe/jev-1.16-20261216`, tema
`alumbrado` confianza 1, nivel `municipal` confianza 1, tipo
`arreglar` confianza 0.92, urgencia 2.56/4, riesgo inmediato 0.05,
falta territorio 0.06, corrupción 0.01. Uso: 4631 tokens de entrada,
costo reportado 0.000097251 USD. El responsable concreto sigue saliendo
del catálogo: Servicios Públicos de Nezahualcóyotl, Bulfrano Martínez
Soto, correo institucional verificado.
