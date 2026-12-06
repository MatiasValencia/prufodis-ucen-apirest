# EVALUACIÓN 2 - Programación de Aplicaciones
## Backend y Django REST Framework

El siguiente es el repositorio que aloja el proyecto de API REST para la evaluación 2 de Programación de Aplicaciones.

### Clonar repositorio

Para clonar el repositorio, asegúrese de que Git esté instalado en su computador. De no ser así, puede descargarlo e instalarlo desde sus páginas oficiales.

Luego, en CMD o terminal, escriba:

```
git clone https://github.com/MatiasValencia/prufodis-ucen-apirest.git
```

Una vez realizado esto, diríjase a la carpeta donde está el proyecto. Debe llamarse "prufodis-ucen-apirest", y dentro de la carpeta está el proyecto mismo "prufodisucen".

### Verificar instalación de Python

Luego, verifique que Python esté instalado en su computador. Su versión de Python puede ser distinta, así que los comandos pueden cambiar. Verifique su versión probando estos siguientes ejemplos:
```
python3 --version
python --version
py --version
```

Si uno de ellos o todos funcionan, use esos comandos. Si no funciona, puede descargar Python desde sus páginas oficiales, e instalarlo.

### Verificar e instalar MySQL y herramientas

Luego, verifique que MySQL Community Server y MySQL Workbench estén instalados, de no ser así, puede instalarlos desde las páginas oficiales.

**IMPORTANTE:** Django 6.0 requiere MySQL 8.0.11 o posterior. TiDB Cloud ofrece compatibilidad con el protocolo MySQL, pero su compatibilidad con las funciones concretas que usa la aplicación debe validarse contra el clúster.

En MySQL Workbench, cree una nueva conexión llamada:
```
prufodisucen
```
Los nombres de usuario y contraseña, para este proyecto, van a ser "root" y "123456", respectivamente. Verifique la conexión haciendo clic en "Test Connection". Si todo resulta bien, puede apretar en OK para crear la conexión.

Dentro de la DB, debe aparecer el esquema "prufodis". De no ser así, créela haciendo clic derecho en el espacio de las esquemas, luego en "Create Schema", y asígnele el nombre "prufodis", y luego haga clic en OK.

### Instalar paquetes

Una vez dentro del proyecto en "prufodis-ucen-apirest/prufodisucen", abra una terminal. En Windows, haga clic en la barra de ruta del proyecto, y escriba "cmd", y luego presione Enter.

Después, en la terminal, ejecute:
```
pip install -r requirements.txt
```
Esto descargará e instalará todos los paquetes necesarios para que el proyecto funcione.

### Migrar modelos a la base y ejecutar proyecto

Luego, si las tablas dentro del esquema "prufodis" no están, en esa misma terminal, ejecute:
```
python3 manage.py makemigrations
python3 manage.py migrate
```
Esto creará las tablas en la base de datos.

### Crear superusuario

Para poder manejar los usuarios que van a usar el sistema, necesitará crear un superusuario. En la terminal, ejecute:

```
python3 manage.py createsuperuser
```

Luego, escriba el nombre que va a tener ese superusuario, seguido de un correo, y la contraseña. Tiene que escribir la contraseña dos veces.

### Levantar el proyecto

Y luego, para levantar el proyecto, ejecute:
```
python3 manage.py runserver
```
Esto le mostrará un link donde usted podrá acceder haciendo clic en él, mientras presiona Ctrl en su teclado. Usted deberá acceder a la interfaz de Django REST Framework.

Para administrar los usuarios, al lado de la dirección IP en el navegador, escriba "/admin". En el login, inserte las credenciales del superusuario. Ahí podrá agregar los usuarios.

### API para el frontend

El frontend consume la API a través del proxy `/api/*` de Vercel. Las rutas de sesión son:

| Método | Ruta | Uso |
| --- | --- | --- |
| `GET` | `/auth/csrf/` | Obtener el token CSRF antes de operaciones de escritura |
| `POST` | `/auth/bootstrap-admin/` | Recuperación temporal del primer superusuario; requiere token secreto en Render |
| `POST` | `/auth/login/` | Iniciar sesión con correo y contraseña |
| `POST` | `/auth/register/` | Crear cuenta pública; la primera es administradora y las siguientes son `consulta` |
| `GET` | `/auth/me/` | Consultar la sesión y el rol actuales |
| `POST` | `/auth/logout/` | Cerrar sesión |
| `POST` | `/auth/profile/` | Actualizar nombre, correo o contraseña propia |
| `GET` | `/auth/users/` | Listar cuentas (solo administradores) |
| `POST` | `/auth/users/` | Crear cuenta y perfil (solo administradores) |
| `PATCH` | `/auth/users/<id>/` | Editar datos, rol o contraseña de otra cuenta |
| `DELETE` | `/auth/users/<id>/` | Eliminar otra cuenta no-superusuario |

Las operaciones de dominio existentes permanecen en `/estudiantes/`, `/asignaturas/`, `/asistencia/`, `/evaluaciones/` y `/competencias/`. Los recursos de asignatura se listan en `/documentos-asignatura/?asignatura=<id>`, se crean y actualizan con `multipart/form-data` (`asignatura`, `nombre` y `archivo` para crear), se eliminan por ID y se descargan desde `/documentos-asignatura/<id>/descargar/`. PDF, formatos Office y OpenDocument, RTF, TXT y CSV están permitidos. Cualquier cuenta autenticada puede consultar y descargar; solo el profesor vinculado a la asignatura puede crear, editar o eliminar recursos. La API usa sesiones Django y `SessionAuthentication`; las peticiones de escritura deben incluir el encabezado `X-CSRFToken`. El usuario no puede enviar su propio rol al registrarse.

