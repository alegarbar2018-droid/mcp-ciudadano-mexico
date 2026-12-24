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

## Catálogo

`src/mcp_ciudadano_mexico/catalogo_jev.json` (v0.4.0, generado
2026-12-24) es reproducible:

```bash
python3 scripts/build_catalogo_jev.py
python3 scripts/validate_catalogo_jev.py
python3 -m unittest discover -s tests -v
```

Contenido: 22 temas, 143 roles, 492 palabras clave/sinónimos es-MX, 58
ejemplos ciudadano, 66 anti-ejemplos, 102 funcionarios enlazados por id
(98 de `personas.json` + 4 titulares verificados solo en nodo nacional:
Guadalajara, Monterrey, Mérida, Tijuana), 2,753 nodos nacionales con
territorio/temas/contacto o `pendiente_verificacion`, y preguntas Jev
Choice/Score/Noul listas.

Cobertura honesta: 86 nodos con titular, 2,667 con titular pendiente
(2,457 municipales, 64 estatales, 49 federales, 97 colonias piloto).
Correos institucionales de funcionarios: 15. Cuentas públicas
institucionales verificadas: 0. Nada inventado.

## Preguntas y dos etapas

Etapa 1 (`preguntas_jev.etapa1.questions`): Choice `tema` (23 opciones
incl. `otro_no_claro`), Choice `nivel`, Choice `tipo_caso`, Score
`urgencia` (5 niveles), Noul `riesgo_inmediato`, `falta_territorio`,
`hay_corrupcion`. Todas ≤255 opciones.

Etapa 2: Choice de funcionario/rol generado filtrando el catálogo por
tema y territorio, opciones = id verificado + `sin_candidato_verificado`,
máximo 255. Si los candidatos exceden 255 (ej. 570 municipios de Oaxaca),
se filtra primero por estado/municipio declarado y luego por bloques
≤255. Nunca se mandan los 2,478 municipios en un solo Choice.

## Fallback

Sin llave, con `MCP_JEV_ENABLED` apagado, error de red/HTTP, respuesta
inválida o confianza Jev < 0.60: fallback determinista por las 492
palabras clave del catálogo (`jev.fallback_palabras_clave`), con score y
alternativas. Si el tema es `otro_no_claro`, se pide el dato faltante en
vez de adivinar responsable.

## Herramienta MCP

`catalogo_jev` devuelve resumen, endpoints/modelo, request etapa 1 listo
sin llave, clasificación (Jev solo si llave + habilitado; si no,
fallback) y candidatos etapa 2. Disponible en local y en el remoto
público; el remoto no gasta mientras `MCP_JEV_ENABLED` no esté en 1 en
Vercel.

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
