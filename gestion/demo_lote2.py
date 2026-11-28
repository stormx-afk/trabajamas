"""
Segundo lote de ofertas de DEMOSTRACIÓN. Versión 12: Puno se redujo (la región Puno tiene 6 empleos en total,
2 de ellos en Juliaca, que vienen del primer lote) y se agregó la oferta de mesera de Miluzca Soncco Aquino.
Original (versión 11): Puno 9, Arequipa 3, Cusco 5, Lima 12.
Se suma a las 25 del primer lote (cargar_demo.py) sin borrarlas. Todo es ficticio.

Las empresas con verificada=False dejan sus ofertas en POR CONFIRMAR: los postulantes las ven, pero no pueden postular
hasta que un moderador valide al empleador (entonces pasan solas a CONFIRMADO).
"""

# clave: (nombre comercial, razón social o titular, tipo_persona, rubro, distrito, verificada)
EMPRESAS_2 = {
    # PUNO
    "titicaca_hotel": ("Hotel Mirador del Lago", "HOTEL MIRADOR DEL LAGO S.A.C. (DEMO)", "empresa", "gastronomia", "210101", True),
    "ferreteria_puno": ("Ferretería El Altiplano Norte", "FERRETERÍA EL ALTIPLANO NORTE E.I.R.L. (DEMO)", "empresa", "comercio", "210501", True),
    "clinica_puno": ("Policlínico Santa Rosa", "POLICLÍNICO SANTA ROSA S.A.C. (DEMO)", "empresa", "salud", "210801", True),
    # Empleadora indicada por el usuario. Sin DNI, RUC, dirección, teléfono ni correo: quedan pendientes de completar.
    "miluzca": ("Miluzca Soncco Aquino", "", "natural", "gastronomia", "210101", False),
    # AREQUIPA
    "callcenter_aqp": ("Contacto Sur Servicios", "CONTACTO SUR SERVICIOS S.A.C. (DEMO)", "empresa", "servicios", "040110", True),
    "taller_aqp": ("Taller Mecánico Los Volcanes", "JORGE LUIS ZEGARRA PAZ (DEMO)", "natural", "otros", "040109", True),
    # CUSCO
    "hotel_cusco": ("Hotel Piedra Inca", "HOTEL PIEDRA INCA S.A.C. (DEMO)", "empresa", "gastronomia", "080101", True),
    "delivery_cusco": ("Rápido Qosqo Delivery", "RÁPIDO QOSQO DELIVERY S.A.C. (DEMO)", "empresa", "transporte", "080108", True),
    "obra_cusco": ("Obras y Acabados Sacsay", "RAÚL HUAMÁN CCORI (DEMO)", "natural", "construccion", "080104", False),
    # LIMA
    "retail_lima": ("Tiendas Pacífico Hogar", "TIENDAS PACÍFICO HOGAR S.A.C. (DEMO)", "empresa", "comercio", "150101", True),
    "banca_lima": ("Contact Center Andino", "CONTACT CENTER ANDINO S.A. (DEMO)", "empresa", "servicios", "150131", True),
    "resto_lima": ("Restaurante Brasa Limeña", "BRASA LIMEÑA S.A.C. (DEMO)", "empresa", "gastronomia", "150122", True),
    "clinica_lima": ("Clínica San Borja Salud", "CLÍNICA SAN BORJA SALUD S.A.C. (DEMO)", "empresa", "salud", "150130", True),
    "logistica_lima": ("Logística Callao Express", "LOGÍSTICA CALLAO EXPRESS S.A.C. (DEMO)", "empresa", "transporte", "150136", True),
    "estudio_lima": ("Estudio Contable Lince", "ANA MARÍA TORRES VEGA (DEMO)", "natural", "administracion", "150116", True),
    "limpieza_lima": ("Limpieza Total Surco", "SERVICIOS LIMPIEZA TOTAL S.A.C. (DEMO)", "empresa", "servicios", "150140", False),
    "constructora_lima": ("Constructora Costa Verde", "CONSTRUCTORA COSTA VERDE S.A. (DEMO)", "empresa", "construccion", "150122", True),
}

