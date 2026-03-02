# API de Consulta de Números Telefónicos

API desarrollada con FastAPI para validar números telefónicos mexicanos y consultar información como zona,
modalidad y razón social a partir de rangos oficiales almacenados en una base de datos MySQL.

Este proyecto corresponde a una primera versión funcional (v1.0).


## Funcionalidades

- Valida que el número telefónico pertenezca a México (prefijo 52)
- Extrae el prefijo del número para búsqueda
- Consulta el número dentro de rangos oficiales
- Devuelve:
  - Zona
  - Modalidad
  - Razón social
- Manejo de errores cuando el número no es válido o no se encuentra


## Tecnologías utilizadas

- Python 3.10+
- FastAPI
- MySQL
- Pydantic
- Uvicorn

## Estructura del proyecto
```text
api-telefonos-mx/
├── main.py # Punto de entrada de la API
├── db.py # Conexión a la base de datos
├── models.py # Modelos Pydantic
├── requirements.txt
├── .gitignore
└── README.md
```

## Instalación

1. Clonar el repositorio
```bash
git clone https://github.com/usuario/consulta-telefonos-api.git
cd consulta-telefonos-api
```

2. Crear entorno virtual (Opcional)
```bash
python -m venv venv
#En Linux / Mac:
source venv/bin/activate
#En Windows:
venv\Scripts\activate        
```
3. Instalar dependecias
```bash
pip install -r requirements.txt 
```

## Configuración de la base de datos
La API utiliza MySQL y requiere una base de datos llamada `telefonos`
con una tabla `numeraciones` que contenga los siguientes campos:

- numeracion_inicial
- numeracion_final
- zona
- modalidad
- razon_social

Nota: Configura las credenciales en el archivo `db.py`.

## Ejecución
```bash
uvicorn main:app --reload
```

## Ejemplo de uso
### Ejemplo de petición
```json
Endpoint: POST `/telefono`

{
  "telefono": "525500112233"
}
```

## Respuesta Exitosa
```json
{
  "telefono": "525500112233",
  "zona": "4",
  "modalidad": "CPP",
  "razon_social": "RADIOMOVIL DIPSA, S.A. DE C.V."
}
```

## Respuesta cuando no se encuentra el número
```json
{
  "telefono": "525500112233",
  "mensaje": "Número no encontrado en ningún rango"
}
```

## Respuesta de error (número no mexicano)
```json
{
  "detail": "Este número de telefono no pertenece a México"
}
```

## Versión
v1.0

## Autor
Ismael Ramírez Hernández
