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
| Empleador empresa (Hostal Kantuta Andina) | Ingreso con cuenta: RUC `20600000011` + contraseña de prueba |
| Empleador persona natural (Panadería Doña Sabina) | DNI `40000005` + contraseña de prueba |
| Moderador (servidor del MTPE) | Menú "Otras formas de ingresar": usuario `moderador` + contraseña de prueba |

**La contraseña de prueba no se publica aquí** (el repositorio es público). Se define en Render, en *Environment*,
con la variable `CLAVE_DEMO`: en cada despliegue, el moderador y las empresas de prueba pasan a usar esa contraseña.
En tu computadora: `set CLAVE_DEMO=tu-clave` (Windows) antes de `python manage.py cargar_ejemplos`.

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

## 3.1. Variables que se configuran en Render (Environment)

| Variable | Para qué sirve | ¿Obligatoria? |
|---|---|---|
| `DECOLECTA_TOKEN` | Consulta de DNI (RENIEC) y RUC (SUNAT) | Para registrar DNI/RUC nuevos |
| `IDENTIDAD_MAX_CONSULTAS_POR_HORA` | Límite de consultas por conexión (por defecto 10) | No |
| `CLAVE_DEMO` | Contraseña de las cuentas demo `empresa.demo` y `negocio.demo` | Para la demostración |
| `MODO_DEMO` | 1 = demostración (por defecto), 0 = uso real | No |
| `CLAVE_MODERADOR` | Contraseña inicial del moderador. Se aplica una sola vez por valor y el sistema obliga a cambiarla al primer ingreso | Sí, para entrar como moderador |
| `ANTHROPIC_API_KEY` | Revisión automática de ofertas con IA | No (sin ella, todo pasa al moderador) |
| `BREVO_API_KEY` y `CORREO_REMITENTE` | Envío de correos (recuperar contraseña y avisos) | Para enviar correos |

**Correo con Brevo:** crear una cuenta gratis en brevo.com (300 correos al día), verificar el correo remitente en
*Senders*, generar una clave en *SMTP & API → API Keys* y pegar ambos datos en Render. Se usa la API por internet
porque el plan gratis de Render bloquea los puertos de correo SMTP.

## 2.5. Versión 12: aprobación del moderador, estadísticas, Puno reorganizado y portada elegante

**Aprobación obligatoria del moderador.** Toda oferta nueva o editada queda «Pendiente de revisión» (se guardan fecha
de envío, moderador, fecha de aprobación o rechazo y motivo). La revisión automática (IA o reglas de demostración)
nunca confirma: solo decide si mientras tanto se muestra como POR CONFIRMAR (sin observaciones) o se oculta
(con observaciones). Solo el moderador aprueba (CONFIRMADO, se puede postular) o rechaza (no se muestra).
El panel del moderador permite aprobar una por una o varias a la vez, y rechazar con motivo.

**Estadísticas del moderador** (desde la base de datos): pendientes, aprobadas, rechazadas, postulaciones recibidas y
ofertas activas. Los datos iniciales de demostración son 5 aprobaciones (hechas por la cuenta inactiva
«moderador.demo») y 5 postulaciones (postulantes con DNI 000000xx); se muestran como «de demostración».

**Demostración:** región Puno con 6 empleos (2 en Juliaca, 2 en Puno, 1 en Ilave, 1 en Ayaviri), incluida la oferta
de Mesera de Miluzca Soncco Aquino (sin DNI, RUC, dirección, teléfono ni correo: datos pendientes de completar).

**Portada:** tipografías Playfair Display (títulos) e Inter (textos), servidas desde `static/fuentes` (licencia SIL OFL).

## 2.6. Versión 11: CONFIRMADO / POR CONFIRMAR, 29 ofertas nuevas y datos protegidos

