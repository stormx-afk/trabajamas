"""
Datos de DEMOSTRACIÓN para la presentación en clase (se ejecuta solo si MODO_DEMO está activo).

Crea 25 ofertas aprobadas (Juliaca 7, Arequipa 10, Cusco 8) de empresas formales y pequeños negocios ficticios,
dos cuentas de empleador de demostración, tres postulantes de demostración, algunas postulaciones y opiniones.

Reglas:
  - Todo es ficticio y queda marcado como demostración (es_ejemplo=True y correos @demo.trabajamas,
    un dominio que no existe). No se usan DNI, RUC ni correos reales: las empresas demo no tienen RUC
    y los DNI de los postulantes demo empiezan con 000000.
  - Las contraseñas NO están en el código: salen de la variable de entorno CLAVE_DEMO.
  - Es seguro ejecutarlo varias veces: si los datos ya existen, solo renueva las fechas de vencimiento.
    Con --reiniciar borra los datos de demostración y los vuelve a crear.
"""
import os
import secrets
import zlib
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from cuentas.models import Documento, Empresa, PerfilJoven, Usuario
from ofertas.models import Oferta, Opinion, Postulacion, TipoEmpleo, VistaOferta

DOMINIO = "demo.trabajamas"

# clave: (nombre comercial, razón social o titular, tipo_persona, rubro, distrito, usuario de ingreso o None)
EMPRESAS = {
    "altiplano": ("Comercial Altiplano Sur", "COMERCIAL ALTIPLANO SUR S.A.C. (DEMO)", "empresa", "comercio", "211101", "empresa.demo"),
    "lenio": ("Pollería El Leño Dorado", "ROSA ELENA MAMANI CUTIPA (DEMO)", "natural", "gastronomia", "211101", "negocio.demo"),
    "qori": ("Textiles Q'ori Juliaca", "TEXTILES Q'ORI JULIACA S.R.L. (DEMO)", "empresa", "otros", "211101", None),
    "fidel": ("Bodega Don Fidel", "FIDEL APAZA CHOQUE (DEMO)", "natural", "comercio", "211101", None),
    "misti": ("Clínica Misti Salud", "CLÍNICA MISTI SALUD S.A.C. (DEMO)", "empresa", "salud", "040103", None),
    "chachani": ("Constructora Chachani", "CONSTRUCTORA CHACHANI S.A. (DEMO)", "empresa", "construccion", "040104", None),
    "rocoto": ("Picantería El Rocoto Feliz", "JULIA RAMOS VILCA (DEMO)", "natural", "gastronomia", "040126", None),
    "sillar": ("Estudio Contable Sillar & Asociados", "ESTUDIO CONTABLE SILLAR S.A.C. (DEMO)", "empresa", "administracion", "040101", None),
    "cafe": ("Café Mirador Yanahuara", "LUIS ALBERTO CHÁVEZ ROJAS (DEMO)", "natural", "gastronomia", "040126", None),
    "characato": ("Logística Characato Express", "LOGÍSTICA CHARACATO EXPRESS S.A.C. (DEMO)", "empresa", "transporte", "040122", None),
    "pukawasi": ("Hostal Puka Wasi", "MARÍA HUAMÁN QUISPE (DEMO)", "natural", "gastronomia", "080101", None),
    "rutasagrada": ("Ruta Sagrada Tours", "RUTA SAGRADA TOURS S.A.C. (DEMO)", "empresa", "gastronomia", "080101", None),
    "qosqo": ("Restaurante Sabor Qosqo", "PEDRO CCAHUANA TTITO (DEMO)", "natural", "gastronomia", "080108", None),
    "andes": ("Colegio Particular Andes del Saber", "ASOCIACIÓN EDUCATIVA ANDES DEL SABER (DEMO)", "empresa", "educacion", "080106", None),
    "sanblas": ("Panadería San Blas", "CARMEN ROSA YUPANQUI (DEMO)", "natural", "otros", "080105", None),
}

