"""Health-check route used to verify the application is up and responding."""
import json

from fastapi import APIRouter, Request

from app.api.patterns.response import ApiResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=ApiResponse)
async def health_check() -> ApiResponse:
    """Return a success envelope indicating the service is healthy."""
    return ApiResponse(status_code=200, message="healthy")

@router.post("/health2", response_model=ApiResponse)
async def health_check2(request: Request) -> ApiResponse:
    # 1. Lê o corpo da requisição (retorna um dicionário Python)
    dados = await request.json()

    # 2. Converte o dicionário para uma string JSON válida
    json_valido = json.dumps(dados, ensure_ascii=False)
    message = dados.get('data').get('message').get('conversation')

    print(f"Mensagem recebida: {message}")

    return ApiResponse(status_code=200, message="healthy")