"""Pruebas del sitio: lo que se ve sin JavaScript y cómo se comporta.

La conducta se prueba con el código real de la página en Node, con un
documento y una red de mentira. Sin Node, esas pruebas se omiten.
"""

import json
import os
import shutil
import subprocess
import unittest
from html.parser import HTMLParser

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
with open(os.path.join(RAIZ, "site", "index.html"),
          encoding="utf-8") as archivo:
    HTML = archivo.read()
CODIGO = HTML[HTML.index("<script>") + 8:HTML.index("</script>")]
PUBLICO = "https://mcp-ciudadano-mexico.vercel.app/mcp"

ENTORNO = """
const elementos = {};
const elemento = id => elementos[id] ??= {id, value: '', innerHTML: '',
  textContent: '', querySelectorAll: () => [], focus(){ enfocado = id; }};
let enfocado = null;
const cuerpo = new Set();
const document = {getElementById: elemento,
  body: {classList: {add: c => cuerpo.add(c), remove: c => cuerpo.delete(c)}}};
const location = {protocol: 'https:', hostname: 'copia.mx',
  origin: 'https://copia.mx', href: 'https://copia.mx/'};
const pausa = ms => new Promise(r => setTimeout(r, ms));
const peticiones = [];
let contestar = () => ({});
const cartas = [];
let escribir = () => ({});
const pedirCarta = async (delicado, otra = '') => {
  elemento('delicado').value = delicado; elemento('otra').value = otra;
  elemento('g').onsubmit({preventDefault(){}});
  await pausa(5);
};
const http = (cuerpo, status = 200, tipo = 'application/json') => ({
  status, ok: status < 400, headers: {get: () => tipo},
  json: async () => JSON.parse(cuerpo)});
const mcp = datos => http(JSON.stringify(
  {result: {content: [{text: JSON.stringify(datos)}]}}));
const fetch = async (url, opciones) => {
  const {name, arguments: args} = JSON.parse(opciones.body).params;
  if(name === 'crear_borrador'){ cartas.push(args); return mcp(await escribir(args)); }
  const esBusqueda = name === 'identificar_competencia';
  if(esBusqueda) peticiones.push({url, args});
  const r = await contestar(args, url, esBusqueda);
  return r.headers ? r : mcp(r);
};
const resultado = () => elemento('result').innerHTML;
const enviar = async (texto, espera = 5) => {
  elemento('desc').value = texto;
  elemento('f').onsubmit({preventDefault(){}});
  await pausa(espera);
};
const salida = {};
"""


class Etiquetas(HTMLParser):
    """Lista (etiqueta, atributos) fuera de los <script>."""

    def __init__(self):
        super().__init__()
        self.lista = []
        self.feed(HTML)

    def handle_starttag(self, etiqueta, atributos):
        self.lista.append((etiqueta, dict(atributos)))

    def posicion(self, etiqueta, **atributos):
        for i, (nombre, suyos) in enumerate(self.lista):
            if nombre == etiqueta and atributos.items() <= suyos.items():
                return i
        raise AssertionError(f"Falta <{etiqueta}> con {atributos}")


class PaginaTest(unittest.TestCase):
    def test_el_911_esta_fijo_antes_del_buscador(self):
        pagina = Etiquetas()
        self.assertLess(pagina.posicion("a", href="tel:911"),
                        pagina.posicion("textarea", id="desc"))
        self.assertIn("¿Alguien corre peligro?", HTML[:HTML.index("<main")])

    def test_los_campos_van_en_un_formulario(self):
        pagina = Etiquetas()
        formulario = pagina.posicion("form", id="f")
        self.assertLess(formulario, pagina.posicion("textarea", id="desc"))
        boton = pagina.lista[pagina.posicion("button", id="go")][1]
        self.assertEqual(boton.get("type", "submit"), "submit")
        cierre = HTML.index("</form>")
        for campo in ("desc", "municipio", "seccion", "go"):
            self.assertLess(HTML.index(f'id="{campo}"'), cierre)
        # Sin JavaScript, el relato no debe acabar en la dirección.
        for etiqueta, atributos in pagina.lista:
            if etiqueta in ("input", "textarea"):
                self.assertNotIn("name", atributos)
        # Los demás botones del formulario no envían.
        self.assertNotIn('<button class="chip"', HTML)

    def test_no_pide_ni_manda_la_ubicacion(self):
        for palabra in ("geolocation", "latitud", "permiso_ubicacion"):
            self.assertNotIn(palabra, HTML)

    def test_no_atribuye_la_orientacion_a_jev(self):
        self.assertNotIn("Jev", HTML)
        self.assertIn("tu texto no se envía a ninguna IA", HTML)