P, O = "profesional", "operativo"
# (empresa, distrito, puesto, rubro, nivel, docs(cv,titulo,cert,exp), tipos, jornada, horario, sueldo, detalle,
#  vacantes, estudios, experiencia, contrato, descripción, requisitos)
OFERTAS = [
    # ---------------- JULIACA (7)
    ("altiplano", "211101", "Vendedor(a) de mostrador", "comercio", O, (0, 0, 0, 0), ["tiempo_completo", "permanente"],
     "diurna", "Lunes a sábado, 8:00 a. m. a 5:00 p. m.", 1300, "+ comisiones por venta", 2, "secundaria", "",
     "empleo", "Atención a clientes en tienda de abarrotes al por mayor, cobro en caja con Yape y Plin, orden de anaqueles y control de stock diario.",
     "Secundaria completa. Trato amable. Manejo básico de celular para pagos digitales."),
    ("altiplano", "211101", "Asistente contable", "administracion", P, (1, 1, 0, 1), ["tiempo_completo", "profesional"],
     "diurna", "Lunes a viernes, 8:30 a. m. a 5:30 p. m.", 2000, "", 1, "universitario", "1 año en registro de compras y ventas",
     "empleo", "Registro de compras y ventas en el sistema contable, declaraciones mensuales en SUNAT (PDT 621), conciliaciones bancarias y archivo de comprobantes.",
     "Bachiller o egresado de Contabilidad. Manejo de Excel intermedio y PLE."),
    ("altiplano", "211101", "Almacenero", "transporte", O, (0, 0, 0, 0), ["tiempo_completo"],
     "manana", "Lunes a sábado, 6:00 a. m. a 2:00 p. m.", 1200, "", 1, "secundaria", "",
     "empleo", "Recepción y despacho de mercadería, carga y descarga de camiones, conteo de inventario semanal.",
     "Buena condición física. Responsable y puntual."),
    ("lenio", "211101", "Mozo / moza", "gastronomia", O, (0, 0, 0, 0), ["medio_tiempo"],
     "tarde", "Martes a domingo, 5:00 p. m. a 11:00 p. m.", 900, "+ propinas", 2, "sin_requisito", "",
     "empleo", "Atención de mesas en pollería familiar: tomar pedidos, servir, cobrar y mantener el salón limpio.",
     "Disponibilidad en las noches y fines de semana. No se necesita experiencia, se capacita."),
    ("lenio", "211101", "Ayudante de cocina", "gastronomia", O, (0, 0, 0, 0), ["tiempo_completo"],
     "tarde", "Martes a domingo, 12:00 m. a 10:00 p. m.", 1150, "", 1, "sin_requisito", "",
     "empleo", "Preparación de papas y ensaladas, apoyo al parrillero, limpieza de cocina y utensilios.",
     "Carné de sanidad vigente (o tramitarlo al ingresar)."),
    ("qori", "211101", "Operario(a) de máquina tejedora", "otros", O, (0, 0, 0, 0), ["tiempo_completo", "permanente"],
     "diurna", "Lunes a sábado, 7:30 a. m. a 4:30 p. m.", 1400, "", 3, "secundaria", "6 meses en tejido a máquina (deseable)",
     "empleo", "Tejido de chompas y chalinas de alpaca en máquina rectilínea; control de calidad de prendas.",
     "Experiencia en tejido a máquina es una ventaja. Se ofrece capacitación."),
    ("fidel", "211101", "Repartidor con moto propia", "transporte", O, (0, 0, 0, 0), ["medio_tiempo"],
     "manana", "Lunes a sábado, 8:00 a. m. a 1:00 p. m.", 950, "+ S/ 10 diarios de combustible", 1, "sin_requisito", "",
     "empleo", "Reparto de pedidos de abarrotes a tiendas y casas dentro de Juliaca.",
     "Licencia de moto (B-IIa o B-IIb) y SOAT vigente."),
    # ---------------- AREQUIPA (10)
    ("misti", "040103", "Enfermera(o) asistencial", "salud", P, (1, 1, 1, 1), ["tiempo_completo", "profesional", "por_contrato"],
     "flexible", "Turnos rotativos de 12 horas", 3200, "", 2, "titulado", "1 año en hospitalización",
     "empleo", "Atención a pacientes hospitalizados, administración de medicamentos, registro de notas de enfermería y apoyo en procedimientos.",
     "Licenciada(o) en Enfermería, colegiatura y habilidad vigentes. SERUMS concluido."),
    ("misti", "040103", "Técnico(a) en farmacia", "salud", P, (1, 1, 0, 0), ["tiempo_completo", "tecnico"],
     "diurna", "Lunes a sábado, 8:00 a. m. a 4:00 p. m.", 1700, "", 1, "tecnico", "",
     "empleo", "Dispensación de medicamentos en la farmacia de la clínica, control de vencimientos y kardex.",
     "Título técnico en Farmacia. Conocimiento de buenas prácticas de almacenamiento."),
    ("misti", "040103", "Recepcionista de admisión", "salud", O, (0, 0, 0, 0), ["tiempo_completo"],
     "manana", "Lunes a sábado, 7:00 a. m. a 3:00 p. m.", 1350, "", 1, "secundaria", "",
     "empleo", "Registro de pacientes, entrega de turnos, atención telefónica y orientación en recepción.",
     "Buena dicción y trato amable. Manejo básico de computadora."),
    ("chachani", "040104", "Ingeniero(a) civil residente", "ingenieria", P, (1, 1, 1, 1), ["tiempo_completo", "profesional", "por_contrato"],
     "diurna", "Lunes a sábado, 7:00 a. m. a 5:00 p. m.", 5500, "", 1, "titulado", "2 años como residente o asistente de obra",
     "empleo", "Dirección técnica de obra de edificio multifamiliar de 6 pisos: control de avance, cuaderno de obra, valorizaciones y seguridad.",
     "Ingeniero civil colegiado y habilitado. Manejo de AutoCAD y MS Project."),
    ("chachani", "040104", "Peón de construcción", "construccion", O, (0, 0, 0, 0), ["temporal"],
     "diurna", "Lunes a sábado, 7:00 a. m. a 4:00 p. m.", 1500, "pago semanal", 6, "sin_requisito", "",
     "empleo", "Apoyo en vaciado de concreto, traslado de materiales y limpieza de obra. Contrato por 4 meses.",
     "Mayor de 18 años. Se entregan EPP completos."),
    ("rocoto", "040126", "Cocinero(a) de comida arequipeña", "gastronomia", O, (0, 0, 0, 1), ["tiempo_completo"],
     "manana", "Martes a domingo, 8:00 a. m. a 4:00 p. m.", 1600, "", 1, "sin_requisito", "1 año preparando platos típicos",
     "empleo", "Preparación de rocoto relleno, adobo, chupe de camarones y platos del día en picantería tradicional.",
     "Experiencia comprobable en cocina arequipeña."),
    ("sillar", "040101", "Practicante de contabilidad", "administracion", P, (1, 0, 0, 0), ["medio_tiempo"],
     "manana", "Lunes a viernes, 8:00 a. m. a 1:00 p. m.", 1130, "subvención", 2, "universitario", "",
     "practica_pre", "Apoyo en registro de comprobantes, archivo de documentos y preparación de reportes para clientes del estudio.",
     "Estudiante de 6.º ciclo en adelante de Contabilidad. Convenio con su universidad o instituto."),
    ("sillar", "040101", "Analista tributario", "administracion", P, (1, 1, 1, 1), ["tiempo_completo", "profesional", "permanente"],
     "diurna", "Lunes a viernes, 9:00 a. m. a 6:00 p. m.", 3000, "", 1, "titulado", "2 años en tributación empresarial",
     "empleo", "Revisión de declaraciones juradas anuales, atención de fiscalizaciones de SUNAT y asesoría tributaria a empresas clientes.",
     "Contador público colegiado. Especialización en tributación (deseable)."),
    ("cafe", "040126", "Barista", "gastronomia", O, (0, 0, 0, 0), ["medio_tiempo"],
     "tarde", "Jueves a domingo, 3:00 p. m. a 10:00 p. m.", 800, "+ propinas", 1, "secundaria", "",
     "empleo", "Preparación de cafés, jugos y postres; atención en barra con vista al mirador.",
     "Gusto por la atención al cliente. Se capacita en preparación de café."),
    ("characato", "040122", "Chofer repartidor (A-IIb)", "transporte", O, (0, 0, 0, 1), ["tiempo_completo", "permanente"],
     "diurna", "Lunes a sábado, 6:30 a. m. a 3:30 p. m.", 2100, "", 2, "secundaria", "1 año conduciendo camión liviano",
     "empleo", "Reparto de mercadería a clientes de Arequipa y Mollendo en camión de 4 toneladas.",
     "Licencia A-IIb vigente sin papeletas graves."),
    # ---------------- CUSCO (8)
    ("pukawasi", "080101", "Recepcionista bilingüe", "gastronomia", O, (0, 0, 0, 0), ["tiempo_completo"],
     "flexible", "Turnos rotativos de 8 horas", 1500, "", 1, "secundaria", "",
     "empleo", "Atención de huéspedes nacionales y extranjeros, check-in, reservas por correo y apoyo con información turística.",
     "Inglés intermedio (conversación)."),
    ("pukawasi", "080101", "Personal de limpieza de habitaciones", "servicios", O, (0, 0, 0, 0), ["tiempo_completo"],
     "manana", "Lunes a sábado, 7:00 a. m. a 3:00 p. m.", 1130, "", 2, "sin_requisito", "",
     "empleo", "Limpieza y arreglo de habitaciones, cambio de ropa de cama y reposición de amenidades.",
     "Responsable y ordenada(o). No se necesita experiencia."),
    ("rutasagrada", "080101", "Guía oficial de turismo", "gastronomia", P, (1, 1, 0, 1), ["temporal", "profesional"],
     "flexible", "Según programación de tours", 2800, "+ bonos por grupo", 3, "titulado", "1 año guiando en Valle Sagrado o Machu Picchu",
     "empleo", "Guiado de grupos en City Tour, Valle Sagrado y Machu Picchu en español e inglés.",
     "Licenciado en Turismo con carné de guía oficial (DIRCETUR). Inglés avanzado."),
    ("rutasagrada", "080101", "Asesor(a) de ventas de paquetes turísticos", "comercio", O, (0, 0, 0, 0), ["tiempo_completo"],
     "diurna", "Lunes a sábado, 9:00 a. m. a 6:00 p. m.", 1300, "+ comisiones", 2, "secundaria", "",
     "empleo", "Venta de tours en la oficina de la Plaza de Armas y por WhatsApp; seguimiento a clientes.",
     "Facilidad de palabra. Inglés básico (deseable)."),
    ("qosqo", "080108", "Mesero(a)", "gastronomia", O, (0, 0, 0, 0), ["tiempo_completo"],
     "tarde", "Martes a domingo, 12:00 m. a 9:00 p. m.", 1150, "+ propinas", 2, "sin_requisito", "",
     "empleo", "Atención de mesas en restaurante de comida cusqueña, toma de pedidos y cobro.",
     "Disponibilidad de horario. Inglés básico es una ventaja."),
    ("andes", "080106", "Docente de Matemática (secundaria)", "educacion", P, (1, 1, 1, 1), ["tiempo_completo", "profesional", "por_contrato"],
     "manana", "Lunes a viernes, 7:45 a. m. a 2:00 p. m.", 2500, "", 1, "titulado", "1 año de docencia en secundaria",
     "empleo", "Dictado de clases de Matemática de 3.º a 5.º de secundaria, preparación de sesiones y evaluaciones.",
     "Licenciado en Educación, especialidad Matemática. Título pedagógico."),
    ("andes", "080106", "Auxiliar de educación", "educacion", O, (0, 0, 0, 0), ["tiempo_completo"],
     "manana", "Lunes a viernes, 7:00 a. m. a 2:30 p. m.", 1200, "", 1, "secundaria", "",
     "empleo", "Apoyo en el control de asistencia, recreos y formación de estudiantes de primaria.",
     "Paciencia y buen trato con niños."),
    ("sanblas", "080105", "Ayudante de panadería", "otros", O, (0, 0, 0, 0), ["tiempo_completo"],
     "nocturna", "Lunes a sábado, 3:00 a. m. a 11:00 a. m.", 1200, "", 1, "sin_requisito", "",
     "empleo", "Amasado, horneado y empaque de pan y bizcochos para atención en tienda y reparto.",
     "No se necesita experiencia, se enseña el oficio."),
]

