# Trabaja+ · Plataforma de empleo para jóvenes de Puno

Prototipo funcional del proyecto "Plan de construcción de un software de servicio público en el Perú: Trabaja+"
(Sistemas Administrativos I, UNA Puno, 2026).

Reúne en un solo lugar las ofertas de empleo y prácticas que hoy están dispersas en grupos de Facebook,
WhatsApp, páginas web y avisos físicos (por ejemplo, frente a la riel). Cada oferta se revisa antes de publicarse.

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

## 2. Cuentas de prueba

Contraseña para todas: `TrabajaMas2026`

| Rol | Usuario |
|---|---|
| Moderador (servidor del MTPE) | `moderador` |
| Empleador (Hostal Kantuta Andina) | `empresa1@demo.trabajamas` |
| Empleador (Ferretería El Altiplánico) | `empresa4@demo.trabajamas` |
| Joven (Luz Mamani) | `luz@ejemplo.pe` o `951100201` |
| Joven (José Quispe) | `951100202` |

Las empresas, jóvenes y ofertas de ejemplo son **ficticias** y aparecen marcadas como "Ejemplo".
Para borrarlas y volver a cargarlas: `python manage.py cargar_ejemplos --borrar`

## 3. Recorrido sugerido para la demostración

1. Sin iniciar sesión: portada, buscar ofertas, filtrar por zona, rubro o tipo (empleo o práctica).
2. Crear una cuenta de joven con WhatsApp, completar el perfil, ver el CV y descargarlo en PDF.
3. Postular a una oferta y ver el estado en "Mis postulaciones".
4. Ingresar como empleador, publicar una oferta (queda "En revisión"), ver postulantes y cambiar su estado.
5. Ingresar como moderador: aprobar la oferta, verificar una empresa, atender un reporte,
   registrar una oferta vista en Facebook o en un aviso de la riel, ver indicadores, descargar el reporte y revisar la auditoría.
6. Volver como joven: el estado de la postulación cambió y el historial muestra quién y cuándo.

## 4. Qué cubre (historias de usuario del plan)

| N.° | Historia | Dónde está |
|---|---|---|
| RF1 | Crear cuenta con correo o WhatsApp y aceptar el consentimiento de datos | Crear cuenta / Ingresar |
| RF2 | Completar perfil y generar CV descargable | Mi perfil → Ver y descargar mi CV |
| RF3 | Buscar ofertas por zona, rubro y tipo de contrato | Ofertas |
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

Son 21 pruebas, organizadas por historia de usuario (archivo `ofertas/tests.py`). Sirven como evidencia para la sección 5.8 y para el anexo del plan de pruebas.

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
- Quedan para la versión 2: chat interno, recomendaciones automáticas, app móvil propia y conexión con RENIEC, SUNAT o Empleos Perú.
