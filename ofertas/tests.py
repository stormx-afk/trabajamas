"""
Pruebas automáticas de Trabaja+. Cada clase corresponde a una historia de usuario (RF1–RF7).
Ejecutar:  python manage.py test
"""
from datetime import timedelta

from django.test import TestCase, override_settings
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


DATOS_POSTULAR = {"correo": "ana@test.pe", "celular": "987654321", "disponibilidad": "completa"}


def crear_empresa(verificada=True):
    u = Usuario.objects.create(rol="empleador", email="negocio@test.pe")
    u.set_password(CLAVE)
    u.save()
    return Empresa.objects.create(usuario=u, nombre="Negocio Test", rubro="comercio", zona="centro",
                                  contacto_nombre="Pedro", verificada=verificada)


def crear_oferta(empresa, **kw):
    datos = dict(empresa=empresa, titulo="Vendedor", rubro="comercio", distrito_id="210101", jornada="diurna",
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
        self.assertRedirects(r, reverse("portada"))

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
        self.client.force_login(crear_joven(whatsapp="900000001"))
        e = crear_empresa()
        o = crear_oferta(e, titulo="Mozo", rubro="gastronomia", distrito_id="211101", jornada="nocturna")  # Juliaca
        o.tipos_empleo.add("medio_tiempo")
        o = crear_oferta(e, titulo="Practicante contable", tipo_contrato="practica_pre", rubro="administracion")
        o.tipos_empleo.add("tiempo_completo")
        crear_oferta(e, titulo="Enfermera Arequipa", rubro="salud", distrito_id="040101", jornada="flexible")
        crear_oferta(e, titulo="Oferta vencida", fecha_vencimiento=timezone.localdate() - timedelta(days=1))
        crear_oferta(e, titulo="Oferta sin aprobar", estado="revision")

    def buscar(self, **filtros):
        return self.client.get(reverse("ofertas:lista"), filtros)

    def test_filtro_por_region_provincia_y_distrito(self):
        r = self.buscar(departamento="21")
        self.assertContains(r, "Mozo"); self.assertContains(r, "Practicante contable"); self.assertNotContains(r, "Enfermera Arequipa")
        r = self.buscar(departamento="21", provincia="2111")
        self.assertContains(r, "Mozo"); self.assertNotContains(r, "Practicante contable")
        r = self.buscar(departamento="21", provincia="2101", distrito="210101")
        self.assertContains(r, "Practicante contable"); self.assertNotContains(r, "Mozo")
        r = self.buscar(departamento="04")
        self.assertContains(r, "Enfermera Arequipa"); self.assertNotContains(r, "Mozo")

    def test_provincia_de_otra_region_se_ignora(self):
        r = self.buscar(departamento="04", provincia="2111")
        self.assertContains(r, "Enfermera Arequipa")

    def test_filtros_por_rubro_tipo_jornada_y_modalidad(self):
        self.assertNotContains(self.buscar(rubro="salud"), "Mozo")
        r = self.buscar(tipo_empleo="medio_tiempo")
        self.assertContains(r, "Mozo"); self.assertNotContains(r, "Practicante contable")
        r = self.buscar(jornada="nocturna")
        self.assertContains(r, "Mozo"); self.assertNotContains(r, "Enfermera Arequipa")
        r = self.buscar(tipo="practica_pre")
        self.assertContains(r, "Practicante contable"); self.assertNotContains(r, "Mozo")

    def test_filtros_combinados_y_mensaje_sin_resultados(self):
        r = self.buscar(departamento="21", rubro="gastronomia", jornada="nocturna", tipo_empleo="medio_tiempo")
        self.assertContains(r, "Mozo"); self.assertContains(r, "1 oferta encontrada")
        r = self.buscar(departamento="21", rubro="salud")
        self.assertContains(r, "No hay ofertas que coincidan")

    def test_actualizacion_automatica_devuelve_solo_resultados(self):
        r = self.client.get(reverse("ofertas:lista"), {"rubro": "salud"}, HTTP_X_REQUESTED_WITH="fetch")
        self.assertContains(r, "Enfermera Arequipa")
        self.assertNotContains(r, "<html")

    def test_no_muestra_vencidas_ni_sin_aprobar(self):
        r = self.buscar()
        self.assertNotContains(r, "Oferta vencida")
        self.assertNotContains(r, "Oferta sin aprobar")


class UbigeoTest(TestCase):
    def test_base_completa_del_peru(self):
        from ofertas.models import Departamento, Distrito, Provincia
        self.assertEqual(Departamento.objects.count(), 25)  # 24 departamentos + Callao
        self.assertTrue(Departamento.objects.filter(pk="07").exists())
        self.assertEqual(Provincia.objects.count(), 196)
        self.assertGreaterEqual(Distrito.objects.count(), 1890)
        self.assertEqual(Provincia.objects.filter(departamento_id="21").count(), 13)  # Puno

    def test_listas_encadenadas(self):
        r = self.client.get(reverse("ofertas:ubigeo", args=["provincias"]), {"padre": "21"}).json()
        nombres = [n for _, n in r["opciones"]]
        self.assertIn("San Roman", nombres)
        self.assertEqual(len(nombres), 13)
        r = self.client.get(reverse("ofertas:ubigeo", args=["distritos"]), {"padre": "2111"}).json()
        self.assertIn(["211101", "Juliaca"], r["opciones"])
        r = self.client.get(reverse("ofertas:ubigeo", args=["distritos"]), {"padre": "xx"}).json()
        self.assertEqual(r["opciones"], [])


class RF4PostulacionTest(TestCase):
    def test_postular_y_ver_estado(self):
        j = crear_joven()
        o = crear_oferta(crear_empresa())
        self.client.force_login(j)
        self.client.post(reverse("ofertas:postular", args=[o.pk]), DATOS_POSTULAR)
        p = Postulacion.objects.get(oferta=o, joven=j)
        self.assertEqual(p.estado, "enviada")
        self.assertEqual(p.historial.count(), 1)
        r = self.client.get(reverse("ofertas:mis_postulaciones"))
        self.assertContains(r, "Enviada")

    def test_no_se_puede_postular_dos_veces(self):
        j = crear_joven()
        o = crear_oferta(crear_empresa())
        self.client.force_login(j)
        self.client.post(reverse("ofertas:postular", args=[o.pk]), DATOS_POSTULAR)
        self.client.post(reverse("ofertas:postular", args=[o.pk]), DATOS_POSTULAR)
        self.assertEqual(Postulacion.objects.filter(oferta=o, joven=j).count(), 1)

    def test_sin_datos_basicos_no_postula(self):
        j = crear_joven(completo=False)
        o = crear_oferta(crear_empresa())
        self.client.force_login(j)
        r = self.client.post(reverse("ofertas:postular", args=[o.pk]), {"celular": "987654321"})
        self.assertEqual(r.status_code, 400)
        self.assertContains(r, "Correo para recibir la respuesta", status_code=400)
        self.assertFalse(Postulacion.objects.exists())


@override_settings(MODO_DEMO=False)
class RF5PublicacionTest(TestCase):
    def datos(self, **kw):
        d = {"titulo": "Cajero", "rubro": "comercio", "departamento": "21", "provincia": "2111", "distrito": "211101",
             "tipo_contrato": "empleo", "tipos_empleo": ["tiempo_completo", "permanente"], "jornada": "diurna",
             "vacantes": 1, "descripcion": "Caja", "fecha_vencimiento": (timezone.localdate() + timedelta(days=15)).isoformat()}
        d.update(kw)
        return d

    def test_oferta_queda_en_revision(self):
        e = crear_empresa()
        self.client.force_login(e.usuario)
        self.client.post(reverse("ofertas:publicar"), self.datos())
        o = Oferta.objects.get(titulo="Cajero")
        self.assertEqual(o.estado, "revision")
        self.assertEqual(o.distrito_id, "211101")
        self.assertEqual(set(o.tipos_empleo.values_list("codigo", flat=True)), {"tiempo_completo", "permanente"})
        self.client.force_login(crear_joven())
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
        self.assertContains(r, "Ana Par****")
        self.assertNotContains(r, "Ana Pari<")
        p.refresh_from_db()
        self.assertEqual(p.estado, "vista")
        self.client.post(reverse("ofertas:cambiar_estado", args=[p.pk]), {"estado": "entrevista"})
        p.refresh_from_db()
        self.assertEqual(p.estado, "entrevista")

    def test_empleador_no_ve_postulantes_de_otro(self):
        o = crear_oferta(crear_empresa())
        otro = Usuario.objects.create(rol="empleador", email="otro@test.pe")
        Empresa.objects.create(usuario=otro, nombre="Otro", rubro="comercio", zona="centro", contacto_nombre="X")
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
        self.assertRedirects(self.client.get(reverse("gestion:reportes")), reverse("portada"))


class PaginasCargan(TestCase):
    def test_datos_de_ejemplo_y_paginas(self):
        from django.core.management import call_command
        call_command("cargar_ejemplos", stdout=open("/dev/null", "w"))
        for nombre in ["portada", "cuentas:ingreso_dni", "cuentas:ingresar", "cuentas:registro"]:
            self.assertEqual(self.client.get(reverse(nombre)).status_code, 200, nombre)
        self.client.force_login(Usuario.objects.filter(rol="joven").first())
        self.assertEqual(self.client.get(reverse("ofertas:lista")).status_code, 200)
        o = Oferta.objects.filter(estado="publicada").first()
        self.assertEqual(self.client.get(o.get_absolute_url()).status_code, 200)
        self.client.force_login(Usuario.objects.get(username="moderador"))
        for nombre in ["gestion:panel", "gestion:registrar_externa", "gestion:auditoria"]:
            self.assertEqual(self.client.get(reverse(nombre)).status_code, 200, nombre)


from unittest import mock  # noqa: E402

from cuentas import identidad  # noqa: E402

PERSONA = identidad.PersonaReniec(dni="71234567", nombres="ROSA MARIA", apellido_paterno="CCAMA", apellido_materno="QUISPE")
EMPRESA_SUNAT = identidad.ContribuyenteSunat(
    ruc="20512345678", razon_social="HOTEL TEST S.A.C.", estado="ACTIVO", condicion="HABIDO",
    direccion="JR. LIMA 123", ubigeo="210101", departamento="PUNO", provincia="PUNO", distrito="PUNO")


class PortadaYAccesosTest(TestCase):
    """Portada; ingreso del postulante solo con DNI (RENIEC); registro del empleador con RUC (SUNAT) o DNI (RENIEC).
    En las pruebas la consulta externa se reemplaza (mock) para no depender de internet."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_portada_es_la_pantalla_inicial(self):
        r = self.client.get("/")
        self.assertContains(r, "Ingreso con DNI")
        self.assertContains(r, "Ingreso con cuenta")
        self.assertContains(r, reverse("cuentas:ingreso_dni"))
        self.assertContains(r, reverse("cuentas:ingresar_empleador"))

    @mock.patch("cuentas.identidad.consultar_dni", side_effect=identidad.NoEncontrado())
    def test_dni_invalido_no_entra(self, _consulta):
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "99999999"})
        self.assertContains(r, "no figura en RENIEC")
        self.assertNotContains(r, "Reintentar")
        self.assertFalse(Usuario.objects.filter(documento="99999999").exists())
        self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(IDENTIDAD_PROVEEDOR="")
    def test_sin_servicio_configurado_no_se_crean_cuentas(self):
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "71234567"})
        self.assertContains(r, "no está activada")
        self.assertFalse(Usuario.objects.filter(documento="71234567").exists())

    @override_settings(IDENTIDAD_MAX_CONSULTAS_POR_HORA=3)
    @mock.patch("cuentas.identidad.consultar_dni", side_effect=identidad.NoEncontrado())
    def test_limite_de_consultas(self, _consulta):
        for n in range(3):
            self.client.post(reverse("cuentas:ingreso_dni"), {"dni": f"7000000{n}"})
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "70000009"})
        self.assertContains(r, "demasiadas consultas")

    def cuenta(self, **kw):
        d = {"rubro": "gastronomia", "contacto_nombre": "Pedro Mamani", "whatsapp": "999888777", "email": "pedro@hotel.pe",
             "usuario": "hotel.test",
             "password1": CLAVE, "password2": CLAVE, "acepto": "on"}
        d.update(kw)
        return d

    @mock.patch("cuentas.identidad.consultar_ruc", return_value=EMPRESA_SUNAT)
    def test_empresa_se_registra_con_ruc_validado_en_sunat(self, _consulta):
        r = self.client.post(reverse("cuentas:registro_empleador"), {"documento": "20512345678"})
        self.assertContains(r, "HOTEL TEST S.A.C."); self.assertContains(r, "ACTIVO")
        self.assertNotContains(r, EMPRESA_SUNAT.direccion or "zzz-sin-direccion")
        r = self.client.post(reverse("cuentas:registro_empleador_cuenta"), self.cuenta())
        self.assertRedirects(r, reverse("ofertas:panel_empleador"))
        e = Empresa.objects.get(ruc="20512345678")
        self.assertEqual((e.razon_social, e.nombre, e.distrito_id), ("HOTEL TEST S.A.C.", "HOTEL TEST S.A.C.", "210101"))
        self.assertIsNotNone(e.validada_en)
        self.client.logout()
        r = self.client.post(reverse("cuentas:ingresar_empleador"), {"username": "20512345678", "password": CLAVE})
        self.assertRedirects(r, reverse("ofertas:panel_empleador"))

    @mock.patch("cuentas.identidad.consultar_ruc")
    def test_ruc_no_activo_se_rechaza(self, consulta):
        consulta.return_value = identidad.ContribuyenteSunat(**{**EMPRESA_SUNAT.__dict__, "estado": "BAJA DE OFICIO"})
        r = self.client.post(reverse("cuentas:registro_empleador"), {"tipo_persona": "empresa", "documento": "20512345678"})
        self.assertContains(r, "No encontramos ese RUC activo")

    @mock.patch("cuentas.identidad.consultar_dni", return_value=identidad.PersonaReniec(
        dni="41234567", nombres="JUANA", apellido_paterno="PARI", apellido_materno="LOPE"))
    def test_persona_natural_con_dni_validado_en_reniec(self, _consulta):
        self.client.post(reverse("cuentas:registro_empleador"), {"tipo_persona": "natural", "documento": "41234567"})
        r = self.client.get(reverse("cuentas:registro_empleador_cuenta"))
        self.assertNotContains(r, "Persona de contacto")  # el contacto es el titular
        self.client.post(reverse("cuentas:registro_empleador_cuenta"), self.cuenta(nombre="Bodega Doña Juana"))
        e = Empresa.objects.get(usuario__documento="41234567")
        self.assertEqual((e.tipo_persona, e.nombre, e.razon_social, e.contacto_nombre),
                         ("natural", "Bodega Doña Juana", "JUANA PARI LOPE", "JUANA PARI LOPE"))

    def test_paso_2_sin_validar_documento_no_se_puede(self):
        r = self.client.post(reverse("cuentas:registro_empleador_cuenta"), self.cuenta())
        self.assertRedirects(r, reverse("cuentas:registro_empleador"))
        self.assertFalse(Empresa.objects.exists())

    def test_documento_debe_coincidir_con_el_tipo(self):
        r = self.client.post(reverse("cuentas:registro_empleador"), {"documento": "4123456"})
        self.assertContains(r, "11 dígitos")

    def test_postulante_no_entra_por_acceso_de_empleador(self):
        crear_joven(whatsapp="955555555")
        r = self.client.post(reverse("cuentas:ingresar_empleador"), {"username": "955555555", "password": CLAVE})
        self.assertContains(r, "Esta entrada es para empleadores")

    def test_token_nunca_llega_al_navegador(self):
        with self.settings(DECOLECTA_TOKEN="token-secreto-123", IDENTIDAD_PROVEEDOR="decolecta"):
            for url in ["/", reverse("cuentas:ingreso_dni"), reverse("cuentas:registro_empleador"), reverse("terminos")]:
                self.assertNotContains(self.client.get(url), "token-secreto-123")

    @mock.patch.dict("os.environ", {"CLAVE_DEMO": "ClaveDePrueba-2026"})
    def test_datos_de_ejemplo_permiten_ingresar_con_dni_y_ruc(self):
        from django.core.management import call_command
        call_command("cargar_ejemplos", stdout=open("/dev/null", "w"))
        self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "70000001"})
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"accion": "ingresar", "dni": "70000001"})
        self.assertRedirects(r, reverse("inicio"))
        self.client.logout()
        r = self.client.post(reverse("cuentas:ingresar_empleador"),
                             {"username": "20600000011", "password": "ClaveDePrueba-2026"})
        self.assertRedirects(r, reverse("ofertas:panel_empleador"))


class ProveedorDecolectaTest(TestCase):
    """Comprueba cómo se leen las respuestas documentadas de api.decolecta.com (sin conectarse)."""

    def respuesta(self, datos):
        import io
        import json as _json
        r = mock.MagicMock()
        r.__enter__.return_value = io.BytesIO(_json.dumps(datos).encode())
        return r

    def test_lee_dni(self):
        with mock.patch("urllib.request.urlopen", return_value=self.respuesta(
                {"first_name": "ROSA", "first_last_name": "CCAMA", "second_last_name": "QUISPE",
                 "full_name": "CCAMA QUISPE ROSA", "document_number": "71234567"})) as abrir:
            p = identidad.Decolecta("tok").dni("71234567")
        self.assertEqual((p.nombres, p.apellidos), ("ROSA", "CCAMA QUISPE"))
        peticion = abrir.call_args[0][0]
        self.assertIn("/v1/reniec/dni?numero=71234567", peticion.full_url)
        self.assertEqual(peticion.get_header("Authorization"), "Bearer tok")

    def test_lee_ruc(self):
        with mock.patch("urllib.request.urlopen", return_value=self.respuesta(
                {"razon_social": "HOTEL TEST S.A.C.", "estado": "ACTIVO", "condicion": "HABIDO",
                 "direccion": "JR. LIMA 123", "ubigeo": "210101", "departamento": "PUNO", "provincia": "PUNO",
                 "distrito": "PUNO"})):
            c = identidad.Decolecta("tok").ruc("20512345678")
        self.assertTrue(c.activo and c.habido)
        self.assertEqual(c.ubigeo, "210101")

    def test_errores(self):
        import urllib.error
        for codigo, error in [(404, identidad.NoEncontrado), (400, identidad.NoEncontrado),
                              (401, identidad.ServicioNoDisponible), (429, identidad.ServicioNoDisponible)]:
            with mock.patch("urllib.request.urlopen", side_effect=urllib.error.HTTPError("u", codigo, "x", {}, None)):
                with self.assertRaises(error):
                    identidad.Decolecta("tok").dni("71234567")
        with self.assertRaises(identidad.ServicioNoConfigurado):
            identidad.Decolecta("")


class AlcanceNacionalTest(TestCase):
    def test_portada_habla_del_peru(self):
        r = self.client.get("/")
        self.assertContains(r, "Tu talento tiene")
        self.assertContains(r, "todo el Perú")
        self.assertNotContains(r, "plataforma de empleo de Puno")

    def test_menu_inicio_va_a_portada_y_ofertas_solo_con_sesion(self):
        r = self.client.get(reverse("terminos"))
        self.assertContains(r, f'<a href="{reverse("portada")}">Inicio</a>', html=True)
        self.assertNotContains(r, f'<a href="{reverse("ofertas:lista")}">Ofertas</a>', html=True)
        self.client.force_login(crear_joven())
        r = self.client.get("/")
        self.assertContains(r, f'<a href="{reverse("ofertas:lista")}">Buscar empleos</a>', html=True)

    def test_formulario_de_oferta_sin_region_por_defecto_y_con_todo_el_peru(self):
        e = crear_empresa()
        self.client.force_login(e.usuario)
        r = self.client.get(reverse("ofertas:publicar"))
        f = r.context["form"]
        self.assertEqual(f.initial.get("departamento"), "")
        self.assertEqual(len(f.fields["departamento"].choices), 26)  # 25 regiones + opción vacía
        self.assertNotIn("zona", f.fields)
        self.assertIn("referencia", f.fields)
        datos = {"titulo": "Cocinero", "rubro": "gastronomia", "departamento": "08", "provincia": "0801",
                 "distrito": "080101", "referencia": "Calle Plateros 300", "tipo_contrato": "empleo",
                 "tipos_empleo": ["tiempo_completo"], "jornada": "diurna", "vacantes": 1, "descripcion": "Cocina",
                 "fecha_vencimiento": (timezone.localdate() + timedelta(days=10)).isoformat()}
        self.client.post(reverse("ofertas:publicar"), datos)
        o = Oferta.objects.get(titulo="Cocinero")
        self.assertEqual((o.distrito_id, o.referencia), ("080101", "Calle Plateros 300"))
        self.assertEqual(o.lugar, "Cusco – Cusco")

    def test_distrito_de_otra_provincia_no_se_acepta(self):
        e = crear_empresa()
        self.client.force_login(e.usuario)
        r = self.client.post(reverse("ofertas:publicar"), {
            "titulo": "X", "rubro": "otros", "departamento": "08", "provincia": "0801", "distrito": "210101",
            "tipo_contrato": "empleo", "tipos_empleo": ["temporal"], "jornada": "diurna", "vacantes": 1,
            "descripcion": "x", "fecha_vencimiento": (timezone.localdate() + timedelta(days=5)).isoformat()})
        self.assertFalse(Oferta.objects.filter(titulo="X").exists())
        self.assertIn("distrito", r.context["form"].errors)

    def test_origen_de_oferta_externa(self):
        mod = crear_moderador()
        self.client.force_login(mod)
        base = {"nombre_empleador": "Restaurante El Sol", "titulo": "Mozo", "rubro": "gastronomia",
                "departamento": "15", "provincia": "1501", "distrito": "150101", "tipo_contrato": "empleo",
                "tipos_empleo": ["medio_tiempo"], "jornada": "tarde", "vacantes": 1, "descripcion": "Atención",
                "fecha_vencimiento": (timezone.localdate() + timedelta(days=10)).isoformat()}
        r = self.client.post(reverse("gestion:registrar_externa"), {**base, "fuente": "computrabajo"})
        self.assertContains(r, "pega el enlace")
        r = self.client.post(reverse("gestion:registrar_externa"), {**base, "fuente": "facebook"})
        self.assertContains(r, "nombre del grupo")
        self.client.post(reverse("gestion:registrar_externa"), {
            **base, "fuente": "facebook", "fuente_detalle": "Grupo Empleos Lima Centro",
            "fecha_publicacion_original": (timezone.localdate() - timedelta(days=2)).isoformat()})
        o = Oferta.objects.get(titulo="Mozo")
        r = self.client.get(o.get_absolute_url())
        self.assertContains(r, "Origen de la oferta")
        self.assertContains(r, "Grupo Empleos Lima Centro")
        self.assertContains(r, "por un moderador")

    def test_perfil_con_distrito_de_cualquier_region(self):
        j = crear_joven(completo=False)
        self.client.force_login(j)
        self.client.post(reverse("cuentas:perfil"), {
            "nombres": "Ana", "apellidos": "Pari", "departamento": "13", "provincia": "1301", "distrito": "130101",
            "formacion": "Contabilidad", "habilidades": "Excel", "mostrar_whatsapp": "on"})
        j.perfil.refresh_from_db()
        self.assertEqual(j.perfil.distrito_id, "130101")
        self.assertTrue(j.perfil.completo)
        self.assertIn("Trujillo", j.perfil.lugar)


class DisenoYPaginasTest(TestCase):
    def test_terminos_y_enlace_en_consentimiento(self):
        self.assertContains(self.client.get(reverse("terminos")), "Cómo reconocer una oferta falsa")
        self.assertContains(self.client.get(reverse("cuentas:registro")), "/terminos-y-privacidad/")

    def test_pagina_404_propia(self):
        r = self.client.get("/no-existe/")
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "No encontramos esta página", status_code=404)

    def test_ordenar_por_vencimiento(self):
        self.client.force_login(crear_joven())
        e = crear_empresa()
        crear_oferta(e, titulo="Vence lejos", fecha_vencimiento=timezone.localdate() + timedelta(days=40))
        crear_oferta(e, titulo="Vence cerca", fecha_vencimiento=timezone.localdate() + timedelta(days=2))
        r = self.client.get(reverse("ofertas:lista"), {"orden": "vence"})
        html = r.content.decode()
        self.assertLess(html.index("Vence cerca"), html.index("Vence lejos"))

    def test_portada_simple_con_foto(self):
        crear_oferta(crear_empresa(), titulo="Oferta reciente")
        r = self.client.get("/")
        self.assertContains(r, "img/portada.jpg")
        self.assertContains(r, "Ingreso con DNI")
        for texto in ["Explora por rubro", "Oferta reciente", "ofertas vigentes", "¿Cómo funciona?"]:
            self.assertNotContains(r, texto)



class MejorasV5Test(TestCase):
    """Recuperar contraseña, avisos, retirar postulación, edición del moderador y encuesta."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.empresa = crear_empresa()
        self.oferta = crear_oferta(self.empresa)
        self.joven = crear_joven()

    # --- Recuperar contraseña ---
    @override_settings(BREVO_API_KEY="k", CORREO_REMITENTE="no-responder@trabajamas.pe",
                       EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_recuperar_contrasena_por_correo(self):
        from django.core import mail
        self.empresa.usuario.documento = "20512345678"
        self.empresa.usuario.save()
        r = self.client.post(reverse("cuentas:recuperar"), {"dato": "20512345678"})
        self.assertContains(r, "n******@test.pe")
        self.assertEqual(len(mail.outbox), 1)
        enlace = [l for l in mail.outbox[0].body.split() if "/restablecer/" in l][0]
        ruta = enlace.split("testserver")[1]
        r = self.client.get(ruta, follow=True)
        r = self.client.post(r.redirect_chain[-1][0], {"new_password1": "OtraClave#2026", "new_password2": "OtraClave#2026"})
        self.assertRedirects(r, reverse("cuentas:restablecida"))
        self.assertTrue(self.client.login(username="20512345678", password="OtraClave#2026"))

    def test_sin_correo_activo_indica_pedir_clave_temporal(self):
        r = self.client.post(reverse("cuentas:recuperar"), {"dato": "negocio@test.pe"})
        self.assertContains(r, "contraseña temporal")

    def test_moderador_genera_clave_temporal(self):
        self.client.force_login(crear_moderador())
        r = self.client.post(reverse("gestion:clave_temporal", args=[self.empresa.usuario_id]), follow=True)
        clave = [m.message for m in r.context["messages"]][0].split(": ")[1].split(" ")[0]
        self.assertTrue(Usuario.objects.get(pk=self.empresa.usuario_id).check_password(clave))

    # --- Avisos ---
    def test_avisos_por_postulacion_y_cambio_de_estado(self):
        from gestion.models import Notificacion
        self.client.force_login(self.joven)
        self.client.post(reverse("ofertas:postular", args=[self.oferta.pk]), DATOS_POSTULAR)
        self.assertTrue(Notificacion.objects.filter(usuario=self.empresa.usuario, texto__contains="Nuevo postulante").exists())
        p = Postulacion.objects.get(joven=self.joven)
        self.client.force_login(self.empresa.usuario)
        self.client.post(reverse("ofertas:cambiar_estado", args=[p.pk]), {"estado": "entrevista"})
        aviso = Notificacion.objects.filter(usuario=self.joven, texto__contains="entrevista").first()
        self.assertIsNotNone(aviso)
        self.client.force_login(self.joven)
        self.assertContains(self.client.get("/"), "contador-avisos")
        self.assertContains(self.client.get(reverse("avisos")), "te citó a entrevista")
        aviso.refresh_from_db()
        self.assertTrue(aviso.leida)

    def test_aviso_al_empleador_cuando_aprueban_su_oferta(self):
        from gestion.models import Notificacion
        o = crear_oferta(self.empresa, titulo="Nueva", estado="revision")
        self.client.force_login(crear_moderador())
        self.client.post(reverse("gestion:revisar_oferta", args=[o.pk]), {"accion": "aprobar"})
        self.assertTrue(Notificacion.objects.filter(usuario=self.empresa.usuario, texto__contains="fue aprobada").exists())

    # --- Retirar postulación ---
    def test_retirar_y_volver_a_postular(self):
        self.client.force_login(self.joven)
        self.client.post(reverse("ofertas:postular", args=[self.oferta.pk]), DATOS_POSTULAR)
        p = Postulacion.objects.get(joven=self.joven)
        self.client.post(reverse("ofertas:retirar", args=[p.pk]))
        p.refresh_from_db()
        self.assertEqual(p.estado, "retirada")
        self.client.post(reverse("ofertas:postular", args=[self.oferta.pk]), DATOS_POSTULAR)
        p.refresh_from_db()
        self.assertEqual(p.estado, "enviada")
        self.assertEqual(Postulacion.objects.filter(joven=self.joven).count(), 1)

    def test_no_se_retira_si_ya_termino_ni_la_de_otro(self):
        p = Postulacion.objects.create(oferta=self.oferta, joven=self.joven, estado="seleccionada")
        self.client.force_login(self.joven)
        self.client.post(reverse("ofertas:retirar", args=[p.pk]))
        p.refresh_from_db()
        self.assertEqual(p.estado, "seleccionada")
        otro = crear_joven(whatsapp="911111111")
        self.client.force_login(otro)
        self.assertEqual(self.client.post(reverse("ofertas:retirar", args=[p.pk])).status_code, 404)

    # --- Moderador edita ofertas ---
    def test_moderador_edita_oferta_sin_cambiar_estado(self):
        self.client.force_login(crear_moderador())
        self.assertContains(self.client.get(reverse("gestion:ofertas")), "Vendedor")
        datos = {"titulo": "Vendedor de mostrador", "rubro": "comercio", "departamento": "21", "provincia": "2101",
                 "distrito": "210101", "tipo_contrato": "empleo", "tipos_empleo": ["tiempo_completo"],
                 "jornada": "diurna", "vacantes": 2, "descripcion": "Atención", "referencia": "",
                 "fecha_vencimiento": (timezone.localdate() + timedelta(days=10)).isoformat()}
        r = self.client.post(reverse("gestion:editar_oferta", args=[self.oferta.pk]), datos)
        self.assertRedirects(r, self.oferta.get_absolute_url())
        self.oferta.refresh_from_db()
        self.assertEqual((self.oferta.titulo, self.oferta.vacantes, self.oferta.estado),
                         ("Vendedor de mostrador", 2, "publicada"))

    def test_solo_moderador_edita(self):
        self.client.force_login(self.empresa.usuario)
        r = self.client.get(reverse("gestion:editar_oferta", args=[self.oferta.pk]))
        self.assertRedirects(r, reverse("portada"))

    # --- Encuesta ---
    def test_encuesta_y_indicador_11(self):
        self.client.force_login(self.joven)
        r = self.client.post(reverse("encuesta"), {"satisfaccion": 5, "facilidad": 4, "recomendaria": "si",
                                                   "comentario": "Muy útil"})
        self.assertEqual(r.status_code, 302)
        self.assertContains(self.client.get(reverse("encuesta")), "Ya respondiste")
        self.client.force_login(crear_moderador())
        r = self.client.get(reverse("gestion:reportes"))
        self.assertContains(r, "Indicador 11")
        self.assertContains(r, "100 %")
        self.assertContains(r, "Muy útil")

    def test_ofertas_simuladas_sin_whatsapp_inventado(self):
        from django.core.management import call_command
        call_command("cargar_ejemplos", stdout=open("/dev/null", "w"))
        self.assertFalse(Oferta.objects.filter(es_ejemplo=True).exclude(contacto_whatsapp="").exists())
        o = Oferta.objects.filter(es_ejemplo=True, estado="publicada").first()
        self.client.force_login(self.joven)
        self.assertNotContains(self.client.get(o.get_absolute_url()), "wa.me")
        with self.settings(WHATSAPP_DEMO="987654321"):
            self.assertContains(self.client.get(o.get_absolute_url()), "wa.me/51987654321")



@override_settings(MODO_DEMO=False)
class ModeracionIATest(TestCase):
    """La IA aprueba, manda a revisión o rechaza; sin IA nada se aprueba solo. (La API se simula con mock.)"""

    def setUp(self):
        self.empresa = crear_empresa()
        self.client.force_login(self.empresa.usuario)

    def publicar(self, **kw):
        d = {"titulo": "Cajero", "rubro": "comercio", "departamento": "15", "provincia": "1501", "distrito": "150101",
             "tipo_contrato": "empleo", "tipos_empleo": ["tiempo_completo"], "jornada": "diurna", "vacantes": 1,
             "descripcion": "Atención de caja y cobranza en tienda", "sueldo": "S/ 1,300 mensual",
             "fecha_vencimiento": (timezone.localdate() + timedelta(days=15)).isoformat()}
        d.update(kw)
        self.client.post(reverse("ofertas:publicar"), d)
        return Oferta.objects.get(titulo=d["titulo"])

    @override_settings(ANTHROPIC_API_KEY="")
    def test_sin_ia_queda_pendiente(self):
        o = self.publicar()
        self.assertEqual(o.estado, "revision")
        self.assertEqual(o.ia_decision, "revisar")

    @override_settings(ANTHROPIC_API_KEY="k")
    @mock.patch("ofertas.moderacion_ia.consultar_ia")
    def test_ia_aprueba_y_aparece_para_postulantes(self, ia):
        from ofertas.moderacion_ia import Resultado
        ia.return_value = Resultado("aprobar", [], 5)
        o = self.publicar()
        self.assertEqual(o.estado, "publicada")
        joven = crear_joven()
        self.client.force_login(joven)
        self.assertContains(self.client.get(reverse("ofertas:lista")), "Cajero")

    @override_settings(ANTHROPIC_API_KEY="k")
    @mock.patch("ofertas.moderacion_ia.consultar_ia")
    def test_ia_rechaza_y_el_empleador_ve_el_motivo(self, ia):
        from ofertas.moderacion_ia import Resultado
        ia.return_value = Resultado("rechazar", ["Contenido inapropiado"], 95)
        o = self.publicar(titulo="Oferta mala")
        self.assertEqual((o.estado, o.motivo_rechazo), ("rechazada", "Contenido inapropiado"))
        self.assertContains(self.client.get(reverse("ofertas:panel_empleador")), "Contenido inapropiado")

    @override_settings(ANTHROPIC_API_KEY="k")
    @mock.patch("ofertas.moderacion_ia.consultar_ia")
    def test_ia_duda_va_a_moderador_y_se_le_avisa(self, ia):
        from gestion.models import Notificacion
        from ofertas.moderacion_ia import Resultado
        mod = crear_moderador()
        ia.return_value = Resultado("revisar", ["Falta indicar el lugar exacto"], 40)
        o = self.publicar(titulo="Oferta dudosa")
        self.assertEqual(o.estado, "revision")
        self.assertTrue(Notificacion.objects.filter(usuario=mod, texto__contains="Oferta dudosa").exists())
        self.client.force_login(mod)
        self.assertContains(self.client.get(reverse("gestion:panel")), "Falta indicar el lugar exacto")

    @override_settings(ANTHROPIC_API_KEY="k")
    @mock.patch("ofertas.moderacion_ia.consultar_ia")
    def test_senales_de_riesgo_impiden_aprobacion_automatica(self, ia):
        from ofertas.moderacion_ia import Resultado
        ia.return_value = Resultado("aprobar", [], 10)
        o = self.publicar(titulo="Trabajo fácil", descripcion="Gana dinero desde casa sin experiencia, solo envía tu número de tarjeta")
        self.assertEqual(o.estado, "revision")

    @override_settings(ANTHROPIC_API_KEY="k")
    def test_si_la_ia_falla_queda_pendiente(self):
        import urllib.error
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("sin red")):
            o = self.publicar(titulo="Sin conexión")
        self.assertEqual(o.estado, "revision")

    @override_settings(ANTHROPIC_API_KEY="k", IA_MODELO="claude-haiku-5-5")
    def test_lectura_de_la_respuesta_de_la_api(self):
        import io, json as _json
        from ofertas.moderacion_ia import consultar_ia
        o = crear_oferta(self.empresa)
        resp = mock.MagicMock()
        resp.__enter__.return_value = io.BytesIO(_json.dumps({"content": [{"type": "text", "text":
            '{"decision": "aprobar", "riesgo": 3, "motivos": []}'}]}).encode())
        with mock.patch("urllib.request.urlopen", return_value=resp) as abrir:
            r = consultar_ia(o)
        self.assertEqual(r.decision, "aprobar")
        peticion = abrir.call_args[0][0]
        self.assertEqual(peticion.full_url, "https://api.anthropic.com/v1/messages")
        self.assertEqual(peticion.get_header("X-api-key"), "k")
        self.assertEqual(_json.loads(peticion.data)["model"], "claude-haiku-5-5")


@override_settings(MODO_DEMO=False)
class AccesoYCercaniaTest(TestCase):
    def test_visitante_no_ve_ofertas_y_va_al_ingreso_con_dni(self):
        o = crear_oferta(crear_empresa())
        for url in [reverse("ofertas:lista"), o.get_absolute_url()]:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302)
            self.assertTrue(r["Location"].startswith(reverse("cuentas:ingreso_dni")))

    def test_empleador_sin_sesion_va_a_su_ingreso(self):
        r = self.client.get(reverse("ofertas:publicar"))
        self.assertTrue(r["Location"].startswith(reverse("cuentas:ingresar_empleador")))

    def test_ofertas_mas_cercanas_primero(self):
        e = crear_empresa()
        crear_oferta(e, titulo="En Lima", distrito_id="150101")
        crear_oferta(e, titulo="En Juliaca", distrito_id="211101")
        crear_oferta(e, titulo="En Puno", distrito_id="210101")
        j = crear_joven()
        j.perfil.distrito_id = "210101"
        j.perfil.save()
        self.client.force_login(j)
        html = self.client.get(reverse("ofertas:lista")).content.decode()
        self.assertLess(html.index("En Puno"), html.index("En Juliaca"))
        self.assertLess(html.index("En Juliaca"), html.index("En Lima"))
        self.assertIn("Cerca de ti", html)

    def test_detalle_muestra_datos_de_la_empresa(self):
        e = crear_empresa()
        e.razon_social, e.ruc, e.tipo_persona = "NEGOCIO TEST S.A.C.", "20512345678", "empresa"
        e.save()
        o = crear_oferta(e)
        self.client.force_login(crear_joven())
        r = self.client.get(o.get_absolute_url())
        self.assertContains(r, "Sobre el empleador")
        self.assertContains(r, "NEGOCIO TEST S.A.C.")

    @mock.patch.dict("os.environ", {"CLAVE_MODERADOR": "ClaveMod-2026"})
    def test_preparar_produccion_quita_datos_de_prueba(self):
        from django.core.management import call_command
        real = crear_oferta(crear_empresa(), titulo="Oferta real")
        call_command("cargar_ejemplos", stdout=open("/dev/null", "w"))
        call_command("preparar_produccion", stdout=open("/dev/null", "w"))
        self.assertFalse(Oferta.objects.filter(es_ejemplo=True).exists())
        self.assertFalse(Usuario.objects.filter(username__endswith="@demo.trabajamas").exists())
        self.assertTrue(Oferta.objects.filter(pk=real.pk).exists())
        self.assertTrue(Usuario.objects.get(username="moderador").check_password("ClaveMod-2026"))