# Versión 12: la región Puno queda con 6 empleos (2 en Juliaca). Se retiran estas ofertas de demostración.
RETIRADAS = {
    ("altiplano", "Asistente contable"), ("altiplano", "Almacenero"), ("lenio", "Ayudante de cocina"),
    ("qori", "Operario(a) de máquina tejedora"), ("fidel", "Repartidor con moto propia"),
    ("titicaca_hotel", "Camarista (limpieza de habitaciones)"), ("titicaca_hotel", "Asistente de contabilidad"),
    ("cevicheria_puno", "Cocinero(a) de cevichería"), ("cevicheria_puno", "Mozo / moza de fin de semana"),
    ("lavanderia_puno", "Operario(a) de lavandería"), ("lavanderia_puno", "Repartidor(a) de lavandería (moto)"),
}
EMPRESAS_RETIRADAS = {"qori", "fidel", "cevicheria_puno", "lavanderia_puno"}
OFERTAS_LOTE1 = [o for o in OFERTAS if (o[0], o[2]) not in RETIRADAS]

# Datos iniciales del panel del moderador (identificados como demostración):
# 5 publicaciones revisadas y aprobadas por el «moderador de demostración» ...
APROBADAS_DEMO = [("altiplano", "Vendedor(a) de mostrador"), ("lenio", "Mozo / moza"),
                  ("callcenter_aqp", "Asesor(a) de atención al cliente"), ("qosqo", "Mesero(a)"),
                  ("retail_lima", "Promotor(a) de ventas")]
