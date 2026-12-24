# Verificar y completar funcionarios por estado

Varios agentes Haiku por entidad revisan quién ocupa cada cargo y qué correo
institucional publica. Uno abre páginas oficiales y busca licencias o
suplencias; otro intenta refutarlo con esa u otra fuente oficial y repite la
búsqueda de relevos; un script sin IA decide qué entra al catálogo. Cada agente
recibe 5 registros (`por_agente` lo cambia): con más, deja de abrir páginas.

**Requisito:** una red que pueda abrir sitios `gob.mx`. Sin ella, usa
`abrir: false`: solo salen candidatos y ninguno entra al catálogo.

## Pasos

1. Generar los lotes (sin red):

   ```bash
   python3 scripts/lista_trabajo_funcionarios.py --salida lotes
   ```

   Por omisión son 71 lotes y 789 registros: gobierno, congreso, tribunal y
   dependencias de cada entidad, los municipios con titular y, de los que no
   tienen, los de 100 mil habitantes o más (mínimo 12 por estado).

2. En Claude Code, abierto en la carpeta del repo, pedir:

   > Ejecuta el workflow `funcionarios-por-estado` con `abrir: true`, la fecha
   > de hoy y los lotes de `lotes/indice.json`. Empieza solo con Nayarit (18).

   Conviene probar un estado y medir su costo antes de lanzar los 32: Nayarit,
   solo con búsqueda, usó unos 800 mil tokens de Haiku.

3. Aplicar lo confirmado y reconstruir:

   ```bash
   python3 scripts/aplicar_verificacion.py RESULTADO.json --fecha AAAA-MM-DD --reporte lotes/revision.json
   python3 scripts/build_catalogo_nacional.py --sin-red
   python3 scripts/sync_personas.py
   python3 scripts/build_catalogo_jev.py
   python3 scripts/validate_catalogo_jev.py
   python3 -m unittest discover -s tests
   ```

   Las pruebas de cobertura comparan conteos exactos: si entran titulares
   nuevos, hay que actualizarlos a propósito.

## Qué entra al catálogo

- **Titular:** confirmado al abrir una página oficial cuya cita trae el nombre
  completo, sin fuentes en conflicto.
- **Correo:** aparece literal en una página oficial y no es de un servicio
  gratuito.
- **Lo demás** va al reporte para revisión humana.

Si cambia el titular, no se heredan la foto, el equipo ni el correo nominal de
la persona anterior.
