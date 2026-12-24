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
const document = {getElementById: elemento};
const location = {protocol: 'https:', hostname: 'copia.mx',
  origin: 'https://copia.mx', href: 'https://copia.mx/'};
const pausa = ms => new Promise(r => setTimeout(r, ms));
const peticiones = [];
let contestar = () => ({});
const http = (cuerpo, status = 200, tipo = 'application/json') => ({
  status, ok: status < 400, headers: {get: () => tipo},
  json: async () => JSON.parse(cuerpo)});
const mcp = datos => http(JSON.stringify(
  {result: {content: [{text: JSON.stringify(datos)}]}}));
const fetch = async (url, opciones) => {
  const {name, arguments: args} = JSON.parse(opciones.body).params;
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
          salida.vacia = resultado();
        """)
        for vieja in ("bache", "falla"):
            self.assertIn("Llama al 911", salida[vieja])
            self.assertNotIn("VIEJA", salida[vieja])
            self.assertNotIn("Failed", salida[vieja])
        self.assertIn("Describe el problema", salida["vacia"])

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