P, O = "profesional", "operativo"
# Igual formato que OFERTAS en cargar_demo.py
OFERTAS_2 = [
    # ---------------- REGIÓN PUNO (4 aquí + 2 de Juliaca del primer lote = 6)
    ("miluzca", "210101", "Mesera", "gastronomia", O, (0, 0, 0, 0), ["tiempo_completo"],
     "flexible", "Por coordinar con la empleadora (dato pendiente de completar)", None, "", 1, "sin_requisito",
     "Atención al cliente (de preferencia)",
     "empleo", "Se requiere una mesera responsable, amable y con buena disposición para atender a los clientes en un "
               "establecimiento de comida.\n\nFunciones principales:\n- Atender a los clientes.\n"
               "- Recibir y registrar pedidos.\n- Servir alimentos y bebidas.\n"
               "- Mantener limpia y ordenada el área de atención.\n- Brindar un trato amable a los clientes.",
     "- Tener buen trato y comunicación.\n- Ser responsable y puntual.\n- Tener disponibilidad de horario.\n"
     "- Tener experiencia en atención al cliente, de preferencia."),
    ("titicaca_hotel", "210101", "Recepcionista de hotel", "gastronomia", O, (0, 0, 0, 0), ["tiempo_completo"],
     "flexible", "Turnos rotativos de 8 horas (incluye fines de semana)", 1400, "", 2, "secundaria", "",
     "empleo", "Registro de huéspedes, reservas por teléfono y correo, cobro de estadías y orientación turística sobre el lago Titicaca.",
     "Trato amable. Inglés básico (deseable)."),
    ("ferreteria_puno", "210501", "Vendedor(a) de ferretería", "comercio", O, (0, 0, 0, 0), ["tiempo_completo", "permanente"],
     "diurna", "Lunes a sábado, 8:00 a. m. a 6:00 p. m.", 1350, "+ comisiones", 1, "secundaria", "",
     "empleo", "Atención en mostrador, cotizaciones de materiales de construcción y despacho a obra.",
     "Conocimiento básico de materiales (deseable). Se capacita."),
    ("clinica_puno", "210801", "Técnica(o) en enfermería", "salud", P, (1, 1, 0, 0), ["tiempo_completo", "tecnico"],
     "flexible", "Turnos rotativos de 12 horas", 1600, "", 2, "tecnico", "",
     "empleo", "Apoyo en tópico y hospitalización: control de funciones vitales, preparación de pacientes y registro.",
     "Título técnico en Enfermería."),
    ("callcenter_aqp", "040110", "Asesor(a) de atención al cliente", "servicios", O, (0, 0, 0, 0), ["tiempo_completo"],
     "diurna", "Lunes a sábado, turnos de 6 horas", 1250, "+ bonos por metas", 8, "secundaria", "",
     "empleo", "Atención de llamadas y chat de clientes de una empresa de telefonía: consultas, reclamos y seguimiento.",
     "Secundaria completa. Buena dicción y manejo de computadora."),
    ("callcenter_aqp", "040110", "Supervisor(a) de calidad de llamadas", "administracion", P, (1, 0, 0, 1), ["tiempo_completo", "profesional"],
     "diurna", "Lunes a viernes, 9:00 a. m. a 6:00 p. m.", 2600, "", 1, "universitario", "1 año supervisando equipos de atención",
     "empleo", "Monitoreo de llamadas, retroalimentación a asesores y reportes semanales de calidad.",
     "Estudios universitarios en Administración, Psicología o afines."),
    ("taller_aqp", "040109", "Ayudante de mecánica automotriz", "otros", O, (0, 0, 0, 0), ["tiempo_completo"],
     "diurna", "Lunes a sábado, 8:00 a. m. a 5:00 p. m.", 1200, "", 1, "secundaria", "",
     "empleo", "Apoyo en cambio de aceite, frenos y suspensión; limpieza y orden del taller.",
     "Ganas de aprender. Estudios técnicos en mecánica (deseable)."),
    # ---------------- CUSCO (5)
    ("hotel_cusco", "080101", "Bartender", "gastronomia", O, (0, 0, 0, 1), ["tiempo_completo"],
     "nocturna", "Martes a domingo, 5:00 p. m. a 1:00 a. m.", 1500, "+ propinas", 1, "secundaria", "6 meses preparando cócteles",
     "empleo", "Preparación de cócteles clásicos y con pisco en el bar del hotel; control de inventario de barra.",
     "Inglés básico. Curso de bartender (deseable)."),
    ("hotel_cusco", "080101", "Jefe(a) de recepción", "gastronomia", P, (1, 1, 0, 1), ["tiempo_completo", "profesional", "permanente"],
     "flexible", "Turnos rotativos", 3000, "", 1, "universitario", "2 años en recepción de hotel",
     "empleo", "Coordinación del equipo de recepción, manejo del sistema de reservas y atención de incidencias de huéspedes.",
     "Profesional en Hotelería o Turismo. Inglés avanzado."),
    ("delivery_cusco", "080108", "Motorizado(a) de delivery", "transporte", O, (0, 0, 0, 0), ["tiempo_completo"],
     "tarde", "Lunes a domingo con un día de descanso, 12:00 m. a 10:00 p. m.", 1300, "+ pago por pedido", 5, "sin_requisito", "",
     "empleo", "Entrega de pedidos de restaurantes y tiendas dentro de la ciudad del Cusco.",
     "Licencia de moto B-IIb y SOAT vigente. Celular con internet."),
    ("obra_cusco", "080104", "Albañil", "construccion", O, (0, 0, 0, 1), ["temporal"],
     "diurna", "Lunes a sábado, 7:00 a. m. a 4:00 p. m.", 2000, "pago semanal", 2, "sin_requisito", "1 año como albañil",
     "empleo", "Construcción de muros, tarrajeo y acabados en vivienda de 2 pisos. Contrato por 3 meses.",
     "Experiencia en obra. Herramientas básicas propias."),
    ("obra_cusco", "080104", "Ayudante de obra", "construccion", O, (0, 0, 0, 0), ["temporal"],
     "diurna", "Lunes a sábado, 7:00 a. m. a 4:00 p. m.", 1400, "pago semanal", 3, "sin_requisito", "",
     "empleo", "Traslado de materiales, mezcla de concreto y limpieza de obra.",
     "Mayor de 18 años. Se entregan EPP."),
    # ---------------- LIMA (12)
    ("retail_lima", "150101", "Promotor(a) de ventas", "comercio", O, (0, 0, 0, 0), ["tiempo_completo"],
     "flexible", "Turnos rotativos de 8 horas en tienda del Centro de Lima", 1250, "+ comisiones", 4, "secundaria", "",
     "empleo", "Asesoría a clientes en la sección de electrodomésticos, demostración de productos y cierre de ventas.",
     "Secundaria completa. Facilidad de palabra."),
    ("retail_lima", "150101", "Cajero(a)", "comercio", O, (0, 0, 0, 0), ["tiempo_completo"],
     "flexible", "Turnos rotativos de 8 horas", 1200, "", 3, "secundaria", "",
     "empleo", "Cobro en caja, arqueos de turno y atención de devoluciones.",
     "Manejo de dinero y POS (deseable)."),
    ("retail_lima", "150101", "Analista de inventarios", "administracion", P, (1, 1, 0, 1), ["tiempo_completo", "profesional"],
     "diurna", "Lunes a viernes, 8:30 a. m. a 6:00 p. m.", 3200, "", 1, "universitario", "1 año en control de inventarios",
     "empleo", "Control de stock de tiendas, análisis de mermas y reportes en Excel y ERP.",
     "Bachiller en Administración, Ingeniería Industrial o afines. Excel avanzado."),
    ("banca_lima", "150131", "Asesor(a) telefónico de cobranzas", "servicios", O, (0, 0, 0, 0), ["tiempo_completo"],
     "diurna", "Lunes a sábado, 6 horas diarias", 1300, "+ bonos", 10, "secundaria", "",
     "empleo", "Gestión telefónica de pagos pendientes y acuerdos de pago con clientes, con guiones definidos.",
     "Secundaria completa. Buena comunicación."),
    ("banca_lima", "150131", "Analista de recursos humanos", "administracion", P, (1, 1, 0, 1), ["tiempo_completo", "profesional", "permanente"],
     "diurna", "Lunes a viernes, 9:00 a. m. a 6:00 p. m.", 3500, "", 1, "titulado", "2 años en selección de personal",
     "empleo", "Procesos de selección masiva, inducción de nuevos asesores y seguimiento de indicadores de rotación.",
     "Licenciado en Psicología o Administración."),
    ("resto_lima", "150122", "Parrillero(a)", "gastronomia", O, (0, 0, 0, 1), ["tiempo_completo"],
     "tarde", "Martes a domingo, 12:00 m. a 10:00 p. m.", 1800, "", 1, "sin_requisito", "1 año en parrilla o pollería",
     "empleo", "Preparación de anticuchos, parrillas y pollos a la brasa; control de la parrilla y de la cámara de frío.",
     "Experiencia comprobable. Carné de sanidad."),
    ("resto_lima", "150122", "Anfitriona / anfitrión", "gastronomia", O, (0, 0, 0, 0), ["medio_tiempo"],
     "tarde", "Jueves a domingo, 6:00 p. m. a 11:00 p. m.", 900, "", 1, "secundaria", "",
     "empleo", "Recepción de comensales, manejo de reservas y asignación de mesas.",
     "Trato cordial. Inglés básico (deseable)."),
    ("clinica_lima", "150130", "Licenciada(o) en enfermería", "salud", P, (1, 1, 1, 1), ["tiempo_completo", "profesional", "por_contrato"],
     "flexible", "Turnos rotativos de 12 horas", 3800, "", 3, "titulado", "1 año en emergencia o UCI",
     "empleo", "Atención de pacientes en emergencia, administración de tratamientos y coordinación con el equipo médico.",
     "Licenciatura en Enfermería, colegiatura y habilidad vigentes."),
    ("logistica_lima", "150136", "Chofer de camión (A-IIIb)", "transporte", O, (0, 0, 0, 1), ["tiempo_completo", "permanente"],
     "diurna", "Lunes a sábado, 6:00 a. m. a 4:00 p. m.", 2800, "", 2, "secundaria", "2 años manejando camión",
     "empleo", "Distribución de mercadería a supermercados de Lima Metropolitana.",
     "Licencia A-IIIb vigente sin papeletas graves."),
    ("estudio_lima", "150116", "Practicante de contabilidad", "administracion", P, (1, 0, 0, 0), ["medio_tiempo"],
     "manana", "Lunes a viernes, 8:00 a. m. a 1:00 p. m.", 1130, "subvención", 1, "universitario", "",
     "practica_pre", "Registro de comprobantes, declaraciones mensuales de pequeños negocios y archivo.",
     "Estudiante de Contabilidad desde 6.º ciclo. Convenio con su institución."),
    ("limpieza_lima", "150140", "Operario(a) de limpieza de oficinas", "servicios", O, (0, 0, 0, 0), ["tiempo_completo"],
     "manana", "Lunes a sábado, 6:00 a. m. a 2:00 p. m.", 1130, "", 6, "sin_requisito", "",
     "empleo", "Limpieza de oficinas, baños y áreas comunes en edificios empresariales de Surco.",
     "Responsable y puntual. No se necesita experiencia."),
    ("constructora_lima", "150122", "Maestro(a) de obra", "construccion", P, (1, 0, 1, 1), ["tiempo_completo", "tecnico", "por_contrato"],
     "diurna", "Lunes a sábado, 7:00 a. m. a 5:00 p. m.", 4000, "", 1, "tecnico", "3 años como maestro de obra en edificios",
     "empleo", "Dirección de cuadrillas en edificio de 10 pisos: lectura de planos, control de avance y calidad.",
     "Certificado de capacitación en construcción (SENCICO o similar)."),
]
