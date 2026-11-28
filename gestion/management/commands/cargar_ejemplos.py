"""
Carga datos de ejemplo para la demostración.
Uso:  python manage.py cargar_ejemplos
Todo lo que se crea aquí es FICTICIO y queda marcado como «Ejemplo».
"""
import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from cuentas.models import Empresa, PerfilJoven, Usuario
from gestion.models import registrar
from ofertas.catalogos import RUBROS_ANTERIORES
from ofertas.models import Oferta, Postulacion, Reporte, TipoEmpleo

import os
import secrets


def clave_demo():
    """La contraseña de las cuentas de prueba NO está en el código (el repositorio es público).
    Se toma de la variable de entorno CLAVE_DEMO; si no existe, se genera una al azar y se muestra en la consola."""
    return os.environ.get("CLAVE_DEMO") or ("Demo-" + secrets.token_urlsafe(9))

EMPRESAS = [
    # (nombre, rubro, zona, contacto, whatsapp, ruc, verificada)
    ("Hostal Kantuta Andina", "turismo", "centro", "Rosa Quispe", "951000101", "20600000011", True),
    ("Totora Tours Puno", "turismo", "puerto", "Julio Mamani", "951000102", "20600000012", True),
    ("Trucha Dorada Restobar", "restaurantes", "centro", "Elena Condori", "951000103", "10400000013", True),
    ("Ferretería El Altiplánico", "comercio", "bellavista", "Mario Apaza", "951000104", "20600000014", True),
    ("Panadería Doña Sabina", "produccion", "orkapata", "Sabina Choque", "951000105", "", True),
    ("Academia Pre Kollasuyo", "educacion", "laykakota", "Wilber Ccama", "951000106", "20600000016", True),
    ("Textiles Vicuña Real", "produccion", "alto_puno", "Nancy Huanca", "951000107", "20600000017", True),
    ("Botica Salud Total", "salud", "centro", "Carlos Flores", "951000108", "20600000018", True),
    ("Constructora Sillustani", "construccion", "salcedo", "Raúl Ticona", "951000109", "20600000019", False),
]