**CONFIRMADO / POR CONFIRMAR.** Son dos revisiones distintas: (1) la revisión del contenido de la publicación
(IA o reglas de demostración) y (2) la validación del empleador (la hace un moderador). Una oferta aprobada en contenido
se ve en el panel del postulante; si además el empleador está validado es CONFIRMADO (se puede postular), si no,
POR CONFIRMAR (se ve, pero el botón Postular está desactivado). Cuando el moderador pulsa «Validar empleador» todas sus
ofertas pasan solas a CONFIRMADO. En modo demostración, un empleador cuyo RUC/DNI ya se validó con SUNAT/RENIEC queda
validado automáticamente al publicar, y se indica «validado automáticamente (demostración)».

**Segundo lote de demostración:** 29 ofertas (Puno 9, Arequipa 3, Cusco 5, Lima 12) en `gestion/demo_lote2.py`, que se
suman a las 25 anteriores sin borrar nada; 5 quedan POR CONFIRMAR para mostrar la diferencia.

**Datos protegidos** (`cuentas/privacidad.py`): los nombres se muestran como «Cristian Cru****» (primer nombre y 3 letras
del apellido paterno), el DNI como «7123****», el RUC 10 de personas naturales oculto. En la base se guarda el dato
completo; solo cambia lo que se ve. La ficha (CV) del postulante con su nombre completo solo la ve el empleador de una
oferta a la que postuló.

**Inicio:** desde cualquier panel lleva a la portada con los dos accesos; «Mi panel» lleva al panel del postulante.

## 2.7. Versión 9: presentación en clase (dos paneles conectados y 25 ofertas de demostración)

**Modo demostración** (`MODO_DEMO=1`, activado por defecto). En cada despliegue, `preparar_produccion` ejecuta
`cargar_demo`: 25 ofertas aprobadas (Juliaca 7, Arequipa 10, Cusco 8) de 15 empleadores ficticios (empresas formales
y pequeños negocios), 3 postulantes, algunas postulaciones, un CV y una constancia en PDF y 3 opiniones. Todo lleva la
etiqueta «Demostración», los correos usan el dominio inexistente `demo.trabajamas`, las empresas demo no tienen RUC y los
DNI demo empiezan con 000000. Si los datos ya existen, solo se renuevan las fechas. Con `MODO_DEMO=0` se borran.

**Revisión automática.** Si `ANTHROPIC_API_KEY` está configurada, revisa la IA (Claude). Si no, en modo demostración
se usan reglas automáticas (cobros, datos bancarios, contenido sexual o discriminatorio, estafas comunes) y la oferta
queda marcada como «revisión de demostración». Si algo es sospechoso, va a un moderador.

**Portada.** «Tu talento tiene nuevas oportunidades» con dos paneles: Postulante (solo DNI + Ingresar: entra directo
y se le saluda con su nombre y el DNI enmascarado) y Empleador (usuario o RUC/DNI + contraseña, crear cuenta). En el registro el empleador elige un nombre de usuario.

**Panel del postulante.** Inicio con bienvenida, buscador, empleos por ciudad, recomendadas, últimas y categorías;
filtros por ciudad, categoría, puesto, salario, tipo de empleo y nivel de estudios; detalle con todos los datos;
Mis postulaciones (estado, entrevistas, respuestas); Opiniones moderadas (solo nombre e inicial; se retienen las que
traen teléfonos, correos, DNI o insultos).

**Panel del empleador.** Solo sus publicaciones. Resumen con 5 indicadores (publicados, activos, interesados,
postulantes, por revisar), gráfico de barras y gráfico circular; publicar en 4 secciones; editar, cerrar y eliminar.

**Avisos.** Cada aviso indica si además salió por correo o si es solo interno (cuando Brevo no está configurado).

## 2.8. Versión 8: identificación automática con DNI o RUC

**Postulante.** Escribe su DNI y, al completar los 8 dígitos, el sistema consulta RENIEC (por Decolecta) y muestra
sus nombres y apellidos con el botón «Ingresar». No hay usuario, contraseña ni registro; la primera vez solo marca la
aceptación de los términos (Ley 29733). Si el DNI ya tiene cuenta, los nombres salen de la base y no se gasta una
consulta. El DNI con el que entra es el que se consultó (queda en la sesión); no se puede cambiar a mano.

