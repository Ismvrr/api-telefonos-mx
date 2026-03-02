#Conexion a la base de datos mediante yield paara usarlo como un generador y asi cerrar la conexion despues de usarla
import mysql.connector

def get_db():
    conn = mysql.connector.connect(
        host="localhost", user="root", password="root", database="telefonos"
    )
    try:
        yield conn
    finally:
        conn.close()