# ... y 5 postulaciones: (DNI demo, oferta, estado)
POSTULACIONES_DEMO = [("00000001", ("altiplano", "Vendedor(a) de mostrador"), "enviada"),
                      ("00000002", ("altiplano", "Vendedor(a) de mostrador"), "entrevista"),
                      ("00000001", ("lenio", "Mozo / moza"), "seleccionada"),
                      ("00000003", ("callcenter_aqp", "Asesor(a) de atención al cliente"), "enviada"),
                      ("00000002", ("qosqo", "Mesero(a)"), "enviada")]


def usuario_de(clave):
    """Usuario de ingreso de cada empleador de demostración."""
    if clave in EMPRESAS and EMPRESAS[clave][5]:
        return EMPRESAS[clave][5]
    return f"demo-{clave}"


POSTULANTES = [
    # (dni, nombres, apellidos, celular, disponibilidad, experiencia, formación)
    ("00000001", "LUCIA FERNANDA", "QUISPE MAMANI", "", "completa", "Vendedora en bodega familiar (2 años)", "Secundaria completa"),
    ("00000002", "CARLOS ALBERTO", "HUANCA CONDORI", "", "mananas", "Ayudante de almacén (2025, 8 meses)", "Secundaria completa"),
    ("00000003", "MARIELA", "TICONA APAZA", "", "completa", "Practicante contable en estudio (2025, 1 año)",
     "Bachiller en Contabilidad – universidad pública de Puno (2025)"),
]


