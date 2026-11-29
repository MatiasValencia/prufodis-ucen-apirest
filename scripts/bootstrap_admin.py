import getpass
import json
import os
import sys
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, Request, build_opener


api_url = os.environ.get(
    "PRUFODIS_API_URL",
    "https://prufodis-ucen-apirest.onrender.com",
).rstrip("/")
email = input("Correo del superusuario: ").strip()
password = getpass.getpass("Nueva contraseña: ")
password_confirmation = getpass.getpass("Confirma la contraseña: ")
token = getpass.getpass("Token temporal configurado en Render: ")
first_name = input("Nombre (opcional): ").strip()
last_name = input("Apellido (opcional): ").strip()

if password != password_confirmation:
    sys.exit("Las contraseñas no coinciden.")
if len(token) < 32:
    sys.exit("El token debe tener al menos 32 caracteres.")

opener = build_opener(HTTPCookieProcessor(CookieJar()))
csrf_request = Request(f"{api_url}/auth/csrf/")
try:
    with opener.open(csrf_request) as response:
        csrf_data = json.loads(response.read())

    payload = json.dumps({
        "email": email,
        "password": password,
        "firstName": first_name,
        "lastName": last_name,
    }).encode()
    bootstrap_request = Request(
        f"{api_url}/auth/bootstrap-admin/",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "X-CSRFToken": csrf_data["csrfToken"],
            "X-Admin-Bootstrap-Token": token,
            "Referer": f"{api_url}/",
        },
        method="POST",
    )
    with opener.open(bootstrap_request) as response:
        result = json.loads(response.read())
        print(f"Superusuario creado: {result['email']} (rol {result['role']}).")
except HTTPError as error:
    message = error.read().decode("utf-8", errors="replace")
    sys.exit(f"El backend rechazó la operación (HTTP {error.code}): {message}")
except URLError as error:
    sys.exit(f"No se pudo conectar con el backend: {error.reason}")