La primera cuenta creada cuando la base de datos aún está vacía recibe el rol `administrador`; los registros públicos posteriores reciben `consulta`. Los superusuarios existentes reciben un perfil `administrador` al iniciar sesión en el frontend si todavía no tenían perfil. El CRUD de `/auth/users/` solo admite administradores, actualiza tanto `auth.User` como su perfil `Usuario`, y no permite eliminar superusuarios ni editar/eliminar la cuenta de la sesión actual.

### Ejecutar las pruebas automatizadas

Las apps `prufodis` y `prufodis_usuarios` usan `django.test.TestCase` y el cliente de Django REST Framework. Ejecuta todos los casos con:

```
python manage.py test prufodis prufodis_usuarios
```

El runner crea y elimina una base de datos de prueba; no uses una base de datos de producción para ejecutar pruebas. Configura la conexión MySQL de desarrollo de la misma forma que para Django (`prufodis/my.cnf` o las variables `MYSQL_HOST`, `MYSQL_DATABASE`, `MYSQL_USER` y `MYSQL_PASSWORD`). Las pruebas verifican validaciones de campos y límites, relaciones y archivos, operaciones de los endpoints, sesiones/CSRF, y permisos por rol y asignatura; también cubren entradas inválidas y las denegaciones esperadas.

#### Recuperar un superusuario sin Render Shell

Usa este procedimiento solo si una consulta a `auth_user` confirma que no existe ningún superusuario en la base de producción. Despliega primero este backend y configura el **Build Command** de Render como `pip install -r requirements.txt && python manage.py collectstatic --no-input`.

1. En **Render > servicio web > Environment**, agrega `DJANGO_ADMIN_BOOTSTRAP_TOKEN` con un valor aleatorio de al menos 32 caracteres. Puedes generarlo localmente con `python -c "import secrets; print(secrets.token_urlsafe(48))"`. No lo compartas ni lo guardes en el repositorio.
2. Desde una copia local del repositorio backend, ejecuta `python scripts/bootstrap_admin.py`. El script solicita el token, correo y contraseña sin mostrar el token ni la contraseña. `PRUFODIS_API_URL` puede usarse para apuntar a otra URL; por defecto usa el servicio de producción.
3. Si responde que el superusuario fue creado, elimina `DJANGO_ADMIN_BOOTSTRAP_TOKEN` de Render y vuelve a desplegar. La ruta devuelve `404` si la variable no está configurada y rechaza la creación si ya existe un superusuario.
4. Inicia sesión en el frontend con el correo y la contraseña que ingresaste.

La ruta requiere CSRF, valida la contraseña con las reglas de Django, evita correos duplicados y crea el perfil con rol `administrador`. No habilites este mecanismo si no puedes quitar luego el token temporal.

### Desplegar en Render usando MySQL externo

El servicio web de Render no ejecuta un servidor MySQL local. Para conservar MySQL, crea una base de datos en un proveedor externo que permita conexiones TCP desde Render. Crea una base y un usuario dedicados para la aplicación (no uses el usuario administrador), y revisa si el proveedor requiere TLS o una lista de IPs permitidas. Si restringe las IPs de origen, consulta los rangos de salida del servicio en Render, en **Connect > Outbound**.

En **Render > servicio web > Environment**, configura:

| Variable | Valor |
| --- | --- |
| `MYSQL_HOST` | Host de conexión indicado por el proveedor, sin `https://` |
| `MYSQL_PORT` | Puerto MySQL indicado por el proveedor (normalmente `3306`) |
| `MYSQL_DATABASE` | Nombre de la base de datos |
| `MYSQL_USER` | Usuario dedicado para esta aplicación |
| `MYSQL_PASSWORD` | Contraseña de ese usuario |
| `DJANGO_SECRET_KEY` | Secreto nuevo y aleatorio; usa **Generate** en Render |
| `DJANGO_DEBUG` | `false` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Orígenes HTTPS de Vercel separados por comas |

`RENDER_EXTERNAL_HOSTNAME` se agrega automáticamente a `ALLOWED_HOSTS`. Si usas un dominio propio, puedes agregarlo en `DJANGO_ALLOWED_HOSTS`, separado por comas. Si el proveedor entrega un certificado CA para TLS, guárdalo como archivo secreto en Render y establece `MYSQL_SSL_CA` con la ruta de ese archivo.

Incluye el dominio de producción de Vercel (por ejemplo, `https://tu-app.vercel.app`) en `DJANGO_CSRF_TRUSTED_ORIGINS`. Para desarrollo local con el proxy de Vite, agrega también `http://localhost:5173`. No agregues rutas ni barras finales a esos orígenes.

En la configuración del servicio, usa `pip install -r requirements.txt && python manage.py collectstatic --no-input` como **Build Command** y `python -m gunicorn prufodisucen.wsgi:application --bind 0.0.0.0:$PORT` como **Start Command**. Después del primer despliegue, ejecuta `python manage.py migrate` desde el Shell del servicio para crear las tablas. Para administrar usuarios, ejecuta también `python manage.py createsuperuser`.

No agregues las credenciales externas a `prufodis/my.cnf` ni al repositorio. La configuración actual de ese archivo se conserva para desarrollo local; en Render, la aplicación exige las variables MySQL y no intentará conectarse al socket local.