def clave_demo():
    return os.environ.get("CLAVE_DEMO") or os.environ.get("CLAVE_MODERADOR") or ""


def pdf_de_texto(lineas):
    """PDF mínimo con texto (para el CV de demostración), sin librerías extra."""
    contenido = "BT /F1 12 Tf 60 780 Td 16 TL " + " ".join(
        "(" + l.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ") '" for l in lineas) + " ET"
    flujo = contenido.encode("latin-1", "replace")
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(flujo)).encode() + b" >>\nstream\n" + flujo + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    salida = b"%PDF-1.4\n"
    posiciones = []
    for i, obj in enumerate(objetos, 1):
        posiciones.append(len(salida))
        salida += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(salida)
    salida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    salida += b"".join(f"{p:010d} 00000 n \n".encode() for p in posiciones)
    salida += f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return salida


def borrar_demo():
    n, _ = Oferta.objects.filter(es_ejemplo=True).delete()
    Usuario.objects.filter(email__endswith="@" + DOMINIO).delete()
    return n


class Command(BaseCommand):
    help = "Carga (o renueva) los datos de demostración: 25 ofertas en Juliaca, Arequipa y Cusco."

    def add_arguments(self, parser):
        parser.add_argument("--reiniciar", action="store_true", help="Borra y vuelve a crear los datos de demostración.")

    @transaction.atomic
    def handle(self, *args, **opts):
        hoy = timezone.localdate()
        if opts["reiniciar"]:
            borrar_demo()
        existentes = Oferta.objects.filter(es_ejemplo=True, empresa__usuario__email__endswith="@" + DOMINIO)
        if existentes.count() >= len(OFERTAS_LOTE1) and Usuario.objects.filter(documento="00000001").exists():
            # Ya están: solo se renuevan las fechas (el estado de revisión lo fija _estado_revision).
            n = existentes.update(fecha_vencimiento=hoy + timedelta(days=30))
            self._completar(f"Demostración: {n} ofertas renovadas (vencen en 30 días)")
            return
        borrar_demo()
        ahora = timezone.now()
        empresas = {}
        for clave, (nombre, razon, tipo, rubro, distrito, usuario_ingreso) in EMPRESAS.items():
            if clave in EMPRESAS_RETIRADAS:
                continue
            u = Usuario(rol="empleador", username=usuario_ingreso or f"demo-{clave}", email=f"{clave}@{DOMINIO}",
                        first_name=nombre[:150], acepto_tratamiento_datos=ahora)
            u.set_unusable_password()
            u.save()
            empresas[clave] = Empresa.objects.create(
                usuario=u, tipo_persona=tipo, nombre=nombre, razon_social=razon, ruc="", rubro=rubro,
                contacto_nombre=razon.replace(" (DEMO)", "").title() if tipo == "natural" else "Área de Recursos Humanos",
                distrito_id=distrito, verificada=True, verificacion_automatica=True, fecha_verificacion=ahora,
                estado_sunat="DEMOSTRACIÓN")
        tipos = {t.codigo: t for t in TipoEmpleo.objects.all()}
        ofertas = []
        for i, (emp, dist, puesto, rubro, nivel, docs, cod_tipos, jornada, horario, monto, detalle, vacantes,
                estudios, experiencia, contrato, desc, req) in enumerate(OFERTAS_LOTE1):
            o = Oferta.objects.create(
                empresa=empresas[emp], titulo=puesto, rubro=rubro, distrito_id=dist, tipo_contrato=contrato,
                jornada=jornada, horario=horario, sueldo_monto=monto, sueldo=detalle, vacantes=vacantes,
                nivel=nivel, requiere_cv=bool(docs[0]), requiere_titulo=bool(docs[1]),
                requiere_certificados=bool(docs[2]), requiere_experiencia=bool(docs[3]),
                nivel_estudios=estudios, experiencia_minima=experiencia, descripcion=desc, requisitos=req,
                correo_contacto=f"{emp}@{DOMINIO}", fecha_vencimiento=hoy + timedelta(days=15 + i % 16),
                estado=Oferta.Estado.PUBLICADA, es_ejemplo=True, fuente="plataforma",
                creado_por=empresas[emp].usuario, fecha_revision=ahora, ia_decision="aprobar", ia_riesgo=5,
                ia_revisada_en=ahora,
                ia_motivos="Oferta de demostración cargada aprobada para la presentación.\n"
                           "Revisión de demostración con reglas automáticas: sin cobros, datos bancarios ni contenido discriminatorio.")
            o.tipos_empleo.set([tipos[c] for c in cod_tipos if c in tipos])
            # Las más antiguas primero en la lista de «últimas»
            Oferta.objects.filter(pk=o.pk).update(creada=ahora - timedelta(hours=3 * (len(OFERTAS) - i)))
            ofertas.append(o)

        jovenes = []
        for dni, nombres, apellidos, cel, disp, exp, formacion in POSTULANTES:
            u = Usuario(rol="joven", documento=dni, username=f"dni-{dni}",
                        email=f"{nombres.split()[0].lower()}@{DOMINIO}", first_name=nombres, last_name=apellidos,
                        acepto_tratamiento_datos=ahora, identidad_verificada=ahora)
            u.set_unusable_password()
            u.save()
            PerfilJoven.objects.create(usuario=u, nombres=nombres.title(), apellidos=apellidos.title(),
                                       distrito_id="211101", disponibilidad=disp, experiencia=exp,
                                       formacion=formacion, habilidades="Atención al cliente, Excel básico")
            jovenes.append(u)
        lucia, carlos, mariela = jovenes
        cv = pdf_de_texto(["CURRICULUM VITAE - DOCUMENTO DE DEMOSTRACION", "", "Mariela Ticona Apaza",
                           "Bachiller en Contabilidad (2025)", "Practicante contable - 1 ano",
                           "Excel intermedio, PLE, PDT 621", "", "Este archivo es ficticio (TRABAJA + demo)."])
        titulo = pdf_de_texto(["CONSTANCIA DE EGRESADO - DOCUMENTO DE DEMOSTRACION", "", "Mariela Ticona Apaza",
                               "Escuela de Contabilidad", "", "Este archivo es ficticio (TRABAJA + demo)."])
        doc_cv = Documento.objects.create(propietario=mariela, tipo="cv", nombre_archivo="CV_Mariela_demo.pdf",
                                          contenido=cv, tamano=len(cv), paginas=1, huella=f"{zlib.crc32(cv):08x}")
        doc_tit = Documento.objects.create(propietario=mariela, tipo="titulo", nombre_archivo="Constancia_demo.pdf",
                                           contenido=titulo, tamano=len(titulo), paginas=1,
                                           huella=f"{zlib.crc32(titulo):08x}")

        for autor, emp, nota, texto in [
            (lucia, "lenio", 5, "Me respondieron en dos días y la entrevista fue puntual. Explicaron bien el horario y el pago."),
            (carlos, "altiplano", 4, "El proceso fue ordenado. Me citaron por la plataforma y me dijeron qué llevar."),
            (mariela, "sillar", 4, "Pidieron CV y constancia; la entrevista fue técnica pero respetuosa."),
        ]:
            Opinion.objects.create(empresa=empresas[emp], autor=autor, calificacion=nota, texto=texto,
                                   estado=Opinion.Estado.APROBADA, es_ejemplo=True)
        self._completar(f"Demostración cargada: {len(ofertas)} ofertas del primer lote, {len(jovenes)} postulantes")

    def _completar(self, inicio):
        """Pasos que se ejecutan siempre (base nueva o existente). Ninguno borra datos reales."""
        self._claves()
        nuevas = self._lote2()
        retiradas = self._depurar()
        self._estado_revision()
        self._actividad()
        demo = Oferta.objects.filter(es_ejemplo=True, empresa__usuario__email__endswith="@" + DOMINIO)
        puno = demo.filter(distrito__provincia__departamento_id="21")
        self.stdout.write(self.style.SUCCESS(
            f"{inicio}; {nuevas} del segundo lote agregadas; {retiradas} retiradas. Total demo: {demo.count()} "
            f"(región Puno {puno.count()}, de ellas Juliaca {puno.filter(distrito__provincia_id='2111').count()}); "
            f"aprobadas por el moderador demo: {demo.filter(estado='publicada').count()}; "
            f"postulaciones demo: {Postulacion.objects.filter(joven__documento__startswith='000000', joven__rol='joven').count()}."))

    def _depurar(self):
        """Quita las ofertas y empleadores de demostración retirados en la versión 12 (solo datos demo)."""
        demo = Oferta.objects.filter(es_ejemplo=True, empresa__usuario__email__endswith="@" + DOMINIO)
        n = 0
        for clave, titulo in RETIRADAS:
            n += demo.filter(empresa__usuario__username=usuario_de(clave), titulo=titulo).delete()[1].get("ofertas.Oferta", 0)
        Usuario.objects.filter(username__in=[usuario_de(c) for c in EMPRESAS_RETIRADAS],
                               email__endswith="@" + DOMINIO).delete()
        # Ofertas que cambiaron de distrito (Ilave y Ayaviri)
        from gestion.demo_lote2 import EMPRESAS_2, OFERTAS_2
        for o in OFERTAS_2:
            demo.filter(empresa__usuario__username=usuario_de(o[0]), titulo=o[2]).exclude(distrito_id=o[1]) \
                .update(distrito_id=o[1])
        for clave, datos in EMPRESAS_2.items():
            Empresa.objects.filter(usuario__username=usuario_de(clave)).exclude(distrito_id=datos[4]) \
                .update(distrito_id=datos[4])
        return n

    def _moderador_demo(self):
        u, creado = Usuario.objects.get_or_create(username="moderador.demo", defaults=dict(
            rol="moderador", email=f"moderador@{DOMINIO}", first_name="Moderador de demostración", is_active=False))
        if creado:
            u.set_unusable_password()
            u.save()
        return u

    def _estado_revision(self):
        """Solo 5 ofertas demo están aprobadas (por el «moderador de demostración»). Las demás quedan
        Pendientes de revisión (POR CONFIRMAR) para que el moderador real las apruebe o rechace.
        Lo que un moderador real ya revisó no se toca."""
        mod = self._moderador_demo()
        ahora = timezone.now()
        demo = Oferta.objects.filter(es_ejemplo=True, empresa__usuario__email__endswith="@" + DOMINIO)
        aprobar = set()
        for clave, titulo in APROBADAS_DEMO:
            aprobar.update(demo.filter(empresa__usuario__username=usuario_de(clave), titulo=titulo)
                           .values_list("pk", flat=True))
        for o in demo:
            revisada_por_real = o.revisado_por_id and o.revisado_por_id != mod.pk
            if o.pk in aprobar:
                if o.estado != Oferta.Estado.PUBLICADA or o.revisado_por_id != mod.pk:
                    if not revisada_por_real:
                        o.estado, o.revisado_por, o.fecha_revision = Oferta.Estado.PUBLICADA, mod, ahora - timedelta(hours=2)
                        o.enviada_en = o.enviada_en or o.creada
                        o.ia_motivos = ("Revisión de demostración con reglas automáticas: sin observaciones.\n"
                                        "Aprobada por el moderador de demostración (dato de prueba).")
                        o.save()
            elif not revisada_por_real and (o.estado != Oferta.Estado.REVISION or o.revisado_por_id):
                o.estado, o.revisado_por, o.fecha_revision, o.motivo_rechazo = Oferta.Estado.REVISION, None, None, ""
                o.ia_decision, o.ia_riesgo = "aprobar", 5
                o.enviada_en = o.enviada_en or o.creada
                o.ia_motivos = ("Revisión de demostración con reglas automáticas: sin observaciones.\n"
                                "Pendiente de la aprobación del moderador.")
                o.save()

    def _actividad(self):
        """Exactamente 5 postulaciones de demostración (de los 3 postulantes demo)."""
        ahora, hoy = timezone.now(), timezone.localdate()
        demo = Oferta.objects.filter(es_ejemplo=True, empresa__usuario__email__endswith="@" + DOMINIO)
        jovenes = {u.documento: u for u in Usuario.objects.filter(documento__in=["00000001", "00000002", "00000003"],
                                                                  rol="joven")}
        if len(jovenes) < 3:
            return
        mariela = jovenes["00000003"]
        doc_cv = mariela.documentos.filter(tipo="cv").first()
        if doc_cv is None:
            cv = pdf_de_texto(["CURRICULUM VITAE - DOCUMENTO DE DEMOSTRACION", "", "Mariela Ticona Apaza",
                               "Bachiller en Contabilidad (2025)", "Asesora de atencion al cliente - 1 ano",
                               "", "Este archivo es ficticio (TRABAJA + demo)."])
            doc_cv = Documento.objects.create(propietario=mariela, tipo="cv", nombre_archivo="CV_Mariela_demo.pdf",
                                              contenido=cv, tamano=len(cv), paginas=1, huella=f"{zlib.crc32(cv):08x}")
        extras = {"entrevista": dict(entrevista_fecha=hoy + timedelta(days=2), entrevista_hora="10:00",
                                     entrevista_modalidad="presencial",
                                     entrevista_lugar="Tienda principal, Juliaca (dirección de demostración)",
                                     respuesta_mensaje="Trae tu DNI.", respondida_en=ahora),
                  "seleccionada": dict(respuesta_mensaje="Te esperamos el martes a las 4:30 p. m.", respondida_en=ahora)}
        conservar = []
        for dni, (clave, titulo), estado in POSTULACIONES_DEMO:
            oferta = demo.filter(empresa__usuario__username=usuario_de(clave), titulo=titulo).first()
            if oferta is None:
                continue
            joven = jovenes[dni]
            p = Postulacion.objects.filter(oferta=oferta, joven=joven).first()
            if p is None:
                perfil = joven.perfil
                p = Postulacion.objects.create(
                    oferta=oferta, joven=joven, estado=estado, correo=joven.email, celular="",
                    disponibilidad=perfil.disponibilidad, experiencia=perfil.experiencia,
                    cv=doc_cv if dni == "00000003" else None, **extras.get(estado, {}))
                p.historial.create(estado=Postulacion.Estado.ENVIADA, cambiado_por=joven, nota="Postulación de demostración")
                if estado != "enviada":
                    p.historial.create(estado=estado, cambiado_por=oferta.empresa.usuario, nota="Respuesta de demostración")
            conservar.append(p.pk)
            VistaOferta.objects.get_or_create(oferta=oferta, usuario=joven)
        # Solo se limpian postulaciones de las cuentas demo; las de usuarios reales no se tocan.
        Postulacion.objects.filter(joven__in=jovenes.values(), oferta__es_ejemplo=True).exclude(pk__in=conservar).delete()

    def _lote2(self):
        """Agrega las 29 ofertas del segundo lote que falten (no borra ni duplica nada)."""
        from gestion.demo_lote2 import EMPRESAS_2, OFERTAS_2
        ahora, hoy = timezone.now(), timezone.localdate()
        empresas = {}
        for clave, (nombre, razon, tipo, rubro, distrito, verificada) in EMPRESAS_2.items():
            u = Usuario.objects.filter(username=f"demo-{clave}").first()
            if u is None:
                u = Usuario(rol="empleador", username=f"demo-{clave}", email=f"{clave}@{DOMINIO}",
                            first_name=nombre[:150], acepto_tratamiento_datos=ahora)
                u.set_unusable_password()
                u.save()
            empresa = Empresa.objects.filter(usuario=u).first() or Empresa.objects.create(
                usuario=u, tipo_persona=tipo, nombre=nombre, razon_social=razon, ruc="", rubro=rubro,
                contacto_nombre=(razon.replace(" (DEMO)", "").title() or nombre) if tipo == "natural" else "Área de Recursos Humanos",
                distrito_id=distrito, verificada=verificada, verificacion_automatica=verificada,
                fecha_verificacion=ahora if verificada else None, estado_sunat="DEMOSTRACIÓN")
            empresas[clave] = empresa
        tipos = {t.codigo: t for t in TipoEmpleo.objects.all()}
        nuevas = 0
        for i, (emp, dist, puesto, rubro, nivel, docs, cod_tipos, jornada, horario, monto, detalle, vacantes,
                estudios, experiencia, contrato, desc, req) in enumerate(OFERTAS_2):
            if Oferta.objects.filter(empresa=empresas[emp], titulo=puesto, es_ejemplo=True).exists():
                continue
            o = Oferta.objects.create(
                empresa=empresas[emp], titulo=puesto, rubro=rubro, distrito_id=dist, tipo_contrato=contrato,
                jornada=jornada, horario=horario, sueldo_monto=monto, sueldo=detalle, vacantes=vacantes,
                nivel=nivel, requiere_cv=bool(docs[0]), requiere_titulo=bool(docs[1]),
                requiere_certificados=bool(docs[2]), requiere_experiencia=bool(docs[3]),
                nivel_estudios=estudios, experiencia_minima=experiencia, descripcion=desc, requisitos=req,
                correo_contacto="" if emp == "miluzca" else f"{emp}@{DOMINIO}",
                fecha_vencimiento=hoy + timedelta(days=20 + i % 10),
                estado=Oferta.Estado.PUBLICADA, es_ejemplo=True, fuente="plataforma",
                creado_por=empresas[emp].usuario, fecha_revision=ahora, ia_decision="aprobar", ia_riesgo=5,
                ia_revisada_en=ahora,
                ia_motivos="Revisión de demostración con reglas automáticas (la IA de Anthropic no se usó).\n"
                           "Sin cobros, datos bancarios ni contenido discriminatorio.")
            o.tipos_empleo.set([tipos[c] for c in cod_tipos if c in tipos])
            Oferta.objects.filter(pk=o.pk).update(creada=ahora - timedelta(hours=2 * (len(OFERTAS_2) - i)))
            nuevas += 1
        return nuevas

    def _claves(self):
        """Aplica la contraseña de las cuentas de empleador demo (empresa.demo y negocio.demo) desde CLAVE_DEMO."""
        clave = clave_demo()
        for u in Usuario.objects.filter(username__in=["empresa.demo", "negocio.demo"]):
            if clave and not u.check_password(clave):
                u.set_password(clave)
                u.save(update_fields=["password"])
        if not clave:
            self.stdout.write(self.style.WARNING(
                "Sin CLAVE_DEMO: las cuentas empresa.demo y negocio.demo no tienen contraseña. Defínela en Render."))
