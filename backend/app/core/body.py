"""Reading of request bodies with a size limit."""

from fastapi import HTTPException, Request


async def read_limited_body(request: Request, max_bytes: int, message: str) -> bytes:
    """The raw body, never holding more than the limit in memory. 413 above it."""
    declared = request.headers.get("content-length", "")
    if declared.isdecimal() and int(declared) > max_bytes:
        raise HTTPException(status_code=413, detail=message)
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > max_bytes:
            raise HTTPException(status_code=413, detail=message)
        data += chunk
    return bytes(data)


def content_type_of(request: Request) -> str:
    return request.headers.get("content-type", "").split(";")[0].strip().lower()
