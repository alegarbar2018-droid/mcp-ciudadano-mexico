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

   Para saber qué correos faltan primero, esto lista los municipios sin un
   correo útil para una petición, del más poblado al menos:

   ```bash
   python3 scripts/lista_trabajo_funcionarios.py --sin-correo --limite 50
   ```

   Sirve uno verificado de atención ciudadana, general, oficialía, secretaría
   particular o de la persona titular; no uno de transparencia. También faltan
   los de casi todas las dependencias estatales y contralorías: sin ellos no se
   les puede copiar.

   Si el sitio oficial no deja entrar, `scripts/aplicar_correos_buscador.py`
   guarda como `por_reverificar` los que salieron iguales en dos búsquedas
   independientes, con la página oficial donde aparecen.

2. En Claude Code, abierto en la carpeta del repo, pedir:

   > Ejecuta el workflow `funcionarios-por-estado` con `abrir: true`, la fecha
   > de hoy y los lotes de `lotes/indice.json`. Empieza solo con Nayarit (18).

   Conviene probar un estado y medir su costo antes de lanzar los 32: Nayarit,
   solo con búsqueda, usó unos 800 mil tokens de Haiku.

3. Aplicar lo confirmado y reconstruir:

   ```bash
   python3 scripts/aplicar_verificacion.py RESULTADO.json --fecha AAAA-MM-DD --reporte lotes/revision.json
   python3 scripts/pipeline.py --sin-red
   python3 -m unittest discover -s tests
   ```

   `--fecha` es el día en que se abrieron las páginas, no el de este paso.

   Las pruebas de cobertura comparan conteos exactos: si entran titulares
   nuevos, hay que actualizarlos a propósito.

## Qué entra al catálogo

- **Titular:** confirmado al abrir una página oficial cuya cita trae el nombre
  completo y seguido, sin fuentes en conflicto. Si cambia la persona, también
  debe venir su rol. En los congresos debe constar cuándo termina el encargo,
  porque la mesa directiva rota.
- **Correo:** aparece literal y completo en una página oficial, y es de un
  dominio oficial.
- **Fin del encargo (`vigente_hasta`):** solo si la cita muestra la fecha
  completa. No se calcula.
- **Lo demás** va al reporte para que lo revise una persona. Por ejemplo:
  - nombres de una sola palabra, en orden «Apellidos Nombre» o que son un
    cargo («Vacante», «Presidente Municipal»);
  - datos de un documento de un año anterior al de `--fecha`, según la fecha
    que vio el verificador o la dirección de la página;
  - el mismo titular con el nombre escrito distinto (por ejemplo, sin su
    segundo nombre): si es la misma persona, deja el nombre del catálogo para
    no perder su correo y su teléfono;
  - titulares de un congreso sin fecha de fin publicada;
  - titulares con una suplencia registrada: hay que ver si ya terminó;
  - correos que reemplazarían a otro sin decir para qué sirven, o uno de
    transparencia, quejas o denuncias en lugar del de atención;
  - correos de un titular que no se pudo confirmar.

Si cambia el titular, no se heredan la foto, el equipo, el rol ni el correo de
la persona anterior.
