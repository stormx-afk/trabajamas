"""Listas fijas usadas en formularios y filtros.
ZONAS: barrios de la ciudad de Puno (referencia opcional, complementa al distrito)."""

ZONAS = [
    ("centro", "Centro de Puno"),
    ("bellavista", "Bellavista"),
    ("orkapata", "Orkapata"),
    ("alto_puno", "Alto Puno"),
    ("salcedo", "Salcedo"),
    ("jayllihuaya", "Jayllihuaya"),
    ("chanu_chanu", "Chanu Chanu"),
    ("laykakota", "Laykakota / Huajsapata"),
    ("puerto", "Puerto / Muelle"),
    ("juliaca", "Juliaca"),
    ("remoto", "Trabajo remoto"),
    ("otra", "Otra zona"),
]

RUBROS = [
    ("construccion", "Construcción"),
    ("salud", "Salud"),
    ("educacion", "Educación"),
    ("administracion", "Administración y contabilidad"),
    ("derecho", "Derecho"),
    ("ingenieria", "Ingeniería"),
    ("comercio", "Comercio y ventas"),
    ("gastronomia", "Gastronomía y turismo"),
    ("transporte", "Transporte y logística"),
    ("agricultura", "Agricultura y ganadería"),
    ("tecnologia", "Tecnología e informática"),
    ("servicios", "Servicios generales"),
    ("seguridad", "Seguridad"),
    ("otros", "Otros"),
]

# Equivalencia de los rubros de la versión 1 (para migrar datos existentes)
RUBROS_ANTERIORES = {
    "ventas": "comercio", "restaurantes": "gastronomia", "turismo": "gastronomia", "construccion": "construccion",
    "transporte": "transporte", "oficina": "administracion", "educacion": "educacion", "tecnologia": "tecnologia",
    "limpieza": "servicios", "comercio": "comercio", "salud": "salud", "produccion": "otros", "otros": "otros",
}

# Modalidad: empleo o práctica (Ley N.° 28518)
TIPOS_CONTRATO = [
    ("empleo", "Empleo"),
    ("practica_pre", "Práctica preprofesional"),
    ("practica_pro", "Práctica profesional"),
]

JORNADAS = [
    ("manana", "Turno mañana"),
    ("tarde", "Turno tarde"),
    ("diurna", "Jornada diurna"),
    ("nocturna", "Jornada nocturna"),
    ("flexible", "Horario flexible"),
]

# Tipo de empleo (una oferta puede tener varios: p. ej. tiempo completo + permanente + técnico)
TIPOS_EMPLEO = [
    ("tiempo_completo", "Tiempo completo"),
    ("medio_tiempo", "Medio tiempo"),
    ("temporal", "Temporal"),
    ("permanente", "Permanente"),
    ("por_contrato", "Por contrato"),
    ("profesional", "Profesional"),
    ("tecnico", "Técnico"),
]

# Equivalencia de la "jornada" de la versión 1 → (nueva jornada, tipos de empleo)
JORNADAS_ANTERIORES = {
    "completo": ("diurna", ["tiempo_completo"]),
    "medio": ("flexible", ["medio_tiempo"]),
    "por_dias": ("flexible", ["temporal"]),
    "por_horas": ("flexible", ["medio_tiempo"]),
}

FUENTES = [
    ("plataforma", "Publicada directamente en TRABAJA +"),
    ("empleos_peru", "Empleos Perú (Ministerio de Trabajo)"),
    ("convocatoria", "Convocatoria de entidad pública (CAS u otra)"),
    ("computrabajo", "Computrabajo"),
    ("bumeran", "Bumeran"),
    ("indeed", "Indeed"),
    ("linkedin", "LinkedIn"),
    ("bolsa_univ", "Bolsa de trabajo de universidad o instituto"),
    ("facebook", "Grupo o página de Facebook"),
    ("whatsapp", "Grupo de WhatsApp"),
    ("aviso_fisico", "Aviso físico (paradero, mercado, local)"),
    ("web", "Otra página web"),
]

# Qué se pide en "detalle de la fuente" según el tipo, para que el moderador lo complete bien
AYUDA_FUENTE = {
    "facebook": "Nombre del grupo o página",
    "whatsapp": "Nombre del grupo",
    "aviso_fisico": "Lugar exacto del aviso",
    "convocatoria": "Entidad y código de la convocatoria",
    "bolsa_univ": "Universidad o instituto",
}


# Nivel de estudios mínimo que pide la oferta
NIVELES_ESTUDIO = [
    ("sin_requisito", "Sin requisito de estudios"),
    ("secundaria", "Secundaria completa"),
    ("tecnico", "Técnico"),
    ("universitario", "Universitario (estudiante o egresado)"),
    ("titulado", "Titulado o colegiado"),
]

# Ciudades destacadas para la demostración (filtro rápido). Valor: código de provincia INEI.
CIUDADES = [
    ("2101", "Puno"),
    ("2111", "Juliaca"),
    ("0401", "Arequipa"),
    ("0801", "Cusco"),
    ("1501", "Lima"),
]

# Rangos de salario mensual para el filtro (S/)
RANGOS_SALARIO = [
    ("0-1130", "Hasta S/ 1,130"),
    ("1130-2000", "S/ 1,130 a S/ 2,000"),
    ("2000-3500", "S/ 2,000 a S/ 3,500"),
    ("3500-", "Más de S/ 3,500"),
]