# ---------------------------------------------------------------- v7
import io
import os as _os
from unittest import mock

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings

from cuentas.models import Documento
from ofertas.models import Opinion

CORREO_ACTIVO = dict(BREVO_API_KEY="x", CORREO_REMITENTE="avisos@trabajamas.pe",
                     EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")


def pdf_bytes(paginas=1, clave=None):
    from pypdf import PdfWriter
    w = PdfWriter()
    for _ in range(paginas):
        w.add_blank_page(width=595, height=842)
    if clave:
        w.encrypt(clave)
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


def archivo_pdf(nombre="cv.pdf", **kw):
    return SimpleUploadedFile(nombre, pdf_bytes(**kw), content_type="application/pdf")


class DocumentosPDFTest(TestCase):
    def setUp(self):
        self.j = crear_joven()
        self.client.force_login(self.j)

    def subir(self, archivo, tipo="cv"):
        return self.client.post(reverse("cuentas:subir_documento"), {"tipo": tipo, "archivo": archivo})

    def test_pdf_valido_se_guarda_y_se_abre(self):
        self.subir(archivo_pdf(paginas=2))
        d = Documento.objects.get(propietario=self.j)
        self.assertEqual(d.paginas, 2)
        r = self.client.get(reverse("cuentas:ver_documento", args=[d.pk]))
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertIn("inline", r["Content-Disposition"])
        self.assertTrue(r.content.startswith(b"%PDF-"))

    def test_rechaza_lo_que_no_es_pdf(self):
        self.subir(SimpleUploadedFile("cv.pdf", b"hola, no soy un pdf", content_type="application/pdf"))
        self.subir(SimpleUploadedFile("cv.docx", pdf_bytes(), content_type="application/pdf"))
        self.subir(SimpleUploadedFile("cv.pdf", b"%PDF-1.4 roto sin estructura", content_type="application/pdf"))
        self.assertFalse(Documento.objects.exists())

    def test_rechaza_pdf_con_contrasena(self):
        self.subir(archivo_pdf(clave="1234"))
        self.assertFalse(Documento.objects.exists())

    def test_rechaza_pdf_muy_grande(self):
        from cuentas import documentos
        with mock.patch.object(documentos, "TAMANO_MAXIMO", 100):
            self.subir(archivo_pdf())
        self.assertFalse(Documento.objects.exists())

    def test_documentos_privados(self):
        self.subir(archivo_pdf())
        d = Documento.objects.get()
        url = reverse("cuentas:ver_documento", args=[d.pk])
        otro = crear_joven(whatsapp="912345678")
        self.client.force_login(otro)
        self.assertEqual(self.client.get(url).status_code, 404)
        e = crear_empresa()  # empleador sin postulación de por medio
        self.client.force_login(e.usuario)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)


