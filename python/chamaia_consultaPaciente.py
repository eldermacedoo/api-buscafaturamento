from datetime import datetime
import hmac
import os
import re
import time
from typing import Optional

from fastapi import APIRouter, Depends, FastAPI, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from db import get_connection


BEARER_TOKEN = os.getenv("BEARER_TOKEN", "").strip()
CPF_FORMATO = re.compile(r"^(\d{11}|\d{3}\.\d{3}\.\d{3}-\d{2})$")
DATA_FORMATO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def env_int(nome: str, padrao: int):
    try:
        valor = int(os.getenv(nome, str(padrao)))
        return valor if valor > 0 else padrao
    except ValueError:
        return padrao


QUERY_TIMEOUT_SECONDS = env_int("PESSOA_FISICA_QUERY_TIMEOUT_SECONDS", 15)
QUERY_MAX_LINHAS = env_int("PESSOA_FISICA_QUERY_MAX_LINHAS", 500)
QUERY_MAX_PACIENTES = env_int("PESSOA_FISICA_QUERY_MAX_PACIENTES", 100)

router = APIRouter(prefix="/api/pessoa-fisica", tags=["Chama IA"])
bearer_auth = HTTPBearer(
    auto_error=False,
    scheme_name="Bearer Token",
    description=(
        "No Swagger, cole somente o token, sem a palavra Bearer. "
        "No Postman/header manual, use Authorization: Bearer <token>."
    ),
)


class ConsultaPessoaFisicaRequest(BaseModel):
    cpf: str = Field(
        ...,
        description="CPF da pessoa. Campo obrigatorio. Aceita 12345678901 ou 123.456.789-01.",
        examples=["12345678901"],
    )
    dtNascimento: str = Field(
        ...,
        description="Data de nascimento no formato yyyy-mm-dd. Campo obrigatorio.",
        examples=["2000-01-01"],
    )
    telefoneDdd: Optional[str] = Field(
        None,
        description="DDD do telefone. Campo opcional. Aceita multiplos valores separados por virgula.",
        examples=["46"],
    )
    telefoneNumero: Optional[str] = Field(
        None,
        description="Numero do telefone. Campo opcional. Aceita multiplos valores separados por virgula.",
        examples=["999999999"],
    )

    model_config = {
        "extra": "forbid",
        "json_schema_extra": {
            "examples": [
                {
                    "cpf": "12345678901",
                    "dtNascimento": "2000-01-01",
                },
                {
                    "cpf": "12345678901",
                    "dtNascimento": "2000-01-01",
                    "telefoneDdd": "11",
                    "telefoneNumero": "999999999",
                },
            ]
        }
    }


def resposta_erro(status_code: int, mensagem: str):
    return JSONResponse(status_code=status_code, content={"mensagem": mensagem})


class QueryTimeoutError(Exception):
    pass


class QueryLimitError(Exception):
    pass


def validar_tempo_consulta(inicio):
    if time.monotonic() - inicio > QUERY_TIMEOUT_SECONDS:
        raise QueryTimeoutError


def validar_token(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_auth),
):
    if not BEARER_TOKEN:
        return resposta_erro(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Bearer token nao configurado no servidor.",
        )

    if (
        not credentials
        or credentials.scheme.lower() != "bearer"
        or not hmac.compare_digest(credentials.credentials, BEARER_TOKEN)
    ):
        return resposta_erro(
            status.HTTP_401_UNAUTHORIZED,
            "Token invalido ou ausente.",
        )


def normalizar_cpf(cpf: Optional[str]):
    if not cpf:
        return None

    cpf = cpf.strip()
    if not CPF_FORMATO.match(cpf):
        return None

    return re.sub(r"\D", "", cpf)


def formatar_cpf(cpf_numerico: str):
    return (
        f"{cpf_numerico[0:3]}.{cpf_numerico[3:6]}."
        f"{cpf_numerico[6:9]}-{cpf_numerico[9:11]}"
    )


