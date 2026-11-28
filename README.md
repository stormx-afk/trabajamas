# TRABAJA + · Plataforma de empleo del Perú

Prototipo funcional del proyecto "Plan de construcción de un software de servicio público en el Perú: Trabaja+"
(Sistemas Administrativos I, UNA Puno, 2026).

Reúne en un solo lugar las ofertas de empleo y prácticas de todo el Perú que hoy están dispersas en grupos de Facebook
y WhatsApp, portales de empleo, convocatorias públicas y avisos físicos. Cada oferta se revisa antes de publicarse.
El piloto se plantea en Puno, pero la plataforma cubre las 25 regiones del país.

---

## 1. Cómo correrlo en tu computadora (Windows)

Necesitas Python 3.11 o superior (python.org; al instalar marca la casilla "Add Python to PATH").

Abre la carpeta del proyecto, escribe `cmd` en la barra de direcciones del explorador y ejecuta, una línea a la vez:

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_ejemplos
python manage.py runserver
```

Abre en el navegador: http://127.0.0.1:8000

En Mac o Linux es igual, pero se usa `python3` y `source venv/bin/activate`.

La próxima vez solo necesitas:

```
venv\Scripts\activate
python manage.py runserver
```

## 2. Cómo se ingresa y cuentas de prueba

La pantalla inicial (portada) tiene dos accesos:

- **Ingreso con DNI – Postulante:** solo el número de DNI, sin contraseña ni fecha de nacimiento.
  - Si el DNI ya está registrado, entra directo al panel de trabajos.
  - Si es nuevo, el sistema consulta RENIEC, muestra nombres y apellidos para que la persona los confirme,
    pide solo el consentimiento de datos (y su WhatsApp, opcional) y entra. Si el DNI no es válido, no entra.
- **Ingreso con cuenta – Empleador:** RUC (empresa) o DNI (persona natural) y contraseña.
  - Registro en 2 pasos: (1) documento → consulta a SUNAT o RENIEC → revisión de los datos encontrados;
    (2) contacto, rubro y contraseña. La razón social o el nombre no se pueden editar: salen de la fuente oficial.
  - Solo se aceptan RUC en estado ACTIVO. Si el RUC figura como NO HABIDO se avisa y el moderador lo revisa.

| Rol | Cómo ingresar |
|---|---|
| Postulante (Luz Mamani, ficticia) | Ingreso con DNI: `70000001` |
| Postulante (José Quispe, ficticio) | Ingreso con DNI: `70000002` |
| Empleador empresa (Hostal Kantuta Andina) | Ingreso con cuenta: RUC `20600000011`, contraseña `TrabajaMas2026` |
| Empleador persona natural (Panadería Doña Sabina) | DNI `40000005`, contraseña `TrabajaMas2026` |
| Moderador (servidor del MTPE) | Menú "Otras formas de ingresar": usuario `moderador`, contraseña `TrabajaMas2026` |

Las cuentas de prueba ya existen en la base de datos, por eso entran sin consultar RENIEC/SUNAT.
Para registrar DNI o RUC **nuevos** hace falta activar la consulta (sección 2.1).

### 2.1. Activar la consulta a RENIEC y SUNAT

La consulta se hace **solo en el servidor**. El token nunca se escribe en el código ni llega al navegador.

- **Vía oficial:** RENIEC ofrece su servicio de consultas en línea a notarios, entidades públicas y personas jurídicas,
  previo convenio y con costo por consulta. Las entidades del Estado, como el MTPE, acceden a RENIEC y SUNAT por la
  Plataforma de Interoperabilidad del Estado (PIDE). Es la vía que usaría Trabaja+ en producción.
- **Vía para el prototipo:** API privada **Decolecta** (`api.decolecta.com`), que consulta los datos de RENIEC y SUNAT
  con un token personal. No es un servicio oficial del Estado.
  1. Crear una cuenta en decolecta.com y generar un token.
  2. En Render: servicio `trabajamas` → **Environment** → agregar la variable `DECOLECTA_TOKEN` con el token → guardar.
  3. Render reinicia la web y la consulta queda activa.

Sin token, la página funciona igual para las cuentas existentes, pero no permite registrar DNI o RUC nuevos:
muestra el mensaje "La consulta a RENIEC/SUNAT no está activada". No se usan datos inventados.

Protecciones: máximo 10 consultas por hora desde una misma conexión (para que nadie use la página para averiguar
nombres), resultados guardados en caché, y cada consulta queda en la auditoría.

Las empresas, jóvenes y ofertas de ejemplo son **ficticias** y aparecen marcadas como "Ejemplo".
Para borrarlas y volver a cargarlas: `python manage.py cargar_ejemplos --borrar`

## 3. Recorrido sugerido para la demostración

1. Portada: mostrar los dos accesos. Ver las ofertas sin ingresar y filtrar por zona, rubro o tipo (empleo o práctica).
2. Ingreso con DNI con un DNI nuevo (primera vez), completar el perfil, ver el CV y descargarlo en PDF.
3. Postular a una oferta y ver el estado en "Mis postulaciones".
4. Crear una cuenta de empleador con RUC (o ingresar con el RUC de prueba), publicar una oferta (queda "En revisión"), ver postulantes y cambiar su estado.
5. Ingresar como moderador: aprobar la oferta, verificar una empresa, atender un reporte,
   registrar una oferta vista en Facebook o en un aviso de la riel, ver indicadores, descargar el reporte y revisar la auditoría.
6. Volver como joven: el estado de la postulación cambió y el historial muestra quién y cuándo.

## 4. Qué cubre (historias de usuario del plan)

| N.° | Historia | Dónde está |
|---|---|---|
| RF1 | Ingresar con DNI (postulante) o crear cuenta con RUC/DNI (empleador), aceptando el tratamiento de datos | Portada → Ingreso con DNI / Ingreso con cuenta |
| RF2 | Completar perfil y generar CV descargable | Mi perfil → Ver y descargar mi CV |
| RF3 | Buscar ofertas por ubicación (región → provincia → distrito), rubro, tipo de empleo, jornada y modalidad | Ofertas (panel de trabajos) |
| RF4 | Postular y ver el estado con la fecha del último cambio | Detalle de oferta / Mis postulaciones |
| RF5 | Empleador registra su negocio y publica; la oferta queda en revisión | Mis ofertas → Publicar oferta |
| RF6 | Empleador ve postulantes, los contacta y cambia su estado | Mis ofertas → Postulantes |
| RF7 | Reportes de uso para medir indicadores | Moderación → Indicadores (con descarga CSV) |

Controles adicionales:
- Rechaza ofertas que piden dinero al postulante.
- Rechaza requisitos discriminatorios (sexo, apariencia, estado civil), en línea con la Ley N.° 26772.
- Los usuarios pueden reportar ofertas sospechosas; el moderador las retira o las mantiene.
- El joven elige si los empleadores ven su WhatsApp, su correo y su edad.
- Un empleador solo ve el CV de quienes postularon a sus ofertas.
- Las ofertas vencen solas (máximo 60 días) y desaparecen del buscador.
- Registro de auditoría: quién hizo qué y cuándo (trazabilidad).
- Las prácticas se distinguen de los empleos (Ley N.° 28518).
- Se mantiene una opción alternativa para postulantes: cuenta con correo o WhatsApp y contraseña.

## 4.0. Origen de las ofertas

Cada oferta muestra un recuadro "Origen de la oferta":
- Publicada directamente por el empleador: nombre, RUC validado con SUNAT o DNI validado con RENIEC y fecha.
- Recopilada por un moderador: de dónde se tomó (Empleos Perú, convocatoria CAS, Computrabajo, Bumeran, Indeed, LinkedIn,
  bolsa de trabajo universitaria, grupo de Facebook o WhatsApp, aviso físico u otra web), el detalle (nombre del grupo,
  lugar del aviso, entidad y código), la fecha de publicación original, el enlace y la fecha de revisión.
  Si viene de una página web el enlace es obligatorio; si viene de un grupo o aviso, el detalle es obligatorio.

## 4.1. Filtros del panel de trabajos

- **Ubicación encadenada:** región o departamento (24 departamentos + Callao) → solo sus provincias → solo sus distritos.
  Base: 25 regiones, 196 provincias y 1,893 distritos con códigos de ubigeo del INEI (archivo `ofertas/datos/ubigeo_inei.csv`,
  tomado del conjunto abierto "ubigeo-peru-aumentado" de J. Castagnetto, licencia MIT, que cruza los códigos de INEI y RENIEC).
  Para actualizarlo basta con reemplazar ese archivo.
- **Rubro laboral:** construcción, salud, educación, administración y contabilidad, derecho, ingeniería, comercio y ventas,
  gastronomía y turismo, transporte y logística, agricultura y ganadería, tecnología e informática, servicios generales,
  seguridad y otros.
- **Tipo de empleo:** tiempo completo, medio tiempo, temporal, permanente, por contrato, profesional y técnico.
  Una oferta puede tener varios (por ejemplo, tiempo completo + permanente + técnico).
- **Jornada laboral:** turno mañana, turno tarde, jornada diurna, jornada nocturna y horario flexible.
- Los filtros se combinan, los resultados se actualizan solos (sin recargar la página), hay un botón para limpiar
  todo y un mensaje cuando no hay coincidencias. En el celular los filtros se abren con el botón "Filtros".

## 5. Arquitectura (para el capítulo V del trabajo)

Aplicación web adaptable al celular, organizada en capas:

- **Presentación:** páginas HTML con CSS propio y JavaScript mínimo, sin librerías externas, para que cargue rápido con internet lento.
  Carpetas `templates/` y `static/`.
- **Aplicación y reglas de negocio:** Django (Python). Vistas y validaciones en `cuentas/`, `ofertas/` y `gestion/`.
- **Datos:** base de datos relacional. SQLite en la computadora y PostgreSQL en producción.
- **Infraestructura y seguridad:** contraseñas cifradas, protección CSRF, permisos por rol, HTTPS en producción y auditoría.

Módulos (apps de Django):

| Carpeta | Módulo del plan | Contiene |
|---|---|---|
| `cuentas/` | Registro y acceso, Perfil del joven | Usuario, PerfilJoven, Empresa, ingreso con correo o WhatsApp, CV |
| `ofertas/` | Buscador y postulación, Módulo del empleador | Oferta, Postulacion, HistorialPostulacion, Reporte |
| `gestion/` | Administración y moderación, Reportes | Panel de moderación, indicadores, CSV, RegistroAuditoria |

Modelo de datos (tablas principales):

```
Usuario (rol: joven / empleador / moderador, correo, WhatsApp, fecha de consentimiento)
 ├── PerfilJoven (1 a 1): formación, experiencia, habilidades, zona, privacidad
 └── Empresa (1 a 1): nombre, RUC, rubro, zona, verificada
       └── Oferta (1 a muchos): puesto, rubro, zona, tipo, jornada, sueldo, fuente, estado, vence
             ├── Postulacion (1 a muchos, una por joven): estado
             │     └── HistorialPostulacion: estado, quién, cuándo
             └── Reporte: motivo, atendido