OFERTAS = [
    # (empresa_idx o None, titulo, rubro, zona, tipo, jornada, sueldo, vacantes, desc, req, fuente, nombre_externo)
    (0, "Recepcionista de hostal", "turismo", "centro", "empleo", "completo", "S/ 1,300 mensual", 1,
     "Atención a huéspedes, check-in y check-out, reservas por WhatsApp y Booking.", "Inglés básico. Turno rotativo. Mayor de 18 años.", "plataforma", ""),
    (0, "Personal de limpieza (fines de semana)", "limpieza", "centro", "empleo", "por_dias", "S/ 60 por día", 2,
     "Limpieza de habitaciones y áreas comunes los sábados y domingos.", "Responsable y puntual.", "plataforma", ""),
    (1, "Guía turístico para islas Uros y Taquile", "turismo", "puerto", "empleo", "por_dias", "S/ 80 por salida", 3,
     "Acompañar grupos de turistas en las excursiones en bote.", "Inglés intermedio. Estudiante o egresado de Turismo.", "plataforma", ""),
    (1, "Practicante de marketing digital", "tecnologia", "centro", "practica_pre", "medio", "Subvención S/ 600", 1,
     "Manejo de redes sociales, fotos y videos para TikTok e Instagram.", "Estudiante de Administración, Marketing o Comunicación.", "plataforma", ""),
    (2, "Mozo / moza", "restaurantes", "centro", "empleo", "completo", "S/ 1,200 + propinas", 2,
     "Atención en mesas en horario de almuerzo y cena.", "Trato amable y disponibilidad de horario.", "plataforma", ""),
    (2, "Ayudante de cocina", "restaurantes", "centro", "empleo", "completo", "S/ 1,250 mensual", 1,
     "Preparación de insumos, limpieza de cocina y apoyo al chef.", "Experiencia de 6 meses (deseable).", "plataforma", ""),
    (3, "Vendedor de mostrador", "ventas", "bellavista", "empleo", "completo", "S/ 1,300 mensual", 1,
     "Atención al cliente, cobranza y control de stock.", "Secundaria completa. Manejo básico de Excel.", "plataforma", ""),
    (3, "Repartidor con moto propia", "transporte", "bellavista", "empleo", "medio", "S/ 900 + movilidad", 1,
     "Reparto de pedidos dentro de Puno.", "Brevete A-IIa y SOAT vigente.", "plataforma", ""),
    (4, "Ayudante de panadería (madrugada)", "produccion", "orkapata", "empleo", "completo", "S/ 1,200 mensual", 1,
     "Amasado, horneado y empaque de pan. Turno de 3:00 a. m. a 11:00 a. m.", "No requiere experiencia, se capacita.", "plataforma", ""),
    (5, "Tutor de matemática para preuniversitarios", "educacion", "laykakota", "empleo", "por_horas", "S/ 25 por hora", 2,
     "Dictado de clases de reforzamiento por las tardes.", "Estudiante de últimos ciclos de Ingeniería o Educación.", "plataforma", ""),
    (5, "Practicante de administración", "oficina", "laykakota", "practica_pro", "completo", "Subvención S/ 1,130", 1,
     "Apoyo en matrículas, caja chica y archivo.", "Egresado de Administración o Contabilidad.", "plataforma", ""),
    (6, "Tejedora / tejedor a máquina", "produccion", "alto_puno", "empleo", "completo", "S/ 1,400 mensual", 3,
     "Tejido de chompas de alpaca para exportación.", "Experiencia en máquina tejedora.", "plataforma", ""),
    (7, "Técnico en farmacia", "salud", "centro", "empleo", "completo", "S/ 1,600 mensual", 1,
     "Dispensación de medicamentos y atención al público.", "Título técnico en Farmacia.", "plataforma", ""),
    (None, "Vendedora para tienda de abarrotes", "ventas", "centro", "empleo", "completo", "S/ 1,150 mensual", 1,
     "Atención en tienda cerca del mercado. Horario de 8 a. m. a 7 p. m.", "Secundaria completa.", "aviso_fisico", "Abarrotes Don Lucho"),
    (None, "Ayudante de mecánica", "otros", "salcedo", "empleo", "completo", "S/ 50 por día", 1,
     "Apoyo en taller de mototaxis.", "Ganas de aprender.", "aviso_fisico", "Taller Mecánico Los Andes"),
    (None, "Cajero para pollería", "restaurantes", "bellavista", "empleo", "medio", "S/ 700 mensual", 1,
     "Turno noche de 6 p. m. a 11 p. m.", "Manejo de caja y Yape/Plin.", "facebook", "Pollería El Brasero Puneño"),
    (None, "Encuestadores (proyecto de 2 semanas)", "otros", "juliaca", "empleo", "por_dias", "S/ 70 por día", 10,
     "Aplicar encuestas casa por casa en Juliaca.", "Estudiantes universitarios. Celular con internet.", "whatsapp", "Consultora Andina de Estudios"),
    (None, "Diseñador gráfico freelance", "tecnologia", "remoto", "empleo", "por_horas", "A tratar", 1,
     "Diseño de flyers y piezas para redes de un negocio local.", "Portafolio. Manejo de Canva o Illustrator.", "facebook", "Emprendimiento local"),
    (None, "Ayudante de construcción", "construccion", "jayllihuaya", "empleo", "por_dias", "S/ 65 por día", 4,
     "Obra de vivienda de 3 pisos.", "Mayor de 18 años.", "aviso_fisico", "Maestro de obra Sr. Pari"),
    (None, "Atención al cliente para tienda de celulares", "ventas", "centro", "empleo", "completo", "S/ 1,250 mensual", 1,
     "Venta de accesorios y recarga de equipos.", "Conocimientos básicos de celulares.", "web", "Tienda TecnoPuno"),
]

JOVENES = [
    ("Luz", "Mamani Ccori", "951100201", "luz@ejemplo.pe", "bellavista", "2003-04-12",
     "Administración – UNA Puno (VI semestre)", "Vendedora – tienda familiar (2023–2025)", "Excel, atención al cliente, quechua"),
    ("José", "Quispe Larico", "951100202", "", "salcedo", "2001-09-30",
     "Secundaria completa – IES Glorioso San Carlos", "Ayudante de construcción (2024, 4 meses)", "Trabajo en equipo, puntualidad, brevete A-I"),
    ("Andrea", "Coaquira Puma", "", "andrea@ejemplo.pe", "centro", "2004-01-22",
     "Turismo – Instituto Superior (egresada)", "Practicante – agencia de viajes (2025)", "Inglés intermedio, guiado, redes sociales"),
    ("Kevin", "Apaza Choque", "951100204", "kevin@ejemplo.pe", "orkapata", "2002-06-05",
     "Ingeniería de Sistemas – UNA Puno (VIII semestre)", "", "Python, soporte técnico, diseño en Canva"),
]


