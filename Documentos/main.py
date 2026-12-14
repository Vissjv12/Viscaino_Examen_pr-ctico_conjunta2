from typing import List, Optional
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

app = FastAPI(
    title = "Api Rest",
    description ="Api de ejemplo",
    version = "1.0.0"
)

class ProductoBase(BaseModel):
    nombre: str = Field(..., min_length= 5, max_length= 100, description="Nombre del producto")
    descripcion: Optional[str] = Field(None, min_length= 5, max_length= 500, description= "Descripcion del producto")
    precio: float = Field(..., gt=0, description="Precio mayor a 0")
    stock: int = Field(..., ge=0, description="Stock mayor o igual a 0")

    model_config = {
        "json_schema_extra": {
            "example": {
                "nombre": "Teclado",
                "descripcion": "Inalambrico",
                "precio": 10.5,
                "stock": 15
            }
        }
    }
class ProductoCrear(ProductoBase):pass
class Producto(ProductoBase):
    id: int = Field(..., description="Identificador unico")
base: List[Producto] = [

    Producto(id=1, nombre="Teclado", descripcion="Inalambrico", precio=10.5, stock=15),
    Producto(id=2, nombre="Mouse", descripcion="Inalambrico", precio=5.5, stock=10),

]
siguiente_id = 3

@app.get("/productos", response_model=List[Producto], status_code=status.HTTP_200_OK,
         tags=["Productos"],
         summary="Listar todos los productos"
         )
def obtener_productos():
    """Devuelve todos los productos"""
    return base

@app.get("/productos/{producto_id}", response_model=Producto, tags=["Productos"], summary="Obtener un producto por su ID")
def obtener_producto(producto_id: int):
    """Devuelve un producto por su ID"""
    for producto in base:
        if producto.id == producto_id:
            return producto
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")