class FormularioSegunPuestoTest(TestCase):
    def setUp(self):
        self.empresa = crear_empresa()
        self.mesero = crear_oferta(self.empresa, titulo="Mesero", nivel="operativo")
        self.contador = crear_oferta(self.empresa, titulo="Contador", nivel="profesional", requiere_cv=True,
                                     requiere_titulo=True, requiere_experiencia=True)
        self.j = crear_joven(completo=False)
        self.client.force_login(self.j)

    def test_mesero_postula_solo_con_datos_basicos(self):
        r = self.client.get(self.mesero.get_absolute_url())
        self.assertContains(r, "no necesitas CV")
        self.assertContains(r, "Disponibilidad de horario")
        self.assertNotContains(r, 'name="cv"')
        self.assertNotContains(r, 'name="titulo"')
        self.client.post(reverse("ofertas:postular", args=[self.mesero.pk]), DATOS_POSTULAR)
        p = Postulacion.objects.get(oferta=self.mesero)
        self.assertEqual((p.correo, p.celular, p.disponibilidad), ("ana@test.pe", "987654321", "completa"))
        self.assertIsNone(p.cv)
        self.j.refresh_from_db()
        self.assertEqual(self.j.email, "ana@test.pe")

    def test_mesero_sin_disponibilidad_no_postula(self):
        r = self.client.post(reverse("ofertas:postular", args=[self.mesero.pk]),
                             {"correo": "ana@test.pe", "celular": "987654321"})
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Postulacion.objects.exists())

    def test_contador_exige_cv_titulo_y_experiencia(self):
        r = self.client.get(self.contador.get_absolute_url())
        self.assertContains(r, "CV actualizado (PDF)")
        self.assertContains(r, 'name="cv"')
        self.assertContains(r, 'enctype="multipart/form-data"')
        base = {"correo": "ana@test.pe", "celular": "987654321", "formacion": "Contabilidad – UNA Puno"}
        r = self.client.post(reverse("ofertas:postular", args=[self.contador.pk]), base)
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Postulacion.objects.exists())
        datos = dict(base, experiencia="Asistente contable – Estudio X (2024-2025)",
                     cv=archivo_pdf("cv.pdf"), titulo=archivo_pdf("titulo.pdf"))
        self.client.post(reverse("ofertas:postular", args=[self.contador.pk]), datos)
        p = Postulacion.objects.get(oferta=self.contador)
        self.assertEqual(p.cv.tipo, "cv")
        self.assertEqual(p.titulo.tipo, "titulo")
        # el empleador de esa oferta sí puede abrir el CV
        self.client.force_login(self.empresa.usuario)
        r = self.client.get(reverse("ofertas:postulantes", args=[self.contador.pk]))
        self.assertContains(r, reverse("cuentas:ver_documento", args=[p.cv.pk]))
        self.assertContains(r, self.j.documento or "—")
        self.assertEqual(self.client.get(reverse("cuentas:ver_documento", args=[p.cv.pk])).status_code, 200)

    def test_documento_guardado_no_se_vuelve_a_pedir(self):
        from cuentas.documentos import guardar_documento, validar_pdf
        archivo = archivo_pdf()
        validar_pdf(archivo)
        archivo.seek(0)
        self.client.post(reverse("cuentas:subir_documento"), {"tipo": "cv", "archivo": archivo_pdf()})
        self.client.post(reverse("cuentas:subir_documento"), {"tipo": "titulo", "archivo": archivo_pdf()})
        datos = {"correo": "ana@test.pe", "celular": "987654321", "formacion": "Contabilidad",
                 "experiencia": "Asistente contable"}
        self.client.post(reverse("ofertas:postular", args=[self.contador.pk]), datos)
        p = Postulacion.objects.get(oferta=self.contador)
        self.assertIsNotNone(p.cv)

    def test_empleador_marca_nivel_al_publicar(self):
        self.client.force_login(self.empresa.usuario)
        d = RF5PublicacionTest.datos(None, titulo="Asistente contable", nivel="profesional", requiere_cv="on")
        self.client.post(reverse("ofertas:publicar"), d)
        o = Oferta.objects.get(titulo="Asistente contable")
        self.assertTrue(o.es_profesional and o.requiere_cv and not o.requiere_titulo)
        d = RF5PublicacionTest.datos(None, titulo="Ayudante de cocina")
        self.client.post(reverse("ofertas:publicar"), d)
        self.assertEqual(Oferta.objects.get(titulo="Ayudante de cocina").nivel, "operativo")


