# Padrón de representantes por lugar

Además de la autoridad que debe resolver, el MCP debe decir quién representa al
lugar del problema: cabildo, diputación local, diputación federal y senadurías.
La lógica está en `src/mcp_ciudadano_mexico/representacion.py`; los datos van en
dos archivos junto a ella. Ya están los 300 distritos federales, los 679
locales, las 500 diputaciones federales y las 128 senadurías. Faltan los nombres
de los congresos locales y de los cabildos, salvo el de Nezahualcóyotl
(`cabildos.json`: todas las personas, su correo oficial y nunca su partido).
Mientras falten, da el distrito,
dice una vez que los nombres están pendientes y no inventa. Con
`solicitar_directorio` se investigan y, si no aparecen, se piden al congreso.

## 1. `distritos_ine.json`: qué distrito le toca a cada lugar

Sale del Catálogo de Secciones del INE (TXT), con distrito federal, distrito
local, municipio y sección:
https://cartografia.ine.mx/sige8/productosCartograficos/catalogos

```
python3 scripts/importar_distritos.py ARCHIVO.txt --corte AAAA-MM-DD --fuente URL
```

El INE numera los municipios distinto que el INEGI: el script enlaza por nombre
y se detiene si alguno no coincide. Resuélvelo con `--equivalencias`, nunca
quitando filas. En Oaxaca hay dos San Juan Mixtepec y dos San Pedro Mixtepec:
para esos indica también el distrito, como `"20|SAN JUAN MIXTEPEC|6": "20208"`.
Se distinguen por su población, su número de secciones y el distrito de sus
municipios vecinos. Resultado esperado: 300 distritos federales y 679
locales (corte 2026-10). Para las secciones, compara con el total que publique el INE en ese corte.

## 2. `representantes.json`: quién ocupa cada lugar

```json
{
  "corte": "AAAA-MM-DD",
  "senadurias": [],
  "diputaciones_federales": [],
  "diputaciones_locales": []
}
```

Cada persona:

| Campo | Regla |
|---|---|
| `id` | Único y estable: `sen-15-1`, `dip-15-29`, `loc-15-41`; proporcional: `sen-rp-1`, `dip-rp-5-12`, `loc-15-rp-3` |
| `nombre` | Quien ejerce hoy el cargo. Si hay licencia, la suplencia en funciones, con `nota` |
| `principio` | `mayoria`, `primera_minoria` (solo Senado) o `proporcional` |
| `clave_entidad` | `"01"` a `"32"`. Opcional solo en senadurías y diputaciones federales proporcionales, que no representan a un estado |
| `distrito` | Número; obligatorio en mayoría, salvo Senado |
| `circunscripcion` | Solo diputación federal proporcional |
| `email`, `email_fuente_url` | Solo si la página oficial muestra ese correo; nunca deducido por patrón |
| `email_estado` | Solo `por_reverificar`: se vio en el buscador, en la página oficial, sin poder abrirla. Al comprobarlo, quita el campo y actualiza `verificado_en` |
| `telefono` | Solo el de la oficina, publicado en fuente oficial |
| `fuente_url`, `verificado_en` | Obligatorios; sitio `.gob.mx` y fecha |

No se guarda partido, domicilio, redes personales ni fotografía. Un lugar
vacante o sin fuente se omite: el MCP muestra el distrito sin nombre.

## 3. Cuando cambie la legislatura

El servidor deja de dar los nombres al día siguiente del último del periodo:
31 de agosto de 2027 las diputaciones federales y 31 de agosto de 2030 las
senadurías. Al cargar el padrón nuevo, cambia también `FIN_DEL_PERIODO` en
`representacion.py`.

## 4. Validar

```
python3 scripts/validar_padron.py
```

No debe haber ningún `ERROR`. Los avisos indican lugares que faltan.
