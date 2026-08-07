from fastapi import FastAPI, HTTPException, Query, Depends, status
from fastapi.openapi.docs import (
    get_swagger_ui_html,
    get_swagger_ui_oauth2_redirect_html,
)
from fastapi.responses import HTMLResponse
from fastapi.security import APIKeyHeader
from datetime import datetime
from pydantic import BaseModel
from typing import List
import hmac
import os

from chamaia_consultaPaciente import router as pessoa_fisica_router
from db import get_connection

app = FastAPI(title="API Consulta OS IRIS", docs_url=None)
app.include_router(pessoa_fisica_router)


@app.get("/docs", include_in_schema=False)
def custom_swagger_ui_html():
    response = get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - Swagger UI",
        oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
        init_oauth=app.swagger_ui_init_oauth,
        swagger_ui_parameters=app.swagger_ui_parameters,
    )
    html = response.body.decode("utf-8").replace(
        "</head>",
        """
        <style>
            .swagger-ui .info a[href$="/openapi.json"] {
                display: none;
            }
        </style>
        </head>
        """,
    )
    return HTMLResponse(content=html)


@app.get(app.swagger_ui_oauth2_redirect_url, include_in_schema=False)
def swagger_ui_redirect():
    return get_swagger_ui_oauth2_redirect_html()

API_KEY = os.getenv("API_KEY", "").strip()
API_KEY_NAME = "X-API-Key"

api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)


def validar_api_key(api_key: str = Depends(api_key_header)):
    if not API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API Key nao configurada no servidor."
        )

    if not api_key or not hmac.compare_digest(api_key, API_KEY):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API Key inválida ou não informada"
        )


def validar_data(data_texto: str):
    try:
        datetime.strptime(data_texto, "%Y-%m-%d")
        return data_texto
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Formato de data inválido. Use YYYY-MM-DD"
        )