@override_settings(**CORREO_ACTIVO)
class RespuestaEmpleadorTest(TestCase):
    def setUp(self):
        self.empresa = crear_empresa()
        self.oferta = crear_oferta(self.empresa, titulo="Mesero")
        self.j = crear_joven()
        self.client.force_login(self.j)
        self.client.post(reverse("ofertas:postular", args=[self.oferta.pk]), DATOS_POSTULAR)
        self.p = Postulacion.objects.get()
        self.client.force_login(self.empresa.usuario)
        self.url = reverse("ofertas:responder", args=[self.p.pk])

    def test_empleador_recibe_correo_al_postular(self):
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["negocio@test.pe"])
        self.assertIn("nuevo postulante", mail.outbox[0].subject.lower())

    def test_aceptar_envia_correo(self):
        mail.outbox.clear()
        self.client.post(self.url, {"accion": "aceptar", "mensaje": "Te esperamos el lunes 8 a. m."})
        self.p.refresh_from_db()
        self.assertEqual(self.p.estado, "seleccionada")
        self.assertIsNotNone(self.p.correo_enviado_en)
        self.assertEqual(mail.outbox[0].to, ["ana@test.pe"])
        self.assertIn("aceptada", mail.outbox[0].subject)
        self.assertIn("Te esperamos el lunes", mail.outbox[0].body)

    def test_rechazar_envia_correo(self):
        mail.outbox.clear()
        self.client.post(self.url, {"accion": "rechazar"})
        self.p.refresh_from_db()
        self.assertEqual(self.p.estado, "no_seleccionada")
        self.assertIn("no fue seleccionada", mail.outbox[0].body)

    def test_entrevista_con_fecha_hora_y_lugar(self):
        mail.outbox.clear()
        manana = timezone.localdate() + timedelta(days=1)
        self.client.post(self.url, {"accion": "entrevista", "fecha": manana.isoformat(), "hora": "10:30",
                                    "modalidad": "presencial", "lugar": "Jr. Lima 345, Puno",
                                    "mensaje": "Pregunta por la Sra. Rosa"})
        self.p.refresh_from_db()
        self.assertEqual(self.p.estado, "entrevista")
        cuerpo = mail.outbox[0].body
        for texto in (manana.strftime("%d/%m/%Y"), "10:30", "Presencial", "Jr. Lima 345", "Sra. Rosa"):
            self.assertIn(texto, cuerpo)
        self.client.force_login(self.j)
        r = self.client.get(reverse("ofertas:mis_postulaciones"))
        self.assertContains(r, "Jr. Lima 345")

    def test_entrevista_incompleta_no_se_registra(self):
        mail.outbox.clear()
        self.client.post(self.url, {"accion": "entrevista", "modalidad": "presencial"})
        self.p.refresh_from_db()
        self.assertEqual(self.p.estado, "enviada")
        self.assertEqual(len(mail.outbox), 0)

    def test_otro_empleador_no_puede_responder(self):
        otro = Usuario.objects.create(rol="empleador", email="otro@test.pe")
        Empresa.objects.create(usuario=otro, nombre="Otro", rubro="comercio", zona="centro", contacto_nombre="X")
        self.client.force_login(otro)
        r = self.client.post(self.url, {"accion": "aceptar"})
        self.assertEqual(r.status_code, 404)

    @override_settings(BREVO_API_KEY="")
    def test_sin_brevo_queda_el_aviso_en_la_plataforma(self):
        from gestion.models import Notificacion
        self.client.post(self.url, {"accion": "aceptar"})
        self.p.refresh_from_db()
        self.assertIsNone(self.p.correo_enviado_en)
        self.assertTrue(Notificacion.objects.filter(usuario=self.j, texto__icontains="aceptó").exists())


