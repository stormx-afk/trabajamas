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

    @mock.patch("cuentas.identidad.consultar_dni", return_value=PERSONA)
    def test_postulante_nuevo_confirma_datos_de_reniec_y_entra(self, _consulta):
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "71234567"})
        self.assertRedirects(r, reverse("cuentas:confirmar_dni"))
        r = self.client.get(reverse("cuentas:confirmar_dni"))
        self.assertContains(r, "ROSA MARIA"); self.assertContains(r, "CCAMA QUISPE")
        self.assertNotContains(r, "nacimiento")
        r = self.client.post(reverse("cuentas:confirmar_dni"), {"acepto": "on", "nombres": "OTRO NOMBRE"})
        self.assertRedirects(r, reverse("ofertas:lista"))
        u = Usuario.objects.get(documento="71234567", rol="joven")
        self.assertEqual((u.first_name, u.last_name), ("ROSA MARIA", "CCAMA QUISPE"))  # no se puede alterar
        self.assertFalse(u.has_usable_password())
        self.assertIsNotNone(u.identidad_verificada)

    @mock.patch("cuentas.identidad.consultar_dni", side_effect=identidad.NoEncontrado())
    def test_dni_invalido_no_entra(self, _consulta):
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "99999999"})
        self.assertContains(r, "no es válido según RENIEC")
        self.assertFalse(Usuario.objects.filter(documento="99999999").exists())
        self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(IDENTIDAD_PROVEEDOR="")
    def test_sin_servicio_configurado_no_se_crean_cuentas(self):
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "71234567"})
        self.assertContains(r, "no está activada")
        self.assertFalse(Usuario.objects.filter(documento="71234567").exists())

    @mock.patch("cuentas.identidad.consultar_dni")
    def test_postulante_registrado_entra_directo_sin_nueva_consulta(self, consulta):
        u = crear_joven(); u.documento = "71234567"; u.save()
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "71234567"})
        self.assertRedirects(r, reverse("ofertas:lista"))
        consulta.assert_not_called()

    @override_settings(IDENTIDAD_MAX_CONSULTAS_POR_HORA=3)
    @mock.patch("cuentas.identidad.consultar_dni", side_effect=identidad.NoEncontrado())
    def test_limite_de_consultas(self, _consulta):
        for n in range(3):
            self.client.post(reverse("cuentas:ingreso_dni"), {"dni": f"7000000{n}"})
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "70000009"})
        self.assertContains(r, "demasiadas consultas")

    def cuenta(self, **kw):
        d = {"rubro": "gastronomia", "contacto_nombre": "Pedro Mamani", "whatsapp": "999888777", "email": "pedro@hotel.pe",
             "password1": CLAVE, "password2": CLAVE, "acepto": "on"}
        d.update(kw)
        return d

    @mock.patch("cuentas.identidad.consultar_ruc", return_value=EMPRESA_SUNAT)
    def test_empresa_se_registra_con_ruc_validado_en_sunat(self, _consulta):
        r = self.client.post(reverse("cuentas:registro_empleador"), {"tipo_persona": "empresa", "documento": "20512345678"})
        self.assertRedirects(r, reverse("cuentas:registro_empleador"))
        r = self.client.get(reverse("cuentas:registro_empleador"))
        self.assertContains(r, "HOTEL TEST S.A.C."); self.assertContains(r, "ACTIVO")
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
        r = self.client.post(reverse("cuentas:registro_empleador"), {"tipo_persona": "empresa", "documento": "41234567"})
        self.assertContains(r, "11 dígitos")

    def test_postulante_no_entra_por_acceso_de_empleador(self):
        crear_joven(whatsapp="955555555")
        r = self.client.post(reverse("cuentas:ingresar_empleador"), {"username": "955555555", "password": CLAVE})
        self.assertContains(r, "Esta entrada es para empleadores")

    def test_token_nunca_llega_al_navegador(self):
        with self.settings(DECOLECTA_TOKEN="token-secreto-123", IDENTIDAD_PROVEEDOR="decolecta"):
            for url in ["/", reverse("cuentas:ingreso_dni"), reverse("cuentas:registro_empleador"), reverse("ofertas:lista")]:
                self.assertNotContains(self.client.get(url), "token-secreto-123")

    @mock.patch.dict("os.environ", {"CLAVE_DEMO": "ClaveDePrueba-2026"})
    def test_datos_de_ejemplo_permiten_ingresar_con_dni_y_ruc(self):
        from django.core.management import call_command
        call_command("cargar_ejemplos", stdout=open("/dev/null", "w"))
        r = self.client.post(reverse("cuentas:ingreso_dni"), {"dni": "70000001"})
        self.assertRedirects(r, reverse("ofertas:lista"))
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
        self.assertContains(r, "plataforma de empleo del Perú")
        self.assertNotContains(r, "plataforma de empleo de Puno")

    def test_menu_inicio_va_a_portada_y_ofertas_solo_con_sesion(self):
        r = self.client.get(reverse("ofertas:lista"))
        self.assertContains(r, f'<a href="{reverse("portada")}">Inicio</a>', html=True)
        self.assertNotContains(r, f'<a href="{reverse("ofertas:lista")}">Ofertas</a>', html=True)
        self.client.force_login(crear_joven())
        r = self.client.get("/")
        self.assertContains(r, f'<a href="{reverse("ofertas:lista")}">Ofertas</a>', html=True)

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
        self.assertContains(r, "Revisada por moderador")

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
        e = crear_empresa()
        crear_oferta(e, titulo="Vence lejos", fecha_vencimiento=timezone.localdate() + timedelta(days=40))
        crear_oferta(e, titulo="Vence cerca", fecha_vencimiento=timezone.localdate() + timedelta(days=2))
        r = self.client.get(reverse("ofertas:lista"), {"orden": "vence"})
        html = r.content.decode()
        self.assertLess(html.index("Vence cerca"), html.index("Vence lejos"))

    def test_portada_con_cifras_rubros_y_recientes(self):
        crear_oferta(crear_empresa(), titulo="Oferta reciente")
        r = self.client.get("/")
        for texto in ["ofertas vigentes", "¿Cómo funciona?", "Explora por rubro", "Oferta reciente"]:
            self.assertContains(r, texto)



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
        self.client.post(reverse("ofertas:postular", args=[self.oferta.pk]))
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
        self.client.post(reverse("ofertas:postular", args=[self.oferta.pk]))
        p = Postulacion.objects.get(joven=self.joven)
        self.client.post(reverse("ofertas:retirar", args=[p.pk]))
        p.refresh_from_db()
        self.assertEqual(p.estado, "retirada")
        self.client.post(reverse("ofertas:postular", args=[self.oferta.pk]))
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
        self.assertRedirects(r, reverse("inicio"))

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
        self.assertNotContains(self.client.get(o.get_absolute_url()), "wa.me")
        with self.settings(WHATSAPP_DEMO="987654321"):
            self.assertContains(self.client.get(o.get_absolute_url()), "wa.me/51987654321")
