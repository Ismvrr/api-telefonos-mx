#Modelo de datos para el telefono, utilizando pydantic para validar el formato
from pydantic import BaseModel, Field

class Solicitud(BaseModel):
#se define un field para establecer el minimo y maximo de caracteres
    telefono: str = Field(
        ..., example="525500112233", min_length=12, max_length=15
    )

#clase para agregar los usuarios que podran acceder a la api
class Usuario(BaseModel):
    usuario: str
    password: str
    rol: str 
    puede_token: bool
    puede_actualizar: bool
