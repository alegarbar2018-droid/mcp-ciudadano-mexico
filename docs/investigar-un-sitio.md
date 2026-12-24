# Investigar a fondo un sitio oficial

Los gobiernos publican mucho que casi nadie abre: actas, programas de obra,
evaluaciones, reglamentos, formatos. Ahí suele estar quién atiende, qué
prometieron y qué deben hacer. Esta guía explica cómo revisarlo completo.

## Desde el asistente

`investigar_sitio_oficial` recibe la institución o el municipio y, si se
conoce, el tema. Devuelve:

- **Cómo recorrerlo:** portada, menú, mapa del sitio y cada subpágina, hasta
  que ya no salgan enlaces nuevos. También los PDF.
- **Qué abrir y qué anotar**, según sea municipio, alcaldía, estado, congreso
  o dependencia federal. Lo que toca al tema va primero.
- **Lo que ya se encontró**, si alguien ya recorrió ese sitio, y lo que no
  abrió.

El servidor no navega: abre las páginas el asistente o la persona. Lo que no
esté publicado se pide por transparencia.

## Con el script, para sumar un sitio al catálogo

```bash
python3 scripts/recorrer_sitio.py https://www.ejemplo.gob.mx/ --carpeta ~/ejemplo
python3 scripts/recorrer_sitio.py https://www.ejemplo.gob.mx/ --carpeta ~/ejemplo \
  --leer "bando|obra|organigrama"
```

La primera orden sigue los enlaces y guarda `inventario.json` y el texto de
cada página. La segunda baja los documentos cuyo nombre coincide y saca su
texto; necesita `pdftotext`. Si se corta, repite la misma orden y continúa.

Reglas del recorrido:

- Solo dominios `.gob.mx`. Obedece `robots.txt`.
- Una página a la vez, con pausa. Si el sitio pide ir más despacio, espera y
  baja la velocidad; si insiste, se detiene.
- No evade captchas ni bloqueos. Lo que no abre queda anotado.

## Qué entra al repositorio

El recorrido completo no se guarda. En
`src/mcp_ciudadano_mexico/sitios_revisados.json` va solo lo útil para la gente:

| Campo | Qué es |
|---|---|
| `de` | Id del responsable en el catálogo |
| `revisado_en`, `alcance` | Cuándo y hasta dónde se revisó |
| `encontrado` | Sección, qué es, para qué sirve, enlace y fecha |
| `no_se_pudo_abrir` | Lo que quedó pendiente |

- Abre y lee el documento antes de sumarlo. El título no basta.
- Los datos de contacto van en `data/personas_mapa.json`, con enlace y fecha.
- Nada de datos personales, aunque estén publicados: hay actas y edictos con
  nombres de particulares.
- Los documentos que se citan junto a una carta van en
  `documentos_publicos.json`, con la frase exacta.