@unittest.skipUnless(shutil.which("node"), "necesita Node")
class ConductaTest(unittest.TestCase):
    def correr(self, escenario):
        """Corre la página y el escenario; regresa lo que puso en salida."""
        programa = (f"{ENTORNO}\n{CODIGO}\n(async () => {{\n"
                    f"await pausa(5); peticiones.length = 0;\n{escenario}\n"
                    "console.log(JSON.stringify(salida)); })();")
        proceso = subprocess.run(
            ["node", "-"], input=programa, capture_output=True,
            encoding="utf-8", timeout=30)
        self.assertEqual(proceso.returncode, 0, proceso.stderr)
        return json.loads(proceso.stdout)

    def test_una_respuesta_tardia_no_borra_la_emergencia(self):
        salida = self.correr("""
          contestar = async ({descripcion: d}) => {
            if(d.includes('gas')) return {emergencia: {
              accion_inmediata: 'Llama al 911', telefonos: []}};
            await pausa(40);
            if(d === 'falla') throw new TypeError('Failed to fetch');
            return {tema: 'VIEJA'};
          };
          for(const vieja of ['bache', 'falla']){
            enviar(vieja); await enviar('huele a gas', 80);
            salida[vieja] = resultado();
          }
          enviar('bache'); await enviar('', 80);
          salida.vacia = elemento('desc-error').textContent;
          salida.enfocado = enfocado; salida.vieja = resultado();
        """)
        for vieja in ("bache", "falla"):
            self.assertIn("Llama al 911", salida[vieja])
            self.assertNotIn("VIEJA", salida[vieja])
            self.assertNotIn("Failed", salida[vieja])
        # El error va junto a su campo, con el foco ahí.
        self.assertIn("Describe el problema", salida["vacia"])
        self.assertEqual((salida["enfocado"], salida["vieja"]), ("desc", ""))

    def test_los_errores_se_entienden_y_recuerdan_el_911(self):
        salida = self.correr("""
          contestar = () => { throw new TypeError('Failed to fetch'); };
          await enviar('me golpean'); salida.red = resultado();
          contestar = () => http(JSON.stringify({result: {isError: true,
            content: [{text: '{"error": "Texto <largo>. Resúmelo."}'}]}}));
          await enviar('hola'); salida.servidor = resultado();
        """)
        for texto in salida.values():
            self.assertIn('href="tel:911"', texto)
        self.assertIn("No pudimos conectar", salida["red"])
        self.assertNotIn("Failed", salida["red"])
        self.assertIn("Texto &lt;largo&gt;. Resúmelo.", salida["servidor"])

    def test_si_duda_del_tema_ofrece_las_alternativas(self):
        salida = self.correr("""
          const otra = {tema: 'servicios_financieros', rol: '<CONDUSEF>'};
          let confianza_tema = 'baja';
          contestar = () => ({tema: 'consumo', confianza_tema,
            alternativas: [otra], municipios_posibles: [
              {municipio: 'Benito Juárez', estado: 'Quintana Roo'}]});
          await enviar('me cobraron de mas'); salida.duda = resultado();
          elemento('otras').onclick({target: {dataset: {i: '0'}}});
          await pausa(5);
          salida.repite = peticiones.at(-1).args;
          salida.enfocado = enfocado;
          elemento('posibles').onclick({target: {dataset: {i: '0'}}});
          await pausa(5);
          salida.con_lugar = peticiones.at(-1).args;
          confianza_tema = 'alta';
          await enviar('luminaria apagada'); salida.segura = resultado();
          salida.nueva = peticiones.at(-1).args;
          contestar = () => ({confianza_tema: 'baja', alternativas: [otra],
            emergencia: {accion_inmediata: 'Llama al 911'}});
          await enviar('me siento mal'); salida.peligro = resultado();
        """)
        self.assertIn("También podría ser", salida["duda"])
        self.assertIn("&lt;CONDUSEF&gt;", salida["duda"])
        # El tema va como parámetro; el texto de la persona no se toca.
        self.assertEqual(salida["repite"]["descripcion"],
                         "me cobraron de mas")
        self.assertEqual(salida["repite"]["tema"], "servicios_financieros")
        self.assertNotIn("tema", salida["nueva"])
        self.assertEqual(salida["enfocado"], "result")
        # Al elegir después el lugar, el tema elegido se conserva.
        self.assertEqual(salida["con_lugar"]["tema"],
                         "servicios_financieros")
        self.assertEqual(salida["con_lugar"]["estado"], "Quintana Roo")
        self.assertNotIn("También podría ser", salida["segura"])
        self.assertIn("Llama al 911", salida["peligro"])
        self.assertNotIn("También podría ser", salida["peligro"])

    def test_el_organigrama_muestra_los_avisos_de_cada_cargo(self):
        salida = self.correr("""
          contestar = () => ({tres_poderes: {ejecutivo: {municipal: {
            titular: 'Con licencia',
            avisos: ['<Suplente> está en funciones']}}}});
          await enviar('bache'); salida.org = elemento('org').innerHTML;
        """)
        self.assertIn("&lt;Suplente&gt; está en funciones", salida["org"])

    def test_quien_es_mi_regidor_se_contesta_sin_ofrecer_carta(self):
        salida = self.correr("""
          contestar = () => ({pregunta_quien_es: true,
            siguiente_paso: 'PARA EL ASISTENTE',
            tres_poderes: {ejecutivo: {municipal: {titular: 'Encabeza'}}},
            representantes: {cabildo: {integrantes: [
              {nombre: '<Ana>', cargo: 'Regidora', email: 'a@x.gob.mx'}]}}});
          await enviar('quién es mi regidor');
          salida.r = resultado(); salida.org = elemento('org').innerHTML;
          salida.carta = elemento('pedir').hidden;
        """)
        self.assertIn("Encabeza", salida["r"])
        self.assertNotIn("PARA EL ASISTENTE", salida["r"])
        self.assertIn("&lt;Ana&gt;</b>, Regidora", salida["org"])
        self.assertTrue(salida["carta"])

    def test_la_carta_no_sale_sin_preguntar_si_es_delicado(self):
        salida = self.correr("""
          contestar = ({descripcion: d}) => d.includes('mordida')
            ? {tema: 'corrupcion', responsable: {id: 'contraloria'}}
            : {tema: 'permisos', responsable: {id: 'mun-1'}};
          escribir = () => ({texto: '<b>Hola</b>', tono: 'sobrio',
            destinatarios: {sin_copias_porque: 'x', para: {cargo: 'A'}}});
          await enviar('mi jefe me pide mordida');
          await pedirCarta(''); salida.sin_respuesta = cartas.length;
          await pedirCarta('callar'); salida.sin_texto = cartas.length;
          await pedirCarta('callar', 'renovar mi permiso');
          await pedirCarta('contar');
          salida.cartas = cartas; salida.html = elemento('escrito').innerHTML;
          await enviar('hay un bache');
          salida.limpia = [elemento('escrito').innerHTML,
            elemento('delicado').value, elemento('otra').value];
        """)
        self.assertEqual((salida["sin_respuesta"], salida["sin_texto"]), (0, 0))
        callar, contar = salida["cartas"]
        # Lo que no quiere contar no viaja en ningún campo, ni en el tema.
        self.assertNotIn("mordida", json.dumps(callar))
        # Ni en el destino: una carta a la contraloría también lo diría.
        self.assertEqual((callar["tema"], callar["responsable_id"]),
                         ("permisos", "mun-1"))
        self.assertEqual(callar["hechos"], "renovar mi permiso")
        self.assertEqual(contar["responsable_id"], "contraloria")
        self.assertEqual((callar["delicado"], callar["quiere_denunciar"]),
                         (True, False))
        self.assertIs(contar["quiere_denunciar"], True)
        self.assertIn("mordida", contar["descripcion"])
        self.assertIn("&lt;b&gt;Hola", salida["html"])
        self.assertIn("sin copias para no exponerte", salida["html"])
        self.assertEqual(salida["limpia"], ["", "", ""])

    def test_un_correo_por_confirmar_no_se_usa_hasta_comprobarlo(self):
        salida = self.correr("""
          contestar = () => ({tema: 'baches', responsable: {id: 'mun-1'},
            representantes: {senadurias: {opciones: [{id: 'sen-1',
              nombre: 'S', email: 's@senado.gob.mx',
              email_estado: 'por_reverificar'}]},
              diputacion_federal: {opciones: [{id: 'dip-1'}, {id: 'dip-2'}]}}});
          escribir = () => ({texto: 'Hola [tu nombre]', destinatarios: {
            para: {cargo: 'A', correo: 'a@x.gob.mx',
              estado_correo: 'por_reverificar', fuente_url: 'https://x.gob.mx'},
            linea_para: '', linea_cc: 's@senado.gob.mx', asunto: 'Ay & ay'}});
          await enviar('hay un bache'); salida.org = elemento('org').innerHTML;
          salida.destinos = elemento('destino').innerHTML;
          await pedirCarta('no');
          elemento('carta').value = 'Hola [tu nombre]';
          salida.apagado = elemento('correo').disabled;
          elemento('correo').onclick(); salida.antes = location.href;
          elemento('comprobado').checked = true;
          elemento('comprobado').onchange();
          elemento('correo').onclick(); salida.despues = location.href;
          salida.aviso = elemento('listo').textContent;
          salida.delicado = cartas[0].delicado;
        """)
        self.assertIn("confírmalo antes de escribir", salida["org"])
        self.assertIn("sen-1", salida["destinos"])
        self.assertNotIn("dip-1", salida["destinos"])
        self.assertIs(salida["apagado"], True)
        self.assertEqual(salida["antes"], "https://copia.mx/")
        self.assertTrue(salida["despues"].startswith(
            "mailto:a%40x.gob.mx?cc=s%40senado.gob.mx&subject=Ay%20%26%20ay"))
        self.assertIn("corchetes", salida["aviso"])
        self.assertIs(salida["delicado"], False)

    def test_primero_busca_y_luego_pide_por_transparencia(self):
        salida = self.correr("""
          const vistas = [];
          contestar = (args, url, busca) => { vistas.push(args); return busca ? {
            responsable: {id: 'mun-1', nombre: 'Ayuntamiento'},
            datos_por_pedir: {no_consta: {'mun-1': 'nombre y correo', 'loc-1-2': 'nombre'}},
            representantes: {diputacion_local: {opciones: [{id: 'loc-1-2', distrito: 2}]}},
          } : !args.busqueda_previa ? {texto: null, tu_carta: 'Tu carta no espera',
            investigar_primero: {puesto: 'Presidencia', institucion: 'Ayuntamiento',
              correo_por_comprobar: {correo: 'x@y.gob.mx', fuente_url: 'https://y.gob.mx/'},
              donde_buscar: [{que: 'Su sitio', url: 'https://sitio.gob.mx/'}],
              busquedas: ['Ayuntamiento & directorio'], es_concluyente_si: ['Abriste la página']}
          } : {tipo: 'informacion', texto: 'Directorio', estrategia: 'Son públicos',
               destinatarios: {para: {cargo: 'Ayuntamiento'}},
               mientras_contestan: {tu_carta: 'No detengas tu carta',
                 donde_buscar: [{que: 'Periódico oficial', url: 'https://po.gob.mx/'}]}}; };
          await enviar('mi problema secreto');
          salida.resultado = resultado(); salida.org = elemento('org').innerHTML;
          let preguntas = 0;
          globalThis.confirm = () => { preguntas++; return false; };
          const pedir = (id, buscado) => elemento('escrito').onclick({target: {dataset: {pedir: id, buscado}}});
          await pedir(undefined);
          vistas.length = 0;
          await pedir('mun-1');
          salida.plan = elemento('escrito').innerHTML;
          await pedir('mun-1', '1');
          salida.vistas = [...vistas]; salida.carta = elemento('escrito').innerHTML;
          await pedir('loc-1-2');
          salida.preguntas = preguntas; salida.total = vistas.length;
        """)
        self.assertIn("Buscar su nombre y correo",
                      salida["resultado"])
        self.assertIn('data-pedir="loc-1-2"', salida["org"])
        for texto in ("Primero, búscalo", "https://sitio.gob.mx/",
                      "x@y.gob.mx", "q=Ayuntamiento%20%26%20directorio",
                      "Tu carta no espera", 'data-buscado="1"'):
            self.assertIn(texto, salida["plan"])
        # Solo viaja la oficina, y no se inventa qué páginas revisó.
        self.assertEqual(salida["vistas"], [
            {"responsable_id": "mun-1"},
            {"responsable_id": "mun-1", "busqueda_previa": "La persona dijo "
             "en la página que ya buscó y no lo encontró."}])
        for texto in ("Tu solicitud de transparencia", "No detengas tu carta",
                      "https://po.gob.mx/",
                      "https://www.plataformadetransparencia.org.mx"):
            self.assertIn(texto, salida["carta"])
        # Con una carta abierta pregunta antes de cerrarla.
        self.assertEqual((salida["preguntas"], salida["total"]), (1, 2))

    def test_reclamar_dice_que_falta_y_manda_solo_lo_necesario(self):
        salida = self.correr("""
          const vistas = [];
          contestar = (args, url, busca) => { vistas.push(args); return busca ? {
            responsable: {id: 'cfe', nombre: 'CFE'}} : {tipo: 'recurso', texto: 'Folio: [folio]',
              tu_nombre: 'Pide un nombre.', no_es: 'No es penal.', plazo: 'Tienes 15 días.',
              quien_revisa: {autoridad: null, consta: false, por_que: 'Pregúntalo.'},
              donde_presentarlo: [{que: 'En la misma unidad'}], que_adjuntar: ['Tu solicitud'],
              avisos: ['Ojo con el plazo'], despues: ['Guarda el folio'], aviso_leyes: 'Cambian',
              por_que_estas_leyes: [{norma: 'LGTAIP', articulo: 'Artículo 144', que_dice: 'La mandan', fuente_url: 'https://ley.gob.mx/'}]}; };
          const reclamar = async () => { await elemento('r').onsubmit({preventDefault(){}}); };
          await reclamar();
          salida.vacio = vistas.length; salida.foco = enfocado;
          salida.faltas = ['r-que', 'r-estado', 'r-municipio', 'r-donde'].map(i => elemento(`${i}-error`).textContent);
          await enviar('mi problema secreto');
          salida.opciones = elemento('r-quien').innerHTML;
          vistas.length = 0;
          elemento('r-paso').value = 'no_contestaron'; elemento('r-paso').onchange();
          salida.ocultos = ['r-busque', 'r-pedida', 'r-contestada'].map(i => elemento(i).hidden);
          elemento('r-que').value = 'el contrato'; elemento('r-quien').value = 'cfe';
          elemento('r-donde').value = 'no viaja'; elemento('r-fecha').value = '2026-11-03';
          await reclamar();
          salida.vistas = vistas; salida.carta = elemento('escrito').innerHTML;
          let copiado; globalThis.navigator.clipboard = {writeText: async t => { copiado = t; }};
          elemento('carta').value = 'Folio: [folio]';
          await elemento('copiar').onclick();
          salida.copiado = copiado; salida.listo = elemento('listo').textContent;
        """)
        self.assertEqual((salida["vacio"], salida["foco"]), (0, "r-que"))
        self.assertTrue(all(salida["faltas"]), salida["faltas"])
        self.assertIn('value="cfe"', salida["opciones"])
        self.assertEqual(salida["ocultos"], [True, False, True])
        self.assertEqual(salida["vistas"], [{
            "que_paso": "no_contestaron", "que_informacion": "el contrato",
            "responsable_id": "cfe", "fecha_solicitud": "2026-11-03"}])
        for texto in ("Tu recurso de revisión", "por confirmar",
                      "En la misma unidad", "Tienes 15 días", "Artículo 144",
                      "Ojo con el plazo", "Guarda el folio"):
            self.assertIn(texto, salida["carta"])
        self.assertEqual(salida["copiado"], "Folio: [folio]")
        self.assertIn("Te falta llenar", salida["listo"])

    def test_usa_el_mcp_publico_solo_si_no_hay_uno_propio(self):
        salida = self.correr("""
          const casos = {
            e404: () => http('{}', 404), e405: () => http('{}', 405),
            e501: () => http('<p>', 501, 'text/html'),
            pagina: () => http('<p>', 200, 'text/html'),
            e500: () => http('{"error": {"message": "x"}}', 500),
            corte: () => { throw new TypeError('Failed to fetch'); }};
          for(const [nombre, propio] of Object.entries(casos)){
            MCP = '/mcp'; peticiones.length = 0;
            contestar = (a, url) => url === '/mcp' ? propio() : {tema: 'ok'};
            // Dos a la vez: ambas deben llegar al respaldo.
            enviar('uno'); await enviar('dos'); await enviar('tres');
            salida[nombre] = peticiones.map(p => p.url);
          }
        """)
        for nombre in ("e404", "e405", "e501", "pagina"):
            with self.subTest(nombre):
                self.assertEqual(salida[nombre],
                                 ["/mcp"] * 2 + [PUBLICO] * 3)
        for nombre in ("e500", "corte"):
            with self.subTest(nombre):
                self.assertEqual(salida[nombre], ["/mcp"] * 3)


if __name__ == "__main__":
    unittest.main()