**Empleador (registro).** Escribe su RUC (11 dígitos) o DNI (8 dígitos); el sistema detecta cuál es por la cantidad
de dígitos. Con RUC muestra la razón social, estado y condición de SUNAT; con DNI muestra los nombres de RENIEC y en el
siguiente paso le pide el nombre comercial de su negocio (opcional). Después crea su contraseña como antes.
Si el documento ya tiene cuenta, no se consulta ni se duplica: se le manda al ingreso.

**Empleador (ingreso).** Al escribir el RUC o DNI aparece «Cuenta de: (nombre del negocio)». La contraseña se sigue
pidiendo igual.

**Reglas.** Los nombres oficiales no se pueden editar (ni en el perfil del postulante ni en los datos de la empresa:
RUC y titular quedan bloqueados). Solo se muestran nombres, razón social y estado del RUC; no se muestran fecha de
nacimiento, dirección ni otros datos. Si RENIEC/SUNAT no responde, aparece el mensaje y el botón «Reintentar»; nunca se
inventan nombres. Todas las consultas cuentan para el límite por hora (`IDENTIDAD_MAX_CONSULTAS_POR_HORA`) y quedan
en la auditoría.

## 2.9. Versión 7: requisitos según el puesto, documentos PDF y respuesta por correo

**Contraseña inicial.** La contraseña inicial del moderador se escribe solo en Render, en la variable
`CLAVE_MODERADOR`. No está en el código, ni en este README, ni en la base de datos en texto visible: la base guarda
el resumen cifrado de Django y una huella HMAC para saber si la variable cambió. Al primer ingreso el sistema obliga
a cambiarla y no deja usar otra página hasta hacerlo. Si se vuelve a desplegar con el mismo valor, no se pisa la
contraseña nueva. Las contraseñas temporales que da el moderador a un empleador también obligan a cambiarse.
Los postulantes siguen entrando solo con su DNI; los empleadores, con RUC/DNI y su contraseña.

**Dos tipos de puesto.** Al publicar, el empleador elige:
- Profesional o técnico (contador, enfermera, ingeniero): DNI, CV en PDF y, si lo marca, constancia de egresado o
  título, certificados y experiencia obligatoria.
- Operativo o general (mesero, ayudante, vendedor): DNI, nombres, celular, correo, disponibilidad de horario y
  experiencia si la tiene. No se pide CV ni título, salvo que el empleador marque esas casillas.
El formulario de postulación se arma solo según lo que marcó el empleador. Lo que el postulante ya tiene guardado
(correo, celular, CV) no se le vuelve a pedir.

**Documentos PDF.** Solo PDF de hasta 5 MB. Antes de guardarlo se comprueba que de verdad es un PDF, que se abre,
que tiene páginas y que no tiene contraseña. Se guardan en la base de datos (Render borra los archivos sueltos en cada
despliegue). Solo los ven el dueño, el moderador y el empleador de una oferta a la que el postulante envió ese
documento; para cualquier otro la dirección da "no encontrado". Cada vez que un empleador abre un documento queda
registrado en la auditoría. El postulante puede ver, cambiar o borrar sus documentos en "Mi perfil".

**Respuesta del empleador por correo.** Cuando alguien postula, el empleador recibe un aviso y un correo. En
"Ver postulantes" ve DNI, celular, correo, disponibilidad, experiencia y los documentos, y tiene tres botones:
Aceptar, Solicitar entrevista (fecha, hora, modalidad presencial/virtual/telefónica, lugar o enlace y mensaje) y
Rechazar. El postulante recibe un correo automático con la decisión y los datos de la entrevista, y lo mismo aparece
en "Mis postulaciones". El panel indica si el correo salió o si solo quedó el aviso en la plataforma (pasa cuando
Brevo no está configurado).

