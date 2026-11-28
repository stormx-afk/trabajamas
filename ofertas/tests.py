"""
Pruebas automáticas de Trabaja+. Cada clase corresponde a una historia de usuario (RF1–RF7).
Ejecutar:  python manage.py test
"""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from cuentas.models import Empresa, PerfilJoven, Usuario
from gestion.models import RegistroAuditoria
from ofertas.models import Oferta, Postulacion

CLAVE = "ClaveSegura2026"


def crear_joven(completo=True, **kw):
    u = Usuario.objects.create(rol="joven", whatsapp=kw.get("whatsapp", "987654321"), first_name="Ana", last_name="Pari")
    u.set_password(CLAVE)
    u.save()
    PerfilJoven.objects.create(usuario=u, nombres="Ana", apellidos="Pari", zona="centro" if completo else "",
                               formacion="Administración – UNA Puno" if completo else "",
                               habilidades="Excel, ventas" if completo else "")
    return u


def crear_empresa(verificada=True):
    u = Usuario.objects.create(rol="empleador", email="negocio@test.pe")
    u.set_password(CLAVE)
    u.save()
    return Empresa.objects.create(usuario=u, nombre="Negocio Test", rubro="ventas", zona="centro",
                                  contacto_nombre="Pedro", verificada=verificada)


def crear_oferta(empresa, **kw):
    datos = dict(empresa=empresa, titulo="Vendedor", rubro="ventas", zona="centro", jornada="completo",
                 descripcion="Atención al cliente", fecha_vencimiento=timezone.localdate() + timedelta(days=10),
                 estado="publicada")
    datos.update(kw)
    return Oferta.objects.create(**datos)


def crear_moderador():
    u = Usuario.objects.create(username="mod", rol="moderador", is_staff=True)
    u.set_password(CLAVE)
    u.save()
    return u


class RF1RegistroTest(TestCase):
    def test_registro_con_whatsapp_y_consentimiento(self):
        r = self.client.post(reverse("cuentas:registro"), {
            "rol": "joven", "nombres": "Luz", "apellidos": "Mamani", "whatsapp": "912345678",
            "password1": CLAVE, "password2": CLAVE, "acepto": "on",
        })
        self.assertRedirects(r, reverse("cuentas:perfil"))
        u = Usuario.objects.get(whatsapp="912345678")
        self.assertIsNotNone(u.acepto_tratamiento_datos)
        self.assertTrue(PerfilJoven.objects.filter(usuario=u).exists())

    def test_sin_consentimiento_no_se_crea(self):
        self.client.post(reverse("cuentas:registro"), {
            "rol": "joven", "nombres": "Luz", "apellidos": "Mamani", "email": "luz@test.pe",
            "password1": CLAVE, "password2": CLAVE,
        })
        self.assertFalse(Usuario.objects.filter(email="luz@test.pe").exists())

    def test_ingresar_con_whatsapp_o_correo(self):
        crear_joven(whatsapp="955555555")
        self.assertTrue(self.client.login(username="955555555", password=CLAVE))
        crear_empresa()
        self.assertTrue(self.client.login(username="negocio@test.pe", password=CLAVE))


class RF2PerfilYCVTest(TestCase):
    def test_cv_muestra_datos_del_perfil(self):
        j = crear_joven()
        self.client.force_login(j)
        r = self.client.get(reverse("cuentas:cv"))
        self.assertContains(r, "Administración – UNA Puno")
        self.assertContains(r, "Descargar en PDF")

    def test_empleador_no_ve_cv_de_quien_no_postulo(self):
        j = crear_joven()
        e = crear_empresa()
        self.client.force_login(e.usuario)
        r = self.client.get(reverse("cuentas:cv_de", args=[j.id]))
        self.assertRedirects(r, reverse("inicio"))

    def test_respeta_privacidad_del_whatsapp(self):
        j = crear_joven()
        j.perfil.mostrar_whatsapp = False
        j.perfil.save()
        e = crear_empresa()
        o = crear_oferta(e)
        Postulacion.objects.create(oferta=o, joven=j)
        self.client.force_login(e.usuario)
        r = self.client.get(reverse("cuentas:cv_de", args=[j.id]))
        self.assertNotContains(r, j.whatsapp)


class RF3BuscadorTest(TestCase):
    def setUp(self):
        e = crear_empresa()
        crear_oferta(e, titulo="Mozo", rubro="restaurantes", zona="bellavista")
        crear_oferta(e, titulo="Practicante contable", tipo_contrato="practica_pre", zona="centro")
        crear_oferta(e, titulo="Oferta vencida", fecha_vencimiento=timezone.localdate() - timedelta(days=1))
        crear_oferta(e, titulo="Oferta sin aprobar", estado="revision")

    def test_filtros_por_zona_rubro_y_tipo(self):
        r = self.client.get(reverse("ofertas:lista"), {"zona": "bellavista"})
        self.assertContains(r, "Mozo")
        self.assertNotContains(r, "Practicante contable")
        r = self.client.get(reverse("ofertas:lista"), {"tipo": "practica_pre"})
        self.assertContains(r, "Practicante contable")
        self.assertNotContains(r, "Mozo")

    def test_no_muestra_vencidas_ni_sin_aprobar(self):
        r = self.client.get(reverse("ofertas:lista"))
        self.assertNotContains(r, "Oferta vencida")
        self.assertNotContains(r, "Oferta sin aprobar")