class ClaveInicialTest(TestCase):
    def test_clave_del_moderador_desde_variable_y_cambio_obligatorio(self):
        with mock.patch.dict(_os.environ, {"CLAVE_MODERADOR": "sistemas1"}):
            call_command("preparar_produccion", stdout=io.StringIO())
        mod = Usuario.objects.get(username="moderador")
        self.assertTrue(mod.check_password("sistemas1"))
        self.assertTrue(mod.debe_cambiar_clave)
        self.assertNotIn("sistemas1", mod.clave_inicial_huella)
        self.client.force_login(mod)
        r = self.client.get(reverse("gestion:panel"))
        self.assertRedirects(r, reverse("cuentas:cambiar_clave"))
        self.client.post(reverse("cuentas:cambiar_clave"), {"old_password": "sistemas1",
                         "new_password1": "Altiplano-Titicaca-77", "new_password2": "Altiplano-Titicaca-77"})
        mod.refresh_from_db()
        self.assertFalse(mod.debe_cambiar_clave)
        self.assertEqual(self.client.get(reverse("gestion:panel")).status_code, 200)
        # un nuevo despliegue con la misma variable no pisa la contraseña que eligió
        with mock.patch.dict(_os.environ, {"CLAVE_MODERADOR": "sistemas1"}):
            call_command("preparar_produccion", stdout=io.StringIO())
        mod.refresh_from_db()
        self.assertTrue(mod.check_password("Altiplano-Titicaca-77"))
        self.assertFalse(mod.debe_cambiar_clave)

    def test_ingreso_con_clave_inicial(self):
        with mock.patch.dict(_os.environ, {"CLAVE_MODERADOR": "sistemas1"}):
            call_command("preparar_produccion", stdout=io.StringIO())
        r = self.client.post(reverse("cuentas:ingresar_empleador"), {"username": "moderador", "password": "sistemas1"}, follow=True)
        self.assertEqual(r.redirect_chain[-1][0], reverse("cuentas:cambiar_clave"))
        self.assertContains(r, "contraseña inicial o temporal")
        self.assertNotContains(r, "sistemas1")

    def test_clave_no_esta_en_el_codigo(self):
        from pathlib import Path
        raiz = Path(__file__).resolve().parent.parent
        for ruta in list(raiz.glob("*/*.py")) + list(raiz.glob("*/management/commands/*.py")) + list(raiz.glob("templates/**/*.html")):
            if ruta.name == "tests.py":
                continue
            self.assertNotIn("sistemas1", ruta.read_text(encoding="utf-8"), ruta)


