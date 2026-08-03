from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.exceptions import TemplateAlreadyExistsError, TemplateNotFoundError, TemplateVersionNotFoundError

from app.api.routers.template import router as template_router
from app.api.routers.documents import router as documents_router

app = FastAPI(
    title="Document Service",
)

app.include_router(template_router)
app.include_router(documents_router)


@app.exception_handler(TemplateAlreadyExistsError)
async def template_conflict(_: Request, error: TemplateAlreadyExistsError):
    return JSONResponse(status_code=409, content={"detail": str(error)})


@app.exception_handler(TemplateNotFoundError)
@app.exception_handler(TemplateVersionNotFoundError)
async def not_found(_: Request, error: Exception):
    return JSONResponse(status_code=404, content={"detail": str(error)})