# Rubro, jornada, tipos de empleo y distrito (ubigeo INEI) de cada oferta de ejemplo
AJUSTES = {
    "Recepcionista de hostal": ("gastronomia", "diurna", ["tiempo_completo", "permanente"], "210101"),
    "Personal de limpieza (fines de semana)": ("servicios", "manana", ["temporal"], "210101"),
    "Guía turístico para islas Uros y Taquile": ("gastronomia", "manana", ["temporal", "tecnico"], "210101"),
    "Practicante de marketing digital": ("comercio", "tarde", ["medio_tiempo"], "210101"),
    "Mozo / moza": ("gastronomia", "diurna", ["tiempo_completo"], "210101"),
    "Ayudante de cocina": ("gastronomia", "diurna", ["tiempo_completo", "permanente"], "210101"),
    "Vendedor de mostrador": ("comercio", "diurna", ["tiempo_completo", "permanente"], "210101"),
    "Repartidor con moto propia": ("transporte", "tarde", ["medio_tiempo"], "210101"),
    "Ayudante de panadería (madrugada)": ("gastronomia", "nocturna", ["tiempo_completo"], "210101"),
    "Tutor de matemática para preuniversitarios": ("educacion", "tarde", ["medio_tiempo", "profesional"], "210101"),
    "Practicante de administración": ("administracion", "diurna", ["tiempo_completo"], "210101"),
    "Tejedora / tejedor a máquina": ("otros", "diurna", ["tiempo_completo", "tecnico"], "210101"),
    "Técnico en farmacia": ("salud", "diurna", ["tiempo_completo", "permanente", "tecnico"], "210101"),
    "Vendedora para tienda de abarrotes": ("comercio", "diurna", ["tiempo_completo"], "210101"),
    "Ayudante de mecánica": ("transporte", "diurna", ["tiempo_completo", "tecnico"], "210101"),
    "Cajero para pollería": ("gastronomia", "nocturna", ["medio_tiempo"], "210101"),
    "Encuestadores (proyecto de 2 semanas)": ("otros", "diurna", ["temporal", "por_contrato"], "211101"),
    "Diseñador gráfico freelance": ("tecnologia", "flexible", ["por_contrato"], "210101"),
    "Ayudante de construcción": ("construccion", "diurna", ["temporal"], "210101"),
    "Atención al cliente para tienda de celulares": ("comercio", "diurna", ["tiempo_completo"], "210101"),
    "Operario de obra": ("construccion", "diurna", ["temporal", "por_contrato"], "210101"),
    "Gana S/ 3,000 desde casa": ("otros", "flexible", [], None),
}

# Ofertas de ejemplo en otras provincias y regiones, para probar el filtro por ubicación
OFERTAS_OTRAS_ZONAS = [
    # (titulo, empleador, rubro, jornada, tipos, distrito, sueldo, descripcion, requisitos)
    ("Asistente contable", "Estudio Contable Altiplano", "administracion", "diurna", ["tiempo_completo", "profesional"],
     "211101", "S/ 1,800 mensual", "Registro de compras y ventas, declaraciones mensuales.", "Bachiller en Contabilidad."),
    ("Abogado(a) junior", "Estudio Jurídico Andino", "derecho", "diurna", ["tiempo_completo", "profesional", "permanente"],
     "211101", "S/ 2,500 mensual", "Apoyo en procesos civiles y laborales.", "Abogado(a) colegiado(a)."),
    ("Ingeniero(a) civil residente", "Constructora Ilave", "ingenieria", "diurna", ["por_contrato", "profesional"],
     "210501", "S/ 4,500 mensual", "Residencia de obra de saneamiento por 6 meses.", "Ingeniero civil colegiado, 2 años de experiencia."),
    ("Agente de seguridad (turno noche)", "Seguridad Lago Azul", "seguridad", "nocturna", ["tiempo_completo", "permanente"],
     "210101", "S/ 1,400 mensual", "Vigilancia de local comercial.", "Curso SUCAMEC vigente."),
    ("Técnico agropecuario", "Asociación de Productores de Azángaro", "agricultura", "manana", ["temporal", "tecnico"],
     "210201", "S/ 1,600 mensual", "Asistencia técnica a productores de leche y quinua.", "Técnico agropecuario."),
    ("Enfermero(a) para clínica", "Clínica Misti Salud", "salud", "flexible", ["tiempo_completo", "profesional"],
     "040101", "S/ 3,000 mensual", "Atención en hospitalización por turnos rotativos.", "Licenciado(a) en Enfermería, colegiado(a) y habilitado(a)."),
]

