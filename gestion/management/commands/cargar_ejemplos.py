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
from ofertas.models import Oferta, Postulacion, Reporte

CLAVE_DEMO = "TrabajaMas2026"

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


class Command(BaseCommand):
    help = "Carga empresas, jóvenes, ofertas y postulaciones de ejemplo (ficticias)."

    def add_arguments(self, parser):
        parser.add_argument("--borrar", action="store_true", help="Borra antes los datos de ejemplo existentes.")

    @transaction.atomic
    def handle(self, *args, **opts):
        random.seed(7)
        if opts["borrar"]:
            Oferta.objects.filter(es_ejemplo=True).delete()
            Usuario.objects.filter(username__endswith="@demo.trabajamas").delete()
            Usuario.objects.filter(email__endswith="@ejemplo.pe").delete()
            Usuario.objects.filter(whatsapp__startswith="951100").delete()
        if Oferta.objects.filter(es_ejemplo=True).exists():
            self.stdout.write(self.style.WARNING("Ya hay datos de ejemplo. Usa --borrar para recargarlos."))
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
                usuario=u, nombre=nombre, rubro=rubro, zona=zona, contacto_nombre=contacto, ruc=ruc,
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

        Reporte.objects.create(oferta=ofertas[17], motivo="vencida", detalle="Llamé y me dijeron que ya no buscan.")
        registrar(mod, "Cargó datos de ejemplo", "Sistema", f"{len(ofertas)} ofertas, {len(jovenes)} jóvenes")

        self.stdout.write(self.style.SUCCESS(
            f"Listo: {len(empresas)} empresas, {len(ofertas) + 2} ofertas, {len(jovenes)} jóvenes.\n"
            f"Cuentas de prueba (contraseña para todas: {CLAVE_DEMO}):\n"
            f"  Moderador:  moderador\n"
            f"  Empleador:  empresa1@demo.trabajamas  (Hostal Kantuta Andina)\n"
            f"  Joven:      luz@ejemplo.pe  o  951100201"
        ))
