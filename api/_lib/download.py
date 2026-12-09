"""Resposta de download com nome de arquivo seguro (ASCII + UTF-8 pelo RFC 5987)."""

import re
import unicodedata
from urllib.parse import quote

from fastapi import Response


def resposta_download(conteudo: bytes | str, nome: str, media_type: str, cabecalhos: dict | None = None) -> Response:
    nome_ascii = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode("ascii")
    nome_ascii = re.sub(r'[^A-Za-z0-9._ ()-]', "_", nome_ascii) or "arquivo"
    return Response(
        content=conteudo,
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename=\"{nome_ascii}\"; filename*=UTF-8''{quote(nome)}",
            **(cabecalhos or {}),
        },
    )