class RF4PostulacionTest(TestCase):
    def test_postular_y_ver_estado(self):
        j = crear_joven()
        o = crear_oferta(crear_empresa())
        self.client.force_login(j)
        self.client.post(reverse("ofertas:postular", args=[o.pk]))
        p = Postulacion.objects.get(oferta=o, joven=j)
        self.assertEqual(p.estado, "enviada")
        self.assertEqual(p.historial.count(), 1)
        r = self.client.get(reverse("ofertas:mis_postulaciones"))
        self.assertContains(r, "Enviada")

    def test_no_se_puede_postular_dos_veces(self):
        j = crear_joven()
        o = crear_oferta(crear_empresa())
        self.client.force_login(j)
        self.client.post(reverse("ofertas:postular", args=[o.pk]))
        self.client.post(reverse("ofertas:postular", args=[o.pk]))
        self.assertEqual(Postulacion.objects.filter(oferta=o, joven=j).count(), 1)

    def test_perfil_incompleto_no_postula(self):
        j = crear_joven(completo=False)
        o = crear_oferta(crear_empresa())
        self.client.force_login(j)
        r = self.client.post(reverse("ofertas:postular", args=[o.pk]))
        self.assertRedirects(r, reverse("cuentas:perfil"))
        self.assertFalse(Postulacion.objects.exists())


class RF5PublicacionTest(TestCase):
    def datos(self, **kw):
        d = {"titulo": "Cajero", "rubro": "ventas", "zona": "centro", "tipo_contrato": "empleo", "jornada": "completo",
             "vacantes": 1, "descripcion": "Caja", "fecha_vencimiento": (timezone.localdate() + timedelta(days=15)).isoformat()}
        d.update(kw)
        return d

    def test_oferta_queda_en_revision(self):
        e = crear_empresa()
        self.client.force_login(e.usuario)
        self.client.post(reverse("ofertas:publicar"), self.datos())
        o = Oferta.objects.get(titulo="Cajero")
        self.assertEqual(o.estado, "revision")
        self.assertNotContains(self.client.get(reverse("ofertas:lista")), "Cajero")

    def test_moderador_aprueba(self):
        o = crear_oferta(crear_empresa(), estado="revision")
        self.client.force_login(crear_moderador())
        self.client.post(reverse("gestion:revisar_oferta", args=[o.pk]), {"accion": "aprobar"})
        o.refresh_from_db()
        self.assertEqual(o.estado, "publicada")
        self.assertTrue(RegistroAuditoria.objects.filter(accion="Aprobó oferta").exists())

    def test_rechaza_ofertas_que_cobran(self):
        e = crear_empresa()
        self.client.force_login(e.usuario)
        self.client.post(reverse("ofertas:publicar"), self.datos(requisitos="Depósito previo de S/ 50"))
        self.assertFalse(Oferta.objects.filter(titulo="Cajero").exists())

    def test_rechaza_requisitos_discriminatorios(self):
        e = crear_empresa()
        self.client.force_login(e.usuario)
        r = self.client.post(reverse("ofertas:publicar"), self.datos(requisitos="Buena presencia"))
        self.assertContains(r, "26772")
        self.assertFalse(Oferta.objects.filter(titulo="Cajero").exists())

    def test_joven_no_puede_publicar(self):
        self.client.force_login(crear_joven())
        self.client.post(reverse("ofertas:publicar"), self.datos())
        self.assertFalse(Oferta.objects.exists())


class RF6PostulantesTest(TestCase):
    def test_empleador_ve_y_cambia_estado(self):
        e = crear_empresa()
        o = crear_oferta(e)
        j = crear_joven()
        p = Postulacion.objects.create(oferta=o, joven=j)
        self.client.force_login(e.usuario)
        r = self.client.get(reverse("ofertas:postulantes", args=[o.pk]))
        self.assertContains(r, "Ana Pari")
        p.refresh_from_db()
        self.assertEqual(p.estado, "vista")
        self.client.post(reverse("ofertas:cambiar_estado", args=[p.pk]), {"estado": "entrevista"})
        p.refresh_from_db()
        self.assertEqual(p.estado, "entrevista")

    def test_empleador_no_ve_postulantes_de_otro(self):
        o = crear_oferta(crear_empresa())
        otro = Usuario.objects.create(rol="empleador", email="otro@test.pe")
        Empresa.objects.create(usuario=otro, nombre="Otro", rubro="ventas", zona="centro", contacto_nombre="X")
        self.client.force_login(otro)
        self.assertEqual(self.client.get(reverse("ofertas:postulantes", args=[o.pk])).status_code, 404)


class RF7ReportesTest(TestCase):
    def test_panel_de_indicadores_y_csv(self):
        crear_oferta(crear_empresa())
        self.client.force_login(crear_moderador())
        r = self.client.get(reverse("gestion:reportes"))
        self.assertContains(r, "Ofertas publicadas y vigentes")
        r = self.client.get(reverse("gestion:exportar_csv"))
        self.assertEqual(r["Content-Type"], "text/csv; charset=utf-8")

    def test_solo_moderadores(self):
        self.client.force_login(crear_joven())
        self.assertRedirects(self.client.get(reverse("gestion:reportes")), reverse("inicio"))


class PaginasCargan(TestCase):
    def test_datos_de_ejemplo_y_paginas(self):
        from django.core.management import call_command
        call_command("cargar_ejemplos", stdout=open("/dev/null", "w"))
        for nombre in ["inicio", "ofertas:lista", "cuentas:ingresar", "cuentas:registro"]:
            self.assertEqual(self.client.get(reverse(nombre)).status_code, 200, nombre)
        o = Oferta.objects.filter(estado="publicada").first()
        self.assertEqual(self.client.get(o.get_absolute_url()).status_code, 200)
        self.client.force_login(Usuario.objects.get(username="moderador"))
        for nombre in ["gestion:panel", "gestion:registrar_externa", "gestion:auditoria"]:
            self.assertEqual(self.client.get(reverse(nombre)).status_code, 200, nombre)