def validar_data_nascimento(data_nascimento: Optional[str]):
    if not data_nascimento:
        return None

    if not DATA_FORMATO.match(data_nascimento):
        return None

    try:
        datetime.strptime(data_nascimento, "%Y-%m-%d")
        return data_nascimento
    except ValueError:
        return None


def separar_valores_numericos(valor):
    if not valor:
        return []

    return [
        re.sub(r"\D", "", parte)
        for parte in str(valor).split(",")
        if re.sub(r"\D", "", parte)
    ]


def normalizar_telefones(
    telefone_ddd: Optional[str],
    telefone_numero: Optional[str],
):
    if not telefone_ddd and not telefone_numero:
        return []

    ddds = separar_valores_numericos(telefone_ddd)
    numeros = separar_valores_numericos(telefone_numero)

    if not ddds or not numeros:
        return []

    if len(ddds) == 1 and len(numeros) > 1:
        ddds = ddds * len(numeros)
    elif len(numeros) == 1 and len(ddds) > 1:
        numeros = numeros * len(ddds)
    elif len(ddds) != len(numeros):
        return []

    pares = []
    for ddd, numero in zip(ddds, numeros):
        if len(ddd) != 2 or len(numero) not in (8, 9):
            return []

        pares.append((ddd, numero))

    return pares


def telefone_corresponde(telefone_ddd_banco, telefone_numero_banco, telefones):
    ddds_banco = separar_valores_numericos(telefone_ddd_banco)
    numeros_banco = separar_valores_numericos(telefone_numero_banco)

    for telefone_ddd, telefone_numero in telefones:
        if len(ddds_banco) == len(numeros_banco):
            for ddd_banco, numero_banco in zip(ddds_banco, numeros_banco):
                if ddd_banco == telefone_ddd and numero_banco == telefone_numero:
                    return True

        if telefone_ddd in ddds_banco and telefone_numero in numeros_banco:
            return True

    return False


def pessoa_corresponde(row, cpf_numerico, data_nascimento, telefones):
    if cpf_numerico:
        cpf_banco = normalizar_cpf(str(row[2] or ""))
        if cpf_banco != cpf_numerico:
            return False

    if data_nascimento and row[3] != data_nascimento:
        return False

    if telefones and not telefone_corresponde(row[6], row[7], telefones):
        return False

    return True


def montar_pessoa(row):
    return {
        "id": row[0],
        "nome": row[1],
        "cpf": row[2],
        "dataNascimento": row[3],
        "sexo": row[4],
        "email": row[5],
        "telefoneDdd": row[6],
        "telefoneNumero": row[7],
        "os": [],
    }


def adicionar_os(pessoa, row):
    codigo_os = row[8]

    if not codigo_os:
        return

    if not any(item["codigoOs"] == codigo_os for item in pessoa["os"]):
        pessoa["os"].append({"codigoOs": codigo_os})


