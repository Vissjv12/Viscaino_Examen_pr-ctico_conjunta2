
from datetime import datetime, timedelta, timezone
from jose import jwt
from jose.exceptions import JWTError

import os
from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise ValueError("La variable de entorno SECRET_KEY no está definida.")

ALGORITHM = "HS256"

def create_access_token(data: dict, expires_delta: timedelta = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def decode_token(token: str):
    try:
        decoded_jwt = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return decoded_jwt
    except JWTError as error:
        print(f"Error al decodificar el token: {error}")
        


if __name__ == "__main__":
    user_data = {"sub": "usuario123"}
    token = create_access_token(user_data)
    print(f"Token generado: {token}")
    decoded_data = decode_token(token)
    print(f"Datos decodificados: {decoded_data}")