# Ofertas de ejemplo en otras regiones del país (alcance nacional)
OFERTAS_NACIONALES = [
    ("Asesor(a) de ventas en tienda", "Tienda Moda Centro", "comercio", "tarde", ["medio_tiempo"], "150101",
     "S/ 1,200 mensual", "Atención al cliente y caja en tienda del Cercado de Lima.", "Secundaria completa."),
    ("Analista de soporte TI", "Servicios Digitales Pacífico", "tecnologia", "diurna", ["tiempo_completo", "tecnico"], "150122",
     "S/ 2,800 mensual", "Soporte a usuarios y mantenimiento de equipos.", "Técnico o estudiante de Computación e Informática."),
    ("Operario(a) de almacén", "Logística Portuaria del Callao", "transporte", "nocturna", ["tiempo_completo", "temporal"], "070101",
     "S/ 1,500 mensual", "Carga, descarga y control de inventario.", "Mayor de 18 años, disponibilidad para turno noche."),
    ("Guía de turismo bilingüe", "Andes Travel Cusco", "gastronomia", "manana", ["temporal", "profesional"], "080101",
     "S/ 120 por día", "Guiado en el centro histórico y Valle Sagrado.", "Licenciado(a) en Turismo, inglés avanzado."),
    ("Docente de primaria", "Colegio Particular Santa Rosa", "educacion", "manana", ["por_contrato", "profesional"], "130101",
     "S/ 2,200 mensual", "Docencia en 3.er grado de primaria.", "Título en Educación Primaria."),
    ("Técnico(a) agrícola para campo", "Agroexportadora del Norte", "agricultura", "manana", ["temporal", "tecnico"], "200101",
     "S/ 1,700 mensual", "Supervisión de cosecha de mango y uva.", "Técnico agropecuario."),
    ("Asistente legal", "Estudio Jurídico Mantaro", "derecho", "diurna", ["tiempo_completo", "permanente"], "120101",
     "S/ 1,600 mensual", "Seguimiento de expedientes y atención a clientes.", "Bachiller o estudiante de últimos ciclos de Derecho."),
]

