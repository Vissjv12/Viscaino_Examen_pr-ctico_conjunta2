import bcrypt

def get_pass_hash(password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt) 
    return hashed.decode("utf-8")

def verify_pass(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))

if __name__ == "__main__":
    pass_original = "123450"

    hashed = get_pass_hash(pass_original)
    print(f"generado: {hashed}")

    is_valid = verify_pass("123", hashed)
    print(f"es valido: {is_valid}")

