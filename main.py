from fastapi import FastAPI, Depends, HTTPException, Header, Request, UploadFile, File
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from db import get_db
from models import Solicitud, Usuario
import secrets, string, csv, io, base64

app = FastAPI(title="API Consulta de número telefónico", version="1.0.0")

templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")

security = HTTPBasic()

# --- FUNCIÓN ANTI-BUGS PARA BOOLEANOS DE MYSQL ---
def tiene_permiso(valor):
    if isinstance(valor, str):
        return valor.lower() in ('1', 'true', 't', 'yes', 'y')
    return bool(valor)

# --- AUTENTICACIÓN Y ROLES GRANULARES ---
@app.post("/login", tags=["Login"])
def login(credentials: HTTPBasicCredentials = Depends(security), db=Depends(get_db)):
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT usuario, rol, puede_token, puede_actualizar FROM usuarios WHERE usuario=%s AND password=%s",
        (credentials.username, credentials.password))
    user = cursor.fetchone()
    cursor.close()

    if not user:
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")

    return {"status": "success", "usuario": user["usuario"], "rol": user["rol"], "puede_token": user["puede_token"], "puede_actualizar": user["puede_actualizar"]}

def obtener_usuario_actual(credentials: HTTPBasicCredentials = Depends(security), db=Depends(get_db)):
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM usuarios WHERE usuario=%s AND password=%s", (credentials.username, credentials.password))
    user = cursor.fetchone()
    cursor.close()

    if not user:
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")
    return user

def verificar_admin(usuario=Depends(obtener_usuario_actual)):
    if usuario["rol"] != "admin":
        raise HTTPException(status_code=403, detail="No tienes permisos de administrador general")
    return usuario

# --- RESTRICCIONES ESTRICTAS ---
def verificar_permiso_token(usuario=Depends(obtener_usuario_actual)):
    if not tiene_permiso(usuario.get("puede_token")):
        raise HTTPException(status_code=403, detail="Permiso denegado: No tienes autorización para generar o eliminar tokens.")
    return usuario

def verificar_permiso_actualizar(usuario=Depends(obtener_usuario_actual)):
    if not tiene_permiso(usuario.get("puede_actualizar")):
        raise HTTPException(status_code=403, detail="Permiso denegado: No tienes autorización para cargar archivos CSV a la base de datos.")
    return usuario


# --- GESTIÓN DE USUARIOS ---
#endpoint para listar usuarios
@app.get("/admin/usuarios", tags=["Admin"])
def listar_usuarios(admin=Depends(verificar_admin), db=Depends(get_db)):
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT id, usuario, rol, puede_token, puede_actualizar FROM usuarios")
    usuarios = cursor.fetchall()
    cursor.close()
    return usuarios

