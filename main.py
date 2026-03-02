from fastapi import FastAPI, Depends, HTTPException
from db import get_db
from models import Solicitud

app = FastAPI(title="Consulta de número telefónico",
                description="""
API para validar números telefónicos.

    Funcionalidad
- Valida que el número pertenezca a México (prefijo 52)
- Busca el número dentro de rangos oficiales
- Devuelve zona, modalidad y razón social
""",
    version="1.0.0"
            )


@app.post("/telefono",
        summary="Buscar número telefónico"
        )

def buscar(
    data: Solicitud,
    db=Depends(get_db)
):
#se obtiene el numero de telefono del request
    telefono = data.telefono 

#validacion si es de México o no
    if not telefono.startswith("52"):
        raise HTTPException(status_code=400, detail="Este número de telefono no pertenece a México")

#Extraer los 10 digitos del numero de telefono para buscarlo entre 2 rangos en la bd
    prefijo = telefono[2:]
    prefijo  = int(prefijo) 

#Consulta a la base de datos para obtener la información del numero de telefono
    cursor = db.cursor(dictionary=True)
    
    query = """
        SELECT zona, modalidad, razon_social
        FROM numeraciones
        WHERE %s BETWEEN numeracion_inicial AND numeracion_final
        LIMIT 1;
    """
#Ejecutar la consulta con el prefijo como parametro
    cursor.execute(query, (prefijo,))
    resultado = cursor.fetchone()
    cursor.close()

# Mensaje si no se encuentra el numero en algun rango de la bd
    if not resultado:
        return {
            "telefono": telefono,
            "mensaje": "Número no encontrado en ningún rango"
        }
#Si encuentra el numero, se devuelve la información requerida
    return {
        "telefono": telefono,
        "zona": resultado["zona"],
        "modalidad": resultado["modalidad"],
        "razon_social": resultado["razon_social"]
    }