class IdentificacionAutomaticaTest(TestCase):
    """v8: al escribir el DNI o RUC se muestran los nombres oficiales; el postulante entra sin contraseña
    y el empleador sigue usando contraseña."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    @mock.patch("cuentas.identidad.consultar_dni", return_value=identidad.PersonaReniec(
        dni="41234567", nombres="JUANA", apellido_paterno="PARI", apellido_materno="LOPE"))
    def test_empleador_con_dni_ve_sus_nombres_y_pone_nombre_comercial(self, _c):
        r = self.client.post(reverse("cuentas:registro_empleador"), {"documento": "41234567"}, HTTP_X_REQUESTED_WITH="fetch")
        self.assertContains(r, "JUANA PARI LOPE")
        self.assertContains(r, "nombre comercial")
        r = self.client.get(reverse("cuentas:registro_empleador_cuenta"))
        self.assertContains(r, "Nombre comercial de tu negocio o emprendimiento")
        self.assertNotContains(r, 'value="JUANA PARI LOPE"')  # el nombre comercial lo escribe el titular
        self.assertContains(r, 'type="password"')  # el empleador sí crea contraseña

    @mock.patch("cuentas.identidad.consultar_ruc", side_effect=identidad.ServicioNoDisponible())
    def test_empleador_servicio_caido(self, _c):
        r = self.client.post(reverse("cuentas:registro_empleador"), {"documento": "20512345678"})
        self.assertContains(r, "Reintentar")
        self.assertNotIn("empleador_validado", self.client.session)

    @mock.patch("cuentas.identidad.consultar_ruc")
    def test_ruc_ya_registrado_no_se_duplica_ni_se_consulta(self, consulta):
        e = crear_empresa(); e.usuario.documento = "20512345678"; e.usuario.save()
        r = self.client.post(reverse("cuentas:registro_empleador"), {"documento": "20512345678"})
        self.assertContains(r, "Ya existe una cuenta de empleador")
        consulta.assert_not_called()

    def test_ingreso_empleador_identifica_la_cuenta(self):
        e = crear_empresa(); e.usuario.documento = "20512345678"; e.usuario.save()
        e.validada_en = timezone.now(); e.save()
        url = reverse("cuentas:identificar_empleador")
        self.assertEqual(self.client.get(url, {"numero": "20512345678"}).json(),
                         {"estado": "ok", "nombre": "Negocio Test", "fuente": "SUNAT"})
        self.assertEqual(self.client.get(url, {"numero": "20999999999"}).json()["estado"], "sin_cuenta")
        self.assertEqual(self.client.get(url, {"numero": "123"}).json()["estado"], "incompleto")
        r = self.client.get(reverse("cuentas:ingresar_empleador"))
        self.assertContains(r, 'type="password"')

    def test_empleador_no_puede_cambiar_ruc_ni_titular(self):
        e = crear_empresa(); e.ruc = "20512345678"; e.validada_en = timezone.now(); e.save()
        self.client.force_login(e.usuario)
        self.client.post(reverse("cuentas:empresa"), {"nombre": "Nuevo nombre", "ruc": "20111111111",
                                                              "rubro": "comercio", "contacto_nombre": "Pedro"})
        e.refresh_from_db()
        self.assertEqual(e.ruc, "20512345678")


# ---------------------------------------------------------------- v9: demostración y flujo completo
@override_settings(MODO_DEMO=True, ANTHROPIC_API_KEY="")
class DemostracionYFlujoCompletoTest(TestCase):
    """Lista de pruebas obligatorias del requerimiento final (punto 10)."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        with mock.patch.dict(_os.environ, {"CLAVE_DEMO": "Demo-Clase-2026"}):
            call_command("cargar_demo", stdout=io.StringIO())

    def datos_oferta(self, **kw):
        d = {"titulo": "Cajero de minimarket", "rubro": "comercio", "nivel": "operativo", "departamento": "21",
             "provincia": "2111", "distrito": "211101", "tipo_contrato": "empleo", "tipos_empleo": ["tiempo_completo"],
             "jornada": "diurna", "horario": "Lunes a sábado, 8 a 4", "sueldo_monto": "1250", "vacantes": 1,
             "descripcion": "Cobro en caja, orden de productos y atención al cliente en minimarket.",
             "nivel_estudios": "secundaria", "fecha_vencimiento": (timezone.localdate() + timedelta(days=20)).isoformat()}
        d.update(kw)
        return d

    def test_25_ofertas_de_demostracion_por_ciudad(self):
        vig = Oferta.objects.vigentes()
        self.assertEqual(vig.filter(es_ejemplo=True).count(), 25 + 29)
        self.assertEqual(vig.filter(distrito__provincia_id="2111").count(), 7)       # Juliaca
        self.assertEqual(vig.filter(distrito__provincia_id="2101").count(), 9)       # Puno
        self.assertEqual(vig.filter(distrito__provincia_id="0401").count(), 10 + 3)  # Arequipa
        self.assertEqual(vig.filter(distrito__provincia_id="0801").count(), 8 + 5)   # Cusco
        self.assertEqual(vig.filter(distrito__provincia_id="1501").count(), 12)      # Lima
        self.assertFalse(Empresa.objects.exclude(ruc="").filter(usuario__email__endswith="@demo.trabajamas").exists())
        self.assertTrue(set(vig.values_list("empresa__tipo_persona", flat=True)) >= {"empresa", "natural"})
        # Volver a ejecutarlo no duplica
        call_command("cargar_demo", stdout=io.StringIO())
        self.assertEqual(Oferta.objects.filter(es_ejemplo=True).count(), 54)

    def test_portada_con_los_dos_paneles(self):
        r = self.client.get("/")
        self.assertContains(r, "Tu talento tiene")
        self.assertContains(r, 'placeholder="DNI (8 dígitos)"')
        self.assertContains(r, 'placeholder="Usuario, RUC o DNI"')
        self.assertContains(r, 'type="password"')
        self.assertContains(r, "Crear cuenta")
    def test_filtros_por_ciudad_salario_y_estudios(self):
        self.client.force_login(Usuario.objects.get(documento="00000001"))
        def total(**params):
            r = self.client.get(reverse("ofertas:lista"), params)
            return r.context["pagina"].paginator.count
        self.assertEqual(total(ciudad="0401"), 13)
        self.assertEqual(total(ciudad="0801"), 13)
        self.assertEqual(total(ciudad="1501"), 12)
        self.assertEqual(total(ciudad="2111", q="contable"), 1)
        self.assertTrue(all(o.sueldo_monto >= 3500 for o in Oferta.objects.vigentes().filter(sueldo_monto__gte=3500)))
        self.assertEqual(total(salario="3500-"), Oferta.objects.vigentes().filter(sueldo_monto__gte=3500).count())
        self.assertEqual(total(nivel_estudios="titulado"), Oferta.objects.vigentes().filter(nivel_estudios="titulado").count())

    def test_flujo_completo_entre_los_dos_paneles(self):
        # 1. Registro del empleador con RUC, usuario y contraseña
        with mock.patch("cuentas.identidad.consultar_ruc", return_value=EMPRESA_SUNAT):
            self.client.post(reverse("cuentas:registro_empleador"), {"documento": "20512345678"})
        r = self.client.post(reverse("cuentas:registro_empleador_cuenta"), {
            "nombre": "Minimarket Test", "contacto_nombre": "Rosa Pari", "rubro": "comercio", "email": "minimarket@test.pe", "usuario": "minimarket.test",
            "password1": CLAVE, "password2": CLAVE, "acepto": "on"})
        self.assertRedirects(r, reverse("ofertas:panel_empleador"), fetch_redirect_response=False)
        self.client.logout()
        r = self.client.post(reverse("cuentas:ingresar_empleador"), {"username": "minimarket.test", "password": CLAVE})
        self.assertRedirects(r, reverse("ofertas:panel_empleador"))
        # 2-4. Publica; la revisión de demostración la aprueba y queda guardada
        self.client.post(reverse("ofertas:publicar"), self.datos_oferta())
        o = Oferta.objects.get(titulo="Cajero de minimarket")
        self.assertEqual(o.estado, "publicada")
        self.assertTrue(o.es_revision_demo)
        # El empleador no ve publicaciones de otros negocios
        self.assertRedirects(self.client.get(reverse("ofertas:lista")), reverse("ofertas:panel_empleador"))
        otra = Oferta.objects.filter(es_ejemplo=True).first()
        self.assertRedirects(self.client.get(otra.get_absolute_url()), reverse("ofertas:panel_empleador"))
        # 5-6. Aparece para el postulante, que la ve y postula
        joven = Usuario.objects.get(documento="00000002")
        self.client.force_login(joven)
        self.assertContains(self.client.get(reverse("ofertas:lista"), {"ciudad": "2111"}), "Cajero de minimarket")
        self.assertContains(self.client.get(o.get_absolute_url()), "Enviar postulación")
        self.client.post(reverse("ofertas:postular", args=[o.pk]),
                         {"correo": "carlos@test.pe", "celular": "912345670", "disponibilidad": "completa"})
        p = Postulacion.objects.get(oferta=o, joven=joven)
        # 7-8. Llega al panel del empleador con sus datos e interesados
        self.client.force_login(o.empresa.usuario)
        r = self.client.get(reverse("ofertas:panel_empleador"))
        self.assertEqual(r.context["resumen"]["postulantes"], 1)
        self.assertEqual(r.context["resumen"]["interesados"], 1)
        self.assertEqual(r.context["resumen"]["pendientes"], 1)
        self.assertContains(self.client.get(reverse("ofertas:postulantes", args=[o.pk])), "912345670")
        # 9-10. Responde y el postulante lo ve
        self.client.post(reverse("ofertas:responder", args=[p.pk]), {"accion": "aceptar", "mensaje": "Empiezas el lunes."})
        self.client.force_login(joven)
        r = self.client.get(reverse("ofertas:mis_postulaciones"))
        self.assertContains(r, "fue aceptada")
        self.assertContains(r, "Empiezas el lunes.")
        self.assertContains(r, "Aviso interno")  # sin correo configurado se distingue del correo real
        self.assertContains(self.client.get(reverse("avisos")), "Modo demostración")

    def test_revision_demo_detiene_contenido_peligroso(self):
        e = Empresa.objects.get(usuario__username="empresa.demo")
        self.client.force_login(e.usuario)
        self.client.post(reverse("ofertas:publicar"), self.datos_oferta(
            titulo="Anfitriona sexy para eventos", descripcion="Atención en eventos privados. Deposita tu garantía antes de empezar."))
        o = Oferta.objects.get(titulo="Anfitriona sexy para eventos")
        self.assertEqual(o.estado, "revision")
        self.assertIn("demostración", o.ia_motivos)

    def test_empleador_demo_estadisticas_eliminar(self):
        self.client.force_login(Usuario.objects.get(username="empresa.demo"))
        r = self.client.get(reverse("ofertas:panel_empleador"))
        self.assertEqual(r.context["resumen"]["publicadas"], 3)
        self.assertTrue(r.context["barras"])
        self.assertTrue(r.context["por_estado"])
        o = Oferta.objects.get(titulo="Almacenero")
        self.client.post(reverse("ofertas:eliminar", args=[o.pk]))
        self.assertFalse(Oferta.objects.filter(pk=o.pk).exists())
        # el postulante que estaba en entrevista recibe el aviso
        self.assertTrue(Usuario.objects.get(documento="00000002").notificaciones.filter(texto__icontains="retirada").exists())

    def test_ingreso_demo_con_usuario_y_clave_de_entorno(self):
        r = self.client.post(reverse("cuentas:ingresar_empleador"), {"username": "empresa.demo", "password": "Demo-Clase-2026"})
        self.assertRedirects(r, reverse("ofertas:panel_empleador"))

    def test_cv_de_demostracion_se_abre(self):
        self.client.force_login(Usuario.objects.get(username="empresa.demo"))
        p = Postulacion.objects.get(joven__documento="00000003")
        r = self.client.get(reverse("cuentas:ver_documento", args=[p.cv.pk]))
        self.assertEqual(r["Content-Type"], "application/pdf")
        from pypdf import PdfReader
        self.assertIn("DEMOSTRACION", PdfReader(io.BytesIO(r.content)).pages[0].extract_text())

    def test_opiniones_moderadas_sin_datos_personales(self):
        joven = Usuario.objects.get(documento="00000002")
        self.client.force_login(joven)
        r = self.client.get(reverse("ofertas:opiniones"))
        self.assertContains(r, "Lucia Qui****")    # primer nombre y 3 letras del apellido paterno
        self.assertNotContains(r, "QUISPE MAMANI")
        empresa = Oferta.objects.get(titulo="Almacenero").empresa
        Opinion.objects.filter(autor=joven).delete()
        self.client.post(reverse("ofertas:opiniones"), {"empresa": empresa.pk, "calificacion": 2,
                                                        "texto": "Mala experiencia, llamen al 987654321 para quejarse"})
        self.assertEqual(Opinion.objects.get(autor=joven).estado, "pendiente")
        Opinion.objects.filter(autor=joven).delete()
        self.client.post(reverse("ofertas:opiniones"), {"empresa": empresa.pk, "calificacion": 4,
                                                        "texto": "La entrevista fue puntual y me explicaron todo el proceso."})
        self.assertEqual(Opinion.objects.get(autor=joven).estado, "aprobada")
        # no puede opinar sobre un empleador al que no postuló
        otra = Empresa.objects.get(nombre="Clínica Misti Salud")
        self.client.post(reverse("ofertas:opiniones"), {"empresa": otra.pk, "calificacion": 5, "texto": "Excelente lugar para trabajar de verdad."})
        self.assertFalse(Opinion.objects.filter(autor=joven, empresa=otra).exists())

    @override_settings(MODO_DEMO=False)
    def test_sin_modo_demo_se_borran_los_datos_de_demostracion(self):
        call_command("preparar_produccion", stdout=io.StringIO())
        self.assertFalse(Oferta.objects.filter(es_ejemplo=True).exists())
        self.assertFalse(Usuario.objects.filter(email__endswith="@demo.trabajamas").exists())