#endpoint para crear usuario
@app.post("/admin/registro", tags=["Admin"])  
def crear_usuario(user: Usuario, admin=Depends(verificar_admin), db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("INSERT INTO usuarios (usuario,password,rol,puede_token,puede_actualizar) VALUES (%s,%s,%s,%s,%s)",
        (user.usuario, user.password, user.rol, user.puede_token, user.puede_actualizar))
    db.commit()
    cursor.close()
    return {"status":"success", "mensaje":"Usuario creado"}

#endpoint para actualizar usuario
@app.put("/admin/usuarios/{id}", tags=["Admin"])
def actualizar_usuario(id: int, user: Usuario, admin=Depends(verificar_admin), db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("UPDATE usuarios SET usuario=%s, password=%s, rol=%s, puede_token=%s, puede_actualizar=%s WHERE id=%s", 
        (user.usuario, user.password, user.rol, user.puede_token, user.puede_actualizar, id))
    db.commit()
    cursor.close()
    return {"mensaje": "Usuario actualizado"}

#endpoint para eliminar usuario
@app.delete("/admin/usuarios/{id}", tags=["Admin"])
def eliminar_usuario(id: int, admin=Depends(verificar_admin), db=Depends(get_db)):
    cursor = db.cursor()
    try:
#Primero eliminamos todos los tokens asociados a este usuario
        cursor.execute("DELETE FROM tokens WHERE usuario_id=%s", (id,))
# Después eliminamos al usuario de forma segura
        cursor.execute("DELETE FROM usuarios WHERE id=%s", (id,))
        db.commit()
        return {"mensaje": "Usuario eliminado"}
    except Exception as e:
        db.rollback() # Si algo falla, deshacemos los cambios
        raise HTTPException(status_code=500, detail=f"Error de base de datos: {str(e)}")
    finally:
        cursor.close()

# --- GESTIÓN DE TOKENS ---
def generar_token():
    caracteres = string.ascii_letters + string.digits
    return ''.join(secrets.choice(caracteres) for _ in range(25))

#endpoint para listar tokens
@app.get("/admin/tokens", tags=["Admin"])
def listar_tokens(admin=Depends(verificar_permiso_token), db=Depends(get_db)):
    cursor = db.cursor(dictionary=True)
    
    # Hacemos un doble JOIN para traer el nombre del dueño y el nombre del creador
    query = """
        SELECT 
            t.id, 
            t.token, 
            t.activo, 
            u_prop.usuario AS propietario,
            u_cread.usuario AS creador
        FROM tokens t
        JOIN usuarios u_prop ON t.usuario_id = u_prop.id
        LEFT JOIN usuarios u_cread ON t.asignado_por = u_cread.id
    """  
    cursor.execute(query)
    tokens = cursor.fetchall()
    cursor.close()
    return tokens

#endpoint para generar token
@app.post("/admin/generar-token", tags=["Admin"])
def crear_token(usuario_id: int, admin=Depends(verificar_permiso_token), db=Depends(get_db)):
    token = generar_token()
    cursor = db.cursor()
    cursor.execute("INSERT INTO tokens (token,usuario_id,asignado_por) VALUES (%s,%s,%s)", (token, usuario_id, admin["id"]))
    db.commit()
    cursor.close()
    return {"status":"success", "token":token}

#endpoint para eliminar token
@app.delete("/admin/tokens/{id}", tags=["Admin"])
def eliminar_token(id: int, admin=Depends(verificar_permiso_token), db=Depends(get_db)):
    cursor=db.cursor()
    cursor.execute("DELETE FROM tokens WHERE id=%s", (id,))
    db.commit()
    cursor.close()
    return {"mensaje":"Token eliminado"}

#endponnt para cambiar el estado del token (activo/inactivo)
@app.put("/admin/estado-token", tags=["Admin"])
def cambiar_estado_token(token: str, activo: bool, admin=Depends(verificar_permiso_token), db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute("UPDATE tokens SET activo=%s WHERE token=%s",(activo, token))
    db.commit()
    cursor.close()
    return {"status": "success"}


# --- 5. ACTUALIZAR BD CSV (Protegida) ---
@app.post("/admin/actualizar-bd", tags=["Admin"])
async def actualizar_bd(file: UploadFile = File(...), admin=Depends(verificar_permiso_actualizar), db=Depends(get_db)):
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="El archivo debe ser formato CSV")
    
    try:
        content = await file.read()
        decoded = content.decode('utf-8')
        reader = csv.reader(io.StringIO(decoded))
        next(reader)  # Saltar el encabezado
        cursor = db.cursor()
        for row in reader:
            cursor.execute(
                """
                INSERT INTO numeraciones
                (zona, numeracion_inicial, numeracion_final, ocupacion, modalidad, proveedor, fecha_asignacion)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                row
            )
        db.commit()
        cursor.close()
        return {"status": "success", "mensaje": "Base de datos telefónica actualizada correctamente."}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error al procesar el CSV: {str(e)}")


#endpoint para buscar el numero telefonico
@app.post("/telefono", summary="Buscar número telefónico", tags=["Validacion"])
def buscar(data: Solicitud, token: str = Header(...), authorization: str = Header(None), db=Depends(get_db)):
    
 # Abrimos un cursor exclusivamente para validar el token
    cursor_token = db.cursor(dictionary=True)
    cursor_token.execute("SELECT t.activo, u.usuario FROM tokens t JOIN usuarios u ON t.usuario_id = u.id WHERE t.token=%s", (token,))
    resultado = cursor_token.fetchone()
    cursor_token.close() 

    if not resultado:
        raise HTTPException(status_code=401, detail="Token inválido o no existe")
    if not resultado["activo"]:
        raise HTTPException(status_code=403, detail="Este token está desactivado")
        
#validacion para evitar que un usuario use un token que no le pertenece
    if authorization and authorization.startswith("Basic "):
        try:
            import base64
            decoded = base64.b64decode(authorization[6:]).decode("utf-8")
            username, _ = decoded.split(":", 1)
            if resultado["usuario"] != username:
                raise HTTPException(status_code=403, detail=f"Seguridad: Este token le pertenece a '{resultado['usuario']}'. No puedes utilizarlo.")
        except HTTPException:
            raise
        except Exception:
            pass 

# verificacion de que el celular pertenezca a Mexico
    telefono = data.telefono 
    if not telefono.startswith("52"):
        return {"status" : "success", "data": {"statuscode": "03", "telefono": telefono, "mensaje": "Telefono perteneciente a otro país"}}

    prefijo = int(telefono[2:])
    
#Abrimos un nuevo cursor para la búsqueda del número
    cursor_tel = db.cursor(dictionary=True)
    query = """
        SELECT zona, modalidad, proveedor
        FROM numeraciones
        WHERE numeracion_inicial <= %s
        AND numeracion_final >= %s
        LIMIT 1;
    """
    cursor_tel.execute(query, (prefijo,prefijo))
    info_tel = cursor_tel.fetchone()
    cursor_tel.close()

    if not info_tel:
        return {"status": "success", "data": {"statuscode": "02", "telefono": telefono, "mensaje": "Número invalido"}}

    tipo = "Móvil" if info_tel["modalidad"] in ("MPP", "CPP") else "Fijo"
    return {
        "status": "success",
        "data": {
            "statuscode": "01",
            "telefono": telefono,
            "zona": info_tel["zona"],
            "modalidad": info_tel["modalidad"],
            "tipo": tipo,
            "Proveedor": info_tel["proveedor"]
        }
    }


# --- RUTAS FRONTEND ---
@app.get("/", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})

# --- 7. TOKENS DEL USUARIO (Vista para Clientes) ---
@app.get("/mis-tokens", tags=["Usuario"])
def obtener_mis_tokens(usuario=Depends(obtener_usuario_actual), db=Depends(get_db)):
    cursor = db.cursor(dictionary=True)
    # Buscamos solo los tokens donde el usuario_id coincida con el usuario logueado
    cursor.execute("SELECT token, activo FROM tokens WHERE usuario_id=%s", (usuario["id"],))
    mis_tokens = cursor.fetchall()
    cursor.close()
    return mis_tokens