RegistroAuditoria: usuario, acción, objeto, fecha
```

Para generar el diagrama entidad-relación en imagen: `pip install django-extensions pydot`,
agregar `django_extensions` a INSTALLED_APPS y ejecutar `python manage.py graph_models cuentas ofertas gestion -o der.png`.

## 6. Pruebas automáticas

```
python manage.py test
```

Son 54 pruebas, organizadas por historia de usuario (archivo `ofertas/tests.py`). Sirven como evidencia para la sección 5.8 y para el anexo del plan de pruebas.

## 7. Publicar en internet (Render, gratis)

1. Crear una cuenta en github.com y subir esta carpeta como repositorio.
2. Crear una cuenta en render.com e iniciar sesión con GitHub.
3. En Render: **New → Blueprint** y elegir el repositorio. Render lee `render.yaml` y crea la base de datos y la web.
4. Esperar a que termine (5 a 10 minutos). Se obtiene un enlace como `https://trabajamas.onrender.com`.

Notas sobre el plan gratuito: la página se "duerme" si nadie la usa por 15 minutos y tarda unos 30 a 50 segundos en despertar.
Conviene abrirla un minuto antes de la presentación. Además, la base de datos gratuita de Render vence a los 30 días.

## 8. Limitaciones conocidas (versión 1)

- No se extraen ofertas automáticamente de Facebook: Facebook no lo permite. Las ofertas externas las registra un moderador
  con el formulario "Registrar oferta externa", después de confirmar con el empleador.
- No envía correos ni mensajes automáticos; el contacto es por WhatsApp o correo desde los botones.
- El CV se descarga con la opción "Guardar como PDF" del navegador.
- **Riesgo del ingreso solo con DNI:** el número de DNI no es secreto. Quien conozca el DNI de un postulante registrado
  puede entrar como él, ver su perfil y postular en su nombre. Para la versión 2 se recomienda un código de un solo uso
  enviado por SMS o WhatsApp, o el DNI digital (Perú Pass) de RENIEC.
- RENIEC no informa la edad por este medio, así que la plataforma no puede comprobar que el postulante sea mayor de edad.
- La consulta del prototipo usa un proveedor privado (Decolecta); en producción debe usarse el acceso oficial por convenio o PIDE.
- Quedan para la versión 2: chat interno, recomendaciones automáticas, app móvil propia y conexión con RENIEC, SUNAT o Empleos Perú.
