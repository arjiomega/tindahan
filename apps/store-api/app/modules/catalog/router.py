from fastapi import APIRouter

router = APIRouter(prefix="/items", tags=["catalog"])


@router.get("")
async def list_products():
    pass


@router.get("/{id}")
async def get_product():
    pass


@router.post("")
async def create_product():
    pass


@router.patch("/{id}")
async def update_product():
    pass