# Más ofertas simuladas, con empresas ficticias, para que la demostración se vea completa
OFERTAS_SIMULADAS_EXTRA = [
    # (titulo, empleador, rubro, jornada, tipos, distrito, sueldo, descripcion, requisitos, fuente, detalle_fuente)
    ("Ejecutivo(a) de ventas corporativas", "Distribuidora Andina del Sur S.A.C.", "comercio", "diurna",
     ["tiempo_completo", "permanente"], "150131", "S/ 2,000 + comisiones",
     "Prospección de clientes empresariales, visitas y seguimiento de cartera en Lima.",
     "Experiencia mínima de 1 año en ventas B2B. Licencia de conducir (deseable).", "plataforma", ""),
    ("Auxiliar contable", "Contadores Asociados Huamán & Ríos", "administracion", "diurna",
     ["tiempo_completo", "tecnico"], "150140", "S/ 1,600 mensual",
     "Registro de compras y ventas, conciliaciones bancarias y apoyo en declaraciones mensuales.",
     "Técnico o estudiante de Contabilidad. Manejo de Excel intermedio y PLE.", "plataforma", ""),
    ("Recepcionista de clínica", "Policlínico San Gabriel", "salud", "manana",
     ["medio_tiempo"], "040103", "S/ 1,000 mensual",
     "Atención al paciente, programación de citas y cobranza.",
     "Secundaria completa. Buen trato y manejo de computadora.", "facebook", "Grupo «Trabajos en Arequipa – Ofertas»"),
    ("Cocinero(a) para restaurante turístico", "Restaurante Sabores del Ande", "gastronomia", "tarde",
     ["tiempo_completo", "tecnico"], "080108", "S/ 1,800 mensual",
     "Preparación de carta novoandina y apoyo en inventario de cocina.",
     "Formación en cocina y 1 año de experiencia.", "aviso_fisico", "Aviso en la puerta del local, Av. El Sol"),
    ("Conductor(a) repartidor(a) categoría A-IIb", "Transportes Rápidos del Norte", "transporte", "manana",
     ["tiempo_completo", "permanente"], "140101", "S/ 1,900 mensual",
     "Reparto de mercadería a bodegas y minimarkets de Chiclayo.",
     "Licencia A-IIb vigente y récord de conductor limpio.", "whatsapp", "Grupo «Chamba Chiclayo y Lambayeque»"),
    ("Practicante de ingeniería industrial", "Lácteos Valle Verde", "ingenieria", "diurna",
     ["tiempo_completo"], "060101", "Subvención S/ 1,130", "Apoyo en control de calidad y mejora de procesos en planta.",
     "Estudiante de últimos ciclos de Ingeniería Industrial.", "bolsa_univ", "Bolsa de trabajo de universidad local"),
    ("Agente de seguridad para almacén", "Vigilancia Integral Paracas", "seguridad", "nocturna",
     ["tiempo_completo", "temporal"], "110101", "S/ 1,450 mensual",
     "Control de accesos y rondas en almacén agroexportador.", "Curso SUCAMEC vigente.", "plataforma", ""),
    ("Técnico(a) en enfermería", "Centro Médico Amazonía", "salud", "flexible",
     ["tiempo_completo", "tecnico"], "160101", "S/ 1,700 mensual", "Apoyo en tópico y hospitalización, turnos rotativos.",
     "Título de técnico en Enfermería.", "plataforma", ""),
    ("Docente de inglés", "Instituto de Idiomas Heroica", "educacion", "tarde",
     ["medio_tiempo", "profesional"], "230101", "S/ 30 por hora", "Clases para niños y adolescentes, niveles básico e intermedio.",
     "Inglés avanzado certificado.", "facebook", "Página «Empleos Tacna»"),
    ("Operario(a) de limpieza", "Servicios Generales Kuélap", "servicios", "manana",
     ["medio_tiempo", "permanente"], "010101", "S/ 800 mensual", "Limpieza de oficinas administrativas.",
     "Mayor de 18 años, puntualidad.", "aviso_fisico", "Aviso en la plaza de armas"),
    ("Desarrollador(a) web junior", "Pixel Norte Estudio Digital", "tecnologia", "flexible",
     ["tiempo_completo", "profesional"], "130111", "S/ 2,500 mensual", "Desarrollo y mantenimiento de páginas web para clientes.",
     "Conocimientos de HTML, CSS, JavaScript y Python o PHP.", "plataforma", ""),
    ("Asistente de campo agrícola", "Fundo Las Palmeras", "agricultura", "manana",
     ["temporal", "por_contrato"], "110101", "S/ 60 por día", "Apoyo en riego, fertilización y cosecha de uva.",
     "Disponibilidad inmediata.", "whatsapp", "Grupo «Trabajo en el campo – Ica»"),
    ("Asesor(a) legal laboral", "Consultora Jurídica Rímac", "derecho", "diurna",
     ["por_contrato", "profesional"], "150110", "S/ 3,200 mensual", "Absolver consultas laborales y elaborar contratos.",
     "Abogado(a) colegiado(a) con experiencia en derecho laboral.", "plataforma", ""),
]

# Origen realista de las ofertas recopiladas (nombres de grupos y lugares ficticios)
ORIGENES = {
    "Vendedora para tienda de abarrotes": ("aviso_fisico", "Aviso pegado en la puerta de la tienda, Jr. Deza", 3),
    "Ayudante de mecánica": ("aviso_fisico", "Cartel en el taller, Av. Circunvalación", 2),
    "Cajero para pollería": ("facebook", "Grupo «Empleos y chambas Puno – Juliaca»", 4),
    "Encuestadores (proyecto de 2 semanas)": ("whatsapp", "Grupo «Bolsa de trabajo estudiantes Juliaca»", 1),
    "Diseñador gráfico freelance": ("facebook", "Página «Emprendedores del Altiplano»", 5),
    "Ayudante de construcción": ("aviso_fisico", "Cartel en la obra, Jayllihuaya", 2),
    "Atención al cliente para tienda de celulares": ("web", "Página web del negocio", 6),
    "Gana S/ 3,000 desde casa": ("facebook", "Página sin datos del empleador", 1),
}

DNI_JOVENES = ["70000001", "70000002", "70000003", "70000004"]  # mismo orden que JOVENES
DNI_PERSONA_NATURAL = "40000005"  # Panadería Doña Sabina (sin RUC)


