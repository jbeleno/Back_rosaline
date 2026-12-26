from fastapi import APIRouter

rutas = APIRouter(tags=["Sistema"])

SERVICIO = "backend-tienda"


@rutas.get("/", summary="Información del API", response_description="Información básica del servicio")
def root():  # type: ignore[no-untyped-def]
    """
    Endpoint raíz para verificar que el servidor está funcionando.

    Retorna información básica sobre el API y enlaces a la documentación.
    """
    return {
        "status": "ok",
        "message": "API funcionando correctamente",
        "service": SERVICIO,
        "docs": "/docs",
        "health": "/health",
    }


@rutas.get("/health", summary="Health Check", response_description="Estado de salud del servicio")
def health_check():  # type: ignore[no-untyped-def]
    """
    Endpoint de health check para monitoreo.

    Útil para verificar que el servicio está en funcionamiento.
    """
    return {"status": "healthy", "service": SERVICIO}