class IngresoDirectoConDNITest(TestCase):
    """v10: el postulante solo escribe su DNI y pulsa «Ingresar»."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_portada_solo_dni_e_ingresar(self):
        r = self.client.get("/")
        self.assertContains(r, 'placeholder="DNI (8 dígitos)"')
        self.assertNotContains(r, "data-identificar=\"postulante\"")

    @mock.patch("cuentas.identidad.consultar_dni", return_value=PERSONA)
    def test_dni_nuevo_entra_directo_con_nombres_de_reniec(self, _c):
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "71234567", "nombres": "OTRO"}, follow=True)
        self.assertEqual(r.redirect_chain[-1][0], reverse("inicio"))
        self.assertContains(r, "Rosa Cca****")
        self.assertNotContains(r, "Ccama Quispe")
        self.assertContains(r, "7123****")
        u = Usuario.objects.get(documento="71234567", rol="joven")
        self.assertEqual((u.first_name, u.last_name), ("ROSA MARIA", "CCAMA QUISPE"))
        self.assertFalse(u.has_usable_password())
        self.assertIsNotNone(u.acepto_tratamiento_datos)

    @mock.patch("cuentas.identidad.consultar_dni")
    def test_dni_registrado_entra_sin_consultar_ni_duplicar(self, consulta):
        u = crear_joven(); u.documento = "71234567"; u.save()
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "71234567"})
        self.assertRedirects(r, reverse("inicio"))
        consulta.assert_not_called()
        self.assertEqual(Usuario.objects.filter(documento="71234567", rol="joven").count(), 1)

    @mock.patch("cuentas.identidad.consultar_dni", side_effect=identidad.ServicioNoDisponible())
    def test_servicio_caido_muestra_mensaje_y_reintentar(self, _c):
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "71234567"})
        self.assertContains(r, "no responde")
        self.assertContains(r, "reintentar")
        self.assertFalse(Usuario.objects.filter(documento="71234567").exists())
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_dni_demo_entra_a_su_panel(self):
        with mock.patch.dict(_os.environ, {"CLAVE_DEMO": "x-demo-123"}), self.settings(MODO_DEMO=True):
            call_command("cargar_demo", stdout=io.StringIO())
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "00000001"}, follow=True)
        self.assertContains(r, "¿Qué trabajo buscas hoy?")
        self.assertContains(r, "0000****")


# ---------------------------------------------------------------- v11: CONFIRMADO / POR CONFIRMAR, lote 2, privacidad, Inicio
@override_settings(MODO_DEMO=True, ANTHROPIC_API_KEY="")
class ConfirmacionYPrivacidadTest(TestCase):

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        with mock.patch.dict(_os.environ, {"CLAVE_DEMO": "Demo-Clase-2026"}):
            call_command("cargar_demo", stdout=io.StringIO())
        self.joven = Usuario.objects.get(documento="00000001")

    def test_29_nuevas_se_suman_sin_borrar_las_anteriores(self):
        # Base que solo tenía el primer lote (como la versión 9 en Render) y una postulación real
        from gestion.demo_lote2 import OFERTAS_2
        Oferta.objects.filter(es_ejemplo=True, titulo__in=[o[2] for o in OFERTAS_2],
                              empresa__usuario__username__startswith="demo-").exclude(
            empresa__usuario__username__in=[f"demo-{k}" for k in ("qori", "fidel", "misti", "chachani", "rocoto", "sillar",
                                                                   "cafe", "characato", "pukawasi", "rutasagrada", "qosqo",
                                                                   "andes", "sanblas")]).delete()
        self.assertEqual(Oferta.objects.filter(es_ejemplo=True).count(), 25)
        posts = Postulacion.objects.count()
        call_command("cargar_demo", stdout=io.StringIO())
        self.assertEqual(Oferta.objects.filter(es_ejemplo=True).count(), 54)
        self.assertEqual(Postulacion.objects.count(), posts)  # se conservan
        nuevas = Oferta.objects.filter(empresa__usuario__username__in=[f"demo-{k}" for k in
                                       __import__("gestion.demo_lote2", fromlist=["x"]).EMPRESAS_2])
        por_dep = {d: nuevas.filter(distrito__provincia__departamento_id=d).count() for d in ("21", "04", "08", "15")}
        self.assertEqual(por_dep, {"21": 9, "04": 3, "08": 5, "15": 12})
        self.assertTrue(all(o.horario and o.descripcion and o.requisitos and o.nivel_estudios for o in nuevas))

    def test_confirmado_permite_postular_y_por_confirmar_no(self):
        self.client.force_login(self.joven)
        confirmada = Oferta.objects.get(titulo="Promotor(a) de ventas")
        pendiente = Oferta.objects.get(titulo="Operario(a) de lavandería")
        self.assertTrue(confirmada.confirmada)
        self.assertFalse(pendiente.confirmada)
        lista = self.client.get(reverse("ofertas:lista"), {"ciudad": "2101"})
        self.assertContains(lista, "Operario(a) de lavandería")      # se ve
        self.assertContains(lista, "POR CONFIRMAR")
        r = self.client.get(pendiente.get_absolute_url())
        self.assertContains(r, "POR CONFIRMAR")
        self.assertContains(r, "Todavía falta validar al empleador")
        self.assertContains(r, "disabled")
        self.assertNotContains(r, "Enviar postulación")
        self.client.post(reverse("ofertas:postular", args=[pendiente.pk]), DATOS_POSTULAR)
        self.assertFalse(Postulacion.objects.filter(oferta=pendiente).exists())
        r = self.client.get(confirmada.get_absolute_url())
        self.assertContains(r, "CONFIRMADO")
        self.assertContains(r, "Enviar postulación")
        self.client.post(reverse("ofertas:postular", args=[confirmada.pk]), DATOS_POSTULAR)
        self.assertTrue(Postulacion.objects.filter(oferta=confirmada, joven=self.joven).exists())
        self.assertEqual(self.client.get(reverse("ofertas:lista"), {"confirmacion": "por_confirmar"})
                         .context["pagina"].paginator.count, 5)

    def test_al_validar_al_empleador_pasa_a_confirmado(self):
        pendiente = Oferta.objects.get(titulo="Operario(a) de lavandería")
        self.client.force_login(crear_moderador())
        self.client.post(reverse("gestion:verificar_empresa", args=[pendiente.empresa_id]),
                         {"next": pendiente.get_absolute_url()})
        pendiente.refresh_from_db()
        self.assertTrue(pendiente.confirmada)
        self.client.force_login(self.joven)
        self.assertContains(self.client.get(pendiente.get_absolute_url()), "Enviar postulación")

    @override_settings(MODO_DEMO=False)
    def test_en_uso_real_la_oferta_nueva_queda_por_confirmar_hasta_validar(self):
        e = crear_empresa(verificada=False); e.validada_en = timezone.now(); e.save()
        self.client.force_login(e.usuario)
        with mock.patch("ofertas.moderacion_ia.ia_activa", return_value=True), \
             mock.patch("ofertas.moderacion_ia.consultar_ia",
                        return_value=__import__("ofertas.moderacion_ia", fromlist=["x"]).Resultado("aprobar", ["ok"])):
            self.client.post(reverse("ofertas:publicar"), DemostracionYFlujoCompletoTest.datos_oferta(None))
        o = Oferta.objects.get(titulo="Cajero de minimarket")
        self.assertEqual(o.estado, "publicada")   # pasó la revisión de contenido
        self.assertFalse(o.confirmada)            # pero falta validar al empleador

    def test_en_demo_el_empleador_validado_publica_confirmado(self):
        e = crear_empresa(verificada=False); e.validada_en = timezone.now(); e.save()
        self.client.force_login(e.usuario)
        self.client.post(reverse("ofertas:publicar"), DemostracionYFlujoCompletoTest.datos_oferta(None))
        o = Oferta.objects.get(titulo="Cajero de minimarket")
        self.assertTrue(o.confirmada)
        e.refresh_from_db()
        self.assertTrue(e.verificacion_automatica)
        self.client.force_login(self.joven)
        self.assertContains(self.client.get(o.get_absolute_url()), "validado automáticamente (demostración)")

    def test_nombres_y_documentos_protegidos(self):
        from cuentas.privacidad import nombre_protegido
        self.assertEqual(nombre_protegido("Cristian Kemy", "Cruz Soncco"), "Cristian Cru****")
        self.assertEqual(nombre_protegido("CRISTIAN KEMY CRUZ SONCCO"), "Cristian Cru****")
        u = Usuario.objects.get(documento="00000003")
        self.assertEqual(u.first_name, "MARIELA")          # la base conserva el nombre completo
        self.assertEqual(u.nombre_protegido, "Mariela Tic****")
        # Panel del empleador y lista de postulantes
        self.client.force_login(Usuario.objects.get(username="empresa.demo"))
        r = self.client.get(reverse("ofertas:panel_empleador"))
        self.assertContains(r, "Mariela Tic****")
        self.assertNotContains(r, "TICONA")
        oferta = Postulacion.objects.get(joven=u).oferta
        r = self.client.get(reverse("ofertas:postulantes", args=[oferta.pk]))
        self.assertContains(r, "0000****")
        self.assertNotContains(r, "00000003")
        # Persona natural sin nombre comercial: en las ofertas no sale su nombre completo
        e = Empresa.objects.get(nombre="Lavandería Brillo Andino")
        e.nombre = e.razon_social; e.save()
        o = e.ofertas.first()
        self.client.force_login(self.joven)
        r = self.client.get(reverse("ofertas:lista"), {"ciudad": "2101"})
        self.assertContains(r, "Walter Qui****")
        self.assertNotContains(r, "WALTER QUISPE MAMANI")
        # Opiniones públicas
        self.assertNotContains(self.client.get(reverse("ofertas:opiniones")), "QUISPE MAMANI")

    def test_inicio_vuelve_a_la_portada_desde_ambos_paneles(self):
        for usuario in (self.joven, Usuario.objects.get(username="empresa.demo")):
            self.client.force_login(usuario)
            panel = self.client.get(reverse("inicio"), follow=True)
            self.assertContains(panel, f'<a href="{reverse("portada")}">Inicio</a>', html=True)
            portada = self.client.get(reverse("portada"))
            self.assertEqual(portada.status_code, 200)
            for texto in ("TRABAJA", "Tu talento tiene", "portada.jpg", "Postulante", "Empleador", 'placeholder="DNI (8 dígitos)"'):
                self.assertContains(portada, texto)
            self.assertContains(portada, "Ir a mi panel")