def consultar_os(data_inicio, data_fim, conselho):
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        query_conselho = """
            SELECT TOP 1 tso.SolicitanteId->ConselhoNumeroEstado
            FROM dado.TblSolicitanteOs tso
            WHERE tso.SolicitanteId->ConselhoNumeroEstado = ?
        """

        cursor.execute(query_conselho, (conselho,))
        conselho_existe = cursor.fetchone()

        if not conselho_existe:
            return {
                "sucesso": False,
                "mensagem": "Conselho não localizado.",
                "parametros": {
                    "data_inicio": data_inicio,
                    "data_fim": data_fim,
                    "conselho": conselho
                },
                "quantidade": 0,
                "dados": []
            }

        query = """
            SELECT
                toc.Os->CodigoOs AS CodigoOs,
                TO_CHAR(toc.Os->"Data", 'YYYY-MM-DD') AS Data,
                tso.SolicitanteId->ConselhoNumeroEstado AS ConselhoNumeroEstado,
                tso.SolicitanteId->PessoaFisica->Nome AS Nome,
                SUM(toc.ValorBrutoFatura + toc.ValorBrutoBalcao) AS ValorTotal
            FROM dado.TblOsCobranca toc
            LEFT JOIN dado.TblSolicitanteOs tso ON tso.OsId = toc.Os
            WHERE toc.Os->"Data" BETWEEN TO_DATE(?, 'YYYY-MM-DD') AND TO_DATE(?, 'YYYY-MM-DD')
              AND tso.SolicitanteId->ConselhoNumeroEstado = ?
            GROUP BY
                toc.Os->CodigoOs,
                TO_CHAR(toc.Os->"Data", 'YYYY-MM-DD'),
                tso.SolicitanteId->ConselhoNumeroEstado,
                tso.SolicitanteId->PessoaFisica->Nome
            ORDER BY CodigoOs
        """

        cursor.execute(query, (data_inicio, data_fim, conselho))

        colunas = [desc[0] for desc in cursor.description]
        resultados = [dict(zip(colunas, row)) for row in cursor.fetchall()]

        if len(resultados) == 0:
            return {
                "sucesso": False,
                "mensagem": "Sem registros no período.",
                "parametros": {
                    "data_inicio": data_inicio,
                    "data_fim": data_fim,
                    "conselho": conselho
                },
                "quantidade": 0,
                "dados": []
            }

        return {
            "sucesso": True,
            "mensagem": "Consulta realizada com sucesso.",
            "parametros": {
                "data_inicio": data_inicio,
                "data_fim": data_fim,
                "conselho": conselho
            },
            "quantidade": len(resultados),
            "dados": resultados
        }

    except Exception as e:
        return {
            "sucesso": False,
            "mensagem": "Erro ao processar consulta.",
            "erro_tecnico": str(e)
        }

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def consulta_os_convenio(data_inicio, data_fim, fonte_pagadora_ids):
    conn = None
    cursor = None

    try:
        if not isinstance(fonte_pagadora_ids, list) or len(fonte_pagadora_ids) == 0:
            return {
                "sucesso": False,
                "mensagem": "Informe ao menos um código em fonte_pagadora_ids.",
                "parametros": {
                    "data_inicio": data_inicio,
                    "data_fim": data_fim,
                    "fonte_pagadora_ids": fonte_pagadora_ids
                },
                "quantidade": 0,
                "dados": []
            }

        conn = get_connection()
        cursor = conn.cursor()

        placeholders = ", ".join(["?"] * len(fonte_pagadora_ids))

        query = f"""
            SELECT
                toc.Os->CodigoOs AS CodigoOs,
                TO_CHAR(toc.Os->"Data", 'YYYY-MM-DD') AS Data,
                toc.FontePagadora AS FontePagadora,
                toc.FontePagadora->Descricao AS Descricao,
                SUM(toc.ValorBrutoFatura + toc.ValorBrutoBalcao) AS ValorTotal
            FROM dado.TblOsCobranca toc
            LEFT JOIN dado.TblSolicitanteOs tso ON tso.OsId = toc.Os
            WHERE toc.Os->"Data" BETWEEN TO_DATE(?, 'YYYY-MM-DD') AND TO_DATE(?, 'YYYY-MM-DD')
              AND toc.FontePagadora IN ({placeholders})
            GROUP BY
                toc.Os->CodigoOs,
                TO_CHAR(toc.Os->"Data", 'YYYY-MM-DD'),
                toc.FontePagadora,
                toc.FontePagadora->Descricao
            ORDER BY CodigoOs
        """

        parametros = [data_inicio, data_fim] + fonte_pagadora_ids
        cursor.execute(query, parametros)

        colunas = [desc[0] for desc in cursor.description]
        resultados = [dict(zip(colunas, row)) for row in cursor.fetchall()]

        if len(resultados) == 0:
            return {
                "sucesso": False,
                "mensagem": "Sem registros no período para os convênios informados.",
                "parametros": {
                    "data_inicio": data_inicio,
                    "data_fim": data_fim,
                    "fonte_pagadora_ids": fonte_pagadora_ids
                },
                "quantidade": 0,
                "dados": []
            }

        return {
            "sucesso": True,
            "mensagem": "Consulta realizada com sucesso.",
            "parametros": {
                "data_inicio": data_inicio,
                "data_fim": data_fim,
                "fonte_pagadora_ids": fonte_pagadora_ids
            },
            "quantidade": len(resultados),
            "dados": resultados
        }

    except Exception as e:
        return {
            "sucesso": False,
            "mensagem": "Erro ao processar consulta.",
            "erro_tecnico": str(e)
        }

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


class ConsultaOsConvenioRequest(BaseModel):
    data_inicio: str
    data_fim: str
    fonte_pagadora_ids: List[int]


@app.get("/os", tags=["CRM"])
def get_os(
    data_inicio: str = Query(...),
    data_fim: str = Query(...),
    conselho: str = Query(...),
    api_key: str = Depends(validar_api_key)
):
    data_inicio = validar_data(data_inicio)
    data_fim = validar_data(data_fim)

    return consultar_os(data_inicio, data_fim, conselho)


@app.get("/os/convenio", tags=["CRM"])
def get_os_convenio_get(
    data_inicio: str = Query(...),
    data_fim: str = Query(...),
    fonte_pagadora_ids: List[int] = Query(...),
    api_key: str = Depends(validar_api_key)
):
    data_inicio = validar_data(data_inicio)
    data_fim = validar_data(data_fim)

    return consulta_os_convenio(
        data_inicio=data_inicio,
        data_fim=data_fim,
        fonte_pagadora_ids=fonte_pagadora_ids
    )