## 3.0. Versión 6: moderación con IA, portada de bienvenida y sin datos de prueba

- **Moderador con IA:** cuando un empleador publica o edita una oferta, primero se aplican reglas fijas (no cobrar al
  postulante, no discriminar) y señales de riesgo (datos bancarios, multinivel, «desde casa sin experiencia», sueldos
  irreales, enlaces sospechosos). Luego la IA (Claude Haiku, de Anthropic) evalúa claridad, coherencia, contenido
  inapropiado y fraude, y responde **aprobar** (se publica al instante), **revisar** (queda *Pendiente* y se avisa a los
  moderadores) o **rechazar** (el empleador ve el motivo). Si la IA aprueba pero hay señales de riesgo, va a revisión
  humana. Sin `ANTHROPIC_API_KEY`, o si la IA no responde, **nada se aprueba solo**: queda pendiente.
  El empleador ve el estado de cada oferta (Pendiente, Aprobada, Rechazada) en *Mis ofertas*. Código: `ofertas/moderacion_ia.py`.
- **Portada:** solo bienvenida con la foto, el nombre y los dos accesos. Las ofertas, filtros y ubicaciones se ven
  **solo después de ingresar**; un visitante que intenta abrirlas es enviado al ingreso con DNI.
- **Postulante:** si indicó su distrito, las ofertas se ordenan por cercanía (su distrito, su provincia, su región)
  y aparecen como «Cerca de ti». La página de cada oferta muestra los datos del empleador. El panel revisa cada minuto
  si hay ofertas nuevas y las muestra sin recargar.
- **Sin datos de prueba:** en cada despliegue, `python manage.py preparar_produccion` borra las ofertas, empresas y
  postulantes de ejemplo y crea o actualiza la cuenta `moderador` con la contraseña de `CLAVE_MODERADOR`.
  (Para practicar en tu computadora, `python manage.py cargar_ejemplos` sigue disponible.)

Variables nuevas en Render: `ANTHROPIC_API_KEY` (clave de console.anthropic.com; se paga por uso) y `CLAVE_MODERADOR`.

## 3.2. Funciones agregadas en la versión 5

- **Recuperar contraseña (empleador):** en "Ingreso con cuenta" → "¿Olvidaste tu contraseña?". Llega un enlace al correo
  que vale 2 horas. Si la cuenta no tiene correo o el envío no está activo, el moderador genera una **contraseña temporal**
  en *Moderación → Empleadores* (después de confirmar por teléfono que es el titular). El empleador puede cambiarla en
  "Mis ofertas → Cambiar contraseña". El correo ahora es obligatorio al crear una cuenta de empleador.
- **Avisos:** en el menú "Avisos" (con contador) llegan: nuevo postulante, cambio de estado de la postulación, oferta
  aprobada o rechazada, postulación retirada, corrección del moderador. Si el usuario tiene correo y Brevo está activo,
  también llegan por correo.
- **Retirar postulación:** en "Mis postulaciones". Se puede volver a postular mientras la oferta esté vigente.
- **El moderador edita ofertas:** *Moderación → Todas las ofertas → Editar* (o el botón en la página de la oferta).
  No cambia el estado, avisa al empleador y queda en la auditoría.
- **Encuesta de satisfacción:** 4 preguntas (satisfacción, facilidad, recomendación y comentario). Aparece como invitación
  en "Mis postulaciones" y "Mis ofertas", y en el pie de página. Los resultados alimentan el **indicador 11** en *Reportes*.
- **Ofertas simuladas:** 46 ofertas ficticias en 15 regiones, con empresas inventadas y marcadas como «Simulada».
  No llevan números de WhatsApp inventados (podrían ser de personas reales): el botón usa `WHATSAPP_DEMO`.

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

Son 113 pruebas, organizadas por historia de usuario (archivo `ofertas/tests.py`). Sirven como evidencia para la sección 5.8 y para el anexo del plan de pruebas.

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