class Command(BaseCommand):
    help = "Carga empresas, jóvenes, ofertas y postulaciones de ejemplo (ficticias)."

    def add_arguments(self, parser):
        parser.add_argument("--borrar", action="store_true", help="Borra antes los datos de ejemplo existentes.")

    def actualizar_ejemplos(self, mod):
        """Pone al día las ofertas de ejemplo con los catálogos actuales (también en una base ya cargada)."""
        hoy = timezone.localdate()
        for o in Oferta.objects.filter(es_ejemplo=True):
            if o.titulo in AJUSTES:
                rubro, jornada, tipos, distrito = AJUSTES[o.titulo]
                o.rubro, o.jornada, o.distrito_id = rubro, jornada, distrito
                o.save(update_fields=["rubro", "jornada", "distrito"])
                o.tipos_empleo.set(TipoEmpleo.objects.filter(codigo__in=tipos))
        for i, (titulo, empleador, rubro, jornada, tipos, distrito, sueldo, desc, req) in enumerate(OFERTAS_OTRAS_ZONAS):
            o, creada = Oferta.objects.get_or_create(
                titulo=titulo, es_ejemplo=True,
                defaults=dict(nombre_empleador=empleador, rubro=rubro, jornada=jornada, distrito_id=distrito,
                              sueldo=sueldo, descripcion=desc, requisitos=req, fuente="web", estado="publicada",
                              fecha_vencimiento=hoy + timedelta(days=15 + i * 4), creado_por=mod,
                              revisado_por=mod, fecha_revision=timezone.now(), contacto_whatsapp=f"95110040{i}"))
            if creada:
                o.tipos_empleo.set(TipoEmpleo.objects.filter(codigo__in=tipos))
        for i, (titulo, empleador, rubro, jornada, tipos, distrito, sueldo, desc, req) in enumerate(OFERTAS_NACIONALES):
            o, creada = Oferta.objects.get_or_create(
                titulo=titulo, es_ejemplo=True,
                defaults=dict(nombre_empleador=empleador, rubro=rubro, jornada=jornada, distrito_id=distrito,
                              sueldo=sueldo, descripcion=desc, requisitos=req, fuente="web",
                              fuente_detalle="Página web del empleador", estado="publicada",
                              fecha_publicacion_original=hoy - timedelta(days=2 + i),
                              fecha_vencimiento=hoy + timedelta(days=12 + i * 3), creado_por=mod,
                              revisado_por=mod, fecha_revision=timezone.now(), contacto_whatsapp=f"95110050{i}"))
            if creada:
                o.tipos_empleo.set(TipoEmpleo.objects.filter(codigo__in=tipos))
        for i, (titulo, empleador, rubro, jornada, tipos, distrito, sueldo, desc, req, fuente, detalle) in \
                enumerate(OFERTAS_SIMULADAS_EXTRA):
            o, creada = Oferta.objects.get_or_create(
                titulo=titulo, es_ejemplo=True,
                defaults=dict(nombre_empleador=empleador, rubro=rubro, jornada=jornada, distrito_id=distrito,
                              sueldo=sueldo, descripcion=desc, requisitos=req, fuente=fuente, fuente_detalle=detalle,
                              estado="publicada", fecha_publicacion_original=None if fuente == "plataforma" else hoy - timedelta(days=1 + i % 5),
                              fecha_vencimiento=hoy + timedelta(days=10 + (i * 7) % 35), creado_por=mod,
                              revisado_por=mod, fecha_revision=timezone.now()))
            if creada:
                o.tipos_empleo.set(TipoEmpleo.objects.filter(codigo__in=tipos))
        # Las ofertas simuladas no llevan números de WhatsApp inventados (podrían ser de personas reales):
        # el botón usa el número de demostración configurado en WHATSAPP_DEMO.
        Oferta.objects.filter(es_ejemplo=True).exclude(contacto_whatsapp="").update(contacto_whatsapp="")
        for titulo, (fuente, detalle, dias) in ORIGENES.items():
            Oferta.objects.filter(titulo=titulo, es_ejemplo=True, fuente_detalle="").update(
                fuente=fuente, fuente_detalle=detalle, fecha_publicacion_original=hoy - timedelta(days=dias))
        Oferta.objects.filter(es_ejemplo=True, fuente="web", fuente_detalle="").update(fuente_detalle="Página web del empleador")
        from cuentas.models import Empresa as E
        for e in E.objects.filter(usuario__username__endswith="@demo.trabajamas"):
            e.rubro = RUBROS_ANTERIORES.get(e.rubro, e.rubro)
            e.distrito_id = e.distrito_id or "210101"
            e.save(update_fields=["rubro", "distrito"])

    def asignar_documentos(self):
        """Cuentas de prueba: RUC o DNI para empleadores y DNI para postulantes."""
        for i, (nombre, *_resto) in enumerate(EMPRESAS):
            ruc = EMPRESAS[i][5]
            u = Usuario.objects.filter(username=f"empresa{i + 1}@demo.trabajamas").first()
            if not u:
                continue
            u.documento = ruc or DNI_PERSONA_NATURAL
            u.save(update_fields=["documento"])
            Empresa.objects.filter(usuario=u).update(tipo_persona="empresa" if ruc else "natural")
        for (nom, ape, wsp, correo, *_r), dni in zip(JOVENES, DNI_JOVENES):
            Usuario.objects.filter(rol="joven", username=correo or wsp).update(documento=dni)

    def actualizar_claves(self):
        """Si existe CLAVE_DEMO, todas las cuentas de prueba (moderador y empresas demo) pasan a usarla."""
        if not os.environ.get("CLAVE_DEMO"):
            return
        for u in Usuario.objects.filter(username__in=["moderador"]) | Usuario.objects.filter(
                username__endswith="@demo.trabajamas"):
            u.set_password(os.environ["CLAVE_DEMO"])
            u.save(update_fields=["password"])

    @transaction.atomic
    def handle(self, *args, **opts):
        CLAVE_DEMO = clave_demo()
        random.seed(7)
        if opts["borrar"]:
            Postulacion.objects.filter(oferta__es_ejemplo=True).delete()
            Oferta.objects.filter(es_ejemplo=True).delete()
            Usuario.objects.filter(username__endswith="@demo.trabajamas").delete()
            Usuario.objects.filter(email__endswith="@ejemplo.pe").delete()
            Usuario.objects.filter(whatsapp__startswith="951100").delete()
        if Oferta.objects.filter(es_ejemplo=True).exists():
            self.actualizar_claves()
            self.asignar_documentos()
            mod = Usuario.objects.filter(username="moderador").first()
            self.actualizar_ejemplos(mod)
            self.stdout.write(self.style.WARNING("Ya hay datos de ejemplo (se actualizaron DNI/RUC de las cuentas de prueba). "
                                                 "Usa --borrar para recargarlos."))
            return

        hoy = timezone.localdate()

        mod, creado = Usuario.objects.get_or_create(
            username="moderador",
            defaults={"rol": "moderador", "is_staff": True, "is_superuser": True, "first_name": "Moderador",
                      "last_name": "MTPE", "email": "moderador@demo.trabajamas", "acepto_tratamiento_datos": timezone.now()},
        )
        if creado:
            mod.set_password(CLAVE_DEMO)
            mod.save()

        empresas = []
        for i, (nombre, rubro, zona, contacto, wsp, ruc, verificada) in enumerate(EMPRESAS):
            u = Usuario.objects.create(
                username=f"empresa{i + 1}@demo.trabajamas", email=f"empresa{i + 1}@demo.trabajamas",
                rol="empleador", first_name=contacto.split()[0], last_name=contacto.split()[1],
                acepto_tratamiento_datos=timezone.now(),
            )
            u.set_password(CLAVE_DEMO)
            u.save()
            empresas.append(Empresa.objects.create(
                usuario=u, nombre=nombre, rubro=RUBROS_ANTERIORES.get(rubro, rubro), zona=zona, distrito_id="210101", contacto_nombre=contacto, ruc=ruc,
                direccion="Dirección de ejemplo", verificada=verificada,
                verificada_por=mod if verificada else None, fecha_verificacion=timezone.now() if verificada else None,
            ))

        ofertas = []
        for e_idx, titulo, rubro, zona, tipo, jornada, sueldo, vac, desc, req, fuente, externo in OFERTAS:
            empresa = empresas[e_idx] if e_idx is not None else None
            o = Oferta.objects.create(
                empresa=empresa, nombre_empleador=externo, titulo=titulo, rubro=rubro, zona=zona,
                tipo_contrato=tipo, jornada=jornada, sueldo=sueldo, vacantes=vac, descripcion=desc, requisitos=req,
                contacto_whatsapp=(EMPRESAS[e_idx][4] if e_idx is not None else f"9511003{len(ofertas):02d}"),
                fuente=fuente, fecha_vencimiento=hoy + timedelta(days=random.randint(5, 40)),
                estado="publicada", es_ejemplo=True, creado_por=empresa.usuario if empresa else mod,
                revisado_por=mod, fecha_revision=timezone.now(),
            )
            ofertas.append(o)

        # Una oferta pendiente de revisión y una rechazada, para mostrar la moderación
        Oferta.objects.create(
            empresa=empresas[8], titulo="Operario de obra", rubro="construccion", zona="salcedo", jornada="completo",
            sueldo="S/ 1,500 mensual", descripcion="Obra en Salcedo, 3 meses.", requisitos="Experiencia en obra.",
            fecha_vencimiento=hoy + timedelta(days=20), estado="revision", es_ejemplo=True, creado_por=empresas[8].usuario,
        )
        Oferta.objects.create(
            nombre_empleador="Empresa sin datos", titulo="Gana S/ 3,000 desde casa", rubro="otros", zona="remoto",
            jornada="por_horas", descripcion="Solo necesitas invertir S/ 100 para empezar.", fuente="facebook",
            fecha_vencimiento=hoy + timedelta(days=10), estado="rechazada", es_ejemplo=True, creado_por=mod,
            motivo_rechazo="Pide dinero al postulante: posible estafa.", revisado_por=mod, fecha_revision=timezone.now(),
        )

        jovenes = []
        for nom, ape, wsp, correo, zona, nac, form, exp, hab in JOVENES:
            u = Usuario.objects.create(
                username=correo or wsp, email=correo or None, whatsapp=wsp or None, rol="joven",
                first_name=nom, last_name=ape, acepto_tratamiento_datos=timezone.now(),
            )
            u.set_password(CLAVE_DEMO)
            u.save()
            PerfilJoven.objects.create(usuario=u, nombres=nom, apellidos=ape, zona=zona, fecha_nacimiento=nac,
                                       formacion=form, experiencia=exp, habilidades=hab)
            jovenes.append(u)

        flujo = [
            (0, 6, ["vista", "entrevista"]), (0, 3, ["vista"]), (1, 18, ["vista", "seleccionada"]),
            (1, 7, []), (2, 2, ["vista", "entrevista"]), (2, 0, ["vista", "no_seleccionada"]),
            (3, 17, ["vista"]), (3, 9, []),
        ]
        for j_idx, o_idx, cambios in flujo:
            oferta = ofertas[o_idx]
            p = Postulacion.objects.create(oferta=oferta, joven=jovenes[j_idx], mensaje="Me interesa el puesto.")
            p.historial.create(estado="enviada", cambiado_por=jovenes[j_idx], nota="Postulación enviada")
            quien = oferta.empresa.usuario if oferta.empresa else mod
            for c in cambios:
                p.cambiar_estado(c, quien)

        # Repartir fechas en las últimas 6 semanas para que el reporte semanal se vea realista
        ahora = timezone.now()
        for o in ofertas:
            Oferta.objects.filter(pk=o.pk).update(creada=ahora - timedelta(days=random.randint(0, 40)))
        for i, u in enumerate(jovenes):
            Usuario.objects.filter(pk=u.pk).update(date_joined=ahora - timedelta(days=35 - i * 9))
        for p in Postulacion.objects.filter(oferta__es_ejemplo=True):
            Postulacion.objects.filter(pk=p.pk).update(creada=ahora - timedelta(days=random.randint(0, 25)))

        self.asignar_documentos()
        self.actualizar_ejemplos(mod)
        self.actualizar_claves()
        Reporte.objects.create(oferta=ofertas[17], motivo="vencida", detalle="Llamé y me dijeron que ya no buscan.")
        registrar(mod, "Cargó datos de ejemplo", "Sistema", f"{len(ofertas)} ofertas, {len(jovenes)} jóvenes")

        self.stdout.write(self.style.SUCCESS(
            f"Listo: {len(empresas)} empresas, {len(ofertas) + 2} ofertas, {len(jovenes)} jóvenes.\n"
            f"Cuentas de prueba:\n"
            f"  Postulante (ingreso con DNI): DNI 70000001\n"
            f"  Empleador (ingreso con cuenta): RUC 20600000011, contraseña {CLAVE_DEMO}\n"
            f"  Moderador: usuario moderador, contraseña {CLAVE_DEMO}"
        ))