def consultar_pessoa_fisica_iris(
    cpf_numerico: Optional[str] = None,
    data_nascimento: Optional[str] = None,
    telefones: Optional[list] = None,
):
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        filtros = []
        parametros = []

        if cpf_numerico:
            filtros.append("(tpf.Cpf = ? OR tpf.Cpf = ?)")
            parametros.extend([cpf_numerico, formatar_cpf(cpf_numerico)])

        if data_nascimento:
            filtros.append("tpf.DataNascimento = TO_DATE(?, 'YYYY-MM-DD')")
            parametros.append(data_nascimento)

        if telefones:
            filtros_telefone = []

            for telefone_ddd, telefone_numero in telefones:
                filtros_telefone.append("(tpf.TelefoneDdd LIKE ? AND tpf.TelefoneNumero LIKE ?)")
                parametros.extend(
                    [
                        f"%{telefone_ddd}%",
                        f"%{telefone_numero}%",
                    ]
                )

            filtros.append(f"({' OR '.join(filtros_telefone)})")

        filtros.append("aos.CodigoOs IS NOT NULL")
        limite_linhas = QUERY_MAX_LINHAS + 1
        inicio_consulta = time.monotonic()

        query = f"""
            SELECT TOP {limite_linhas}
                tpf.ID,
                tpf.Nome,
                tpf.Cpf,
                TO_CHAR(tpf.DataNascimento, 'YYYY-MM-DD') AS DataNascimento,
                tpf.Sexo,
                tpf.Email,
                tpf.TelefoneDdd,
                tpf.TelefoneNumero,
                aos.CodigoOs
            FROM dado.TblPessoaFisica tpf
            LEFT JOIN dado.ArqPaciente ap ON ap.PessoaFisica = tpf.ID
            LEFT JOIN dado.ArqOrdemServico aos ON aos.Paciente = ap.ID
                AND aos.DisponivelWeb = 1
                AND aos.OsStatus = 1
                AND aos.OsRestrita = 0
            WHERE {" AND ".join(filtros)}
            ORDER BY tpf.ID, aos.CodigoOs
        """

        cursor.execute(query, parametros)
        validar_tempo_consulta(inicio_consulta)

        pessoas = []
        pessoas_por_id = {}
        linhas_lidas = 0

        while True:
            validar_tempo_consulta(inicio_consulta)
            row = cursor.fetchone()
            if not row:
                return pessoas

            linhas_lidas += 1
            if linhas_lidas > QUERY_MAX_LINHAS:
                raise QueryLimitError

            if not pessoa_corresponde(row, cpf_numerico, data_nascimento, telefones):
                continue

            pessoa = pessoas_por_id.get(row[0])
            if not pessoa:
                if len(pessoas) >= QUERY_MAX_PACIENTES:
                    raise QueryLimitError

                pessoa = montar_pessoa(row)
                pessoas_por_id[row[0]] = pessoa
                pessoas.append(pessoa)

            adicionar_os(pessoa, row)

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.post(
    "/consulta",
    summary="Consulta pessoa fisica",
    description=(
        "Consulta pacientes no IRIS por CPF e data de nascimento. "
        "cpf e dtNascimento sao obrigatorios. "
        "telefoneDdd e telefoneNumero sao opcionais, mas devem ser enviados juntos. "
        "Quando o telefone for enviado, todos os filtros sao combinados com AND. "
        "codigoOs nao e filtro de entrada; ele aparece somente na lista de OS do retorno. "
        "No botao Authorize do Swagger, cole somente o token, sem a palavra Bearer. "
        "A resposta sempre traz somente cadastros com ao menos uma OS disponivel "
        "(DisponivelWeb = 1, OsStatus = 1 e OsRestrita = 0). "
        f"Protecoes de desempenho: timeout de {QUERY_TIMEOUT_SECONDS}s, "
        f"limite de {QUERY_MAX_LINHAS} linhas lidas e {QUERY_MAX_PACIENTES} pacientes retornados."
    ),
    responses={
        200: {
            "description": "Consulta realizada com sucesso.",
            "content": {
                "application/json": {
                    "example": {
                        "quantidade": 1,
                        "dados": [
                            {
                                "id": 2912345,
                                "nome": "PESSOA EXEMPLO",
                                "cpf": "12345678901",
                                "dataNascimento": "2000-01-01",
                                "sexo": "M",
                                "email": "pessoa@example.com",
                                "telefoneDdd": "11",
                                "telefoneNumero": "999999999",
                                "os": [
                                    {"codigoOs": "000-00000-0001"},
                                    {"codigoOs": "000-00000-0002"},
                                ],
                            }
                        ],
                    }
                }
            },
        },
        400: {
            "description": (
                "CPF, data de nascimento ou telefone informado com formato invalido. "
                "Quando utilizado, o telefone deve conter DDD e numero."
            ),
            "content": {
                "application/json": {
                    "examples": {
                        "cpf_invalido": {
                            "summary": "CPF invalido",
                            "value": {"mensagem": "CPF invalido."},
                        },
                        "data_invalida": {
                            "summary": "Data invalida",
                            "value": {"mensagem": "Data de nascimento invalida. Use yyyy-mm-dd."},
                        },
                        "telefone_invalido": {
                            "summary": "Telefone invalido",
                            "value": {"mensagem": "Telefone invalido."},
                        },
                    }
                }
            },
        },
        422: {
            "description": "CPF ou data de nascimento nao informado.",
            "content": {
                "application/json": {
                    "examples": {
                        "cpf_obrigatorio": {
                            "summary": "CPF nao informado",
                            "value": {
                                "detail": [
                                    {
                                        "type": "missing",
                                        "loc": ["body", "cpf"],
                                        "msg": "Field required",
                                    }
                                ]
                            },
                        },
                        "data_nascimento_obrigatoria": {
                            "summary": "Data de nascimento nao informada",
                            "value": {
                                "detail": [
                                    {
                                        "type": "missing",
                                        "loc": ["body", "dtNascimento"],
                                        "msg": "Field required",
                                    }
                                ]
                            },
                        },
                    }
                }
            },
        },
        413: {
            "description": "Resultado grande demais para retornar com seguranca.",
            "content": {
                "application/json": {
                    "example": {
                        "mensagem": "Consulta retornou muitos registros. Refine os filtros."
                    }
                }
            },
        },
        401: {
            "description": "Bearer token ausente ou invalido.",
            "content": {
                "application/json": {
                    "example": {"mensagem": "Token invalido ou ausente."}
                }
            },
        },
        404: {
            "description": "Nenhum cadastro localizado com OS disponivel.",
            "content": {
                "application/json": {
                    "example": {"mensagem": "Pessoa nao encontrada."}
                }
            },
        },
        504: {
            "description": "Consulta excedeu o tempo limite.",
            "content": {
                "application/json": {
                    "example": {
                        "mensagem": "Tempo limite excedido ao consultar o IRIS. Refine os filtros."
                    }
                }
            },
        },
        500: {
            "description": "Erro interno ao consultar o IRIS.",
            "content": {
                "application/json": {
                    "example": {"mensagem": "Erro interno do servidor."}
                }
            },
        },
    },
)
def post_consulta_pessoa_fisica(
    payload: ConsultaPessoaFisicaRequest,
    token_validado=Depends(validar_token),
):
    if isinstance(token_validado, JSONResponse):
        return token_validado

    cpf_numerico = normalizar_cpf(payload.cpf)
    data_nascimento = validar_data_nascimento(payload.dtNascimento)
    telefones = normalizar_telefones(
        payload.telefoneDdd,
        payload.telefoneNumero,
    )

    if not cpf_numerico:
        return resposta_erro(status.HTTP_400_BAD_REQUEST, "CPF invalido.")

    if not data_nascimento:
        return resposta_erro(
            status.HTTP_400_BAD_REQUEST,
            "Data de nascimento invalida. Use yyyy-mm-dd.",
        )

    telefone_informado = (
        payload.telefoneDdd is not None
        or payload.telefoneNumero is not None
    )
    if telefone_informado and not telefones:
        return resposta_erro(status.HTTP_400_BAD_REQUEST, "Telefone invalido.")

    try:
        pessoa = consultar_pessoa_fisica_iris(
            cpf_numerico=cpf_numerico,
            data_nascimento=data_nascimento,
            telefones=telefones,
        )
    except QueryTimeoutError:
        return resposta_erro(
            status.HTTP_504_GATEWAY_TIMEOUT,
            "Tempo limite excedido ao consultar o IRIS. Refine os filtros.",
        )
    except QueryLimitError:
        return resposta_erro(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            "Consulta retornou muitos registros. Refine os filtros.",
        )
    except Exception:
        return resposta_erro(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Erro interno do servidor.",
        )

    if not pessoa:
        return resposta_erro(
            status.HTTP_404_NOT_FOUND,
            "Pessoa nao encontrada.",
        )

    return {
        "quantidade": len(pessoa),
        "dados": pessoa,
    }


app = FastAPI(title="API Consulta Pessoa Fisica IRIS")
app.include_router(router)
