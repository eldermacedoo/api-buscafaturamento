import json
import os
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen

from db import get_connection

WEBHOOK_URL = os.getenv("NOTIFICA_LAUDO_WEBHOOK_URL", "").strip()
WEBHOOK_TOKEN = os.getenv("NOTIFICA_LAUDO_WEBHOOK_TOKEN", "").strip()
TIMEOUT_HTTP_SEGUNDOS = int(os.getenv("NOTIFICA_LAUDO_TIMEOUT_HTTP_SEGUNDOS", "30"))
ARQUIVO_SQL = Path(
    os.getenv(
        "NOTIFICA_LAUDO_ARQUIVO_SQL",
        str(Path(__file__).with_name("notifica_laudo.sql")),
    )
)



def carregar_query():
    query = os.getenv("NOTIFICA_LAUDO_QUERY", "").strip()
    if query:
        return query

    if ARQUIVO_SQL.is_file():
        query = ARQUIVO_SQL.read_text(encoding="utf-8").strip()
        if query:
            return query

    raise RuntimeError(
        "Consulta nao configurada. Defina NOTIFICA_LAUDO_QUERY ou crie "
        f"o arquivo {ARQUIVO_SQL}."
    )


def valor_json(valor):
    if isinstance(valor, (datetime, date, time)):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, bytes):
        return valor.decode("utf-8", errors="replace")
    return valor


def consultar_laudos(query):
    conn = None
    cursor = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(query)

        colunas = [descricao[0] for descricao in cursor.description]
        return [
            {
                coluna: valor_json(valor)
                for coluna, valor in zip(colunas, linha)
            }
            for linha in cursor.fetchall()
        ]
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def agrupar_por_os(registros):
    ordens_servico = {}
    procedimentos_vistos = {}

    for registro in registros:
        codigo_os = registro["CodigoOs"]

        if codigo_os not in ordens_servico:
            ordens_servico[codigo_os] = {
                "CodigoOs": codigo_os,
                "PessoaFisicaId": registro["PessoaFisicaId"],
                "CPF": registro["CPF"],
                "DataNascimento": registro.get("DataNascimento"),
                "Nome": registro["Nome"],
                "DDD": registro["DDD"],
                "telefoneNumero": registro["telefoneNumero"],
                "DataEnvio": registro["DataEnvio"],
                "HoraEnvio": registro["HoraEnvio"],
                "Procedimentos": [],
            }
            procedimentos_vistos[codigo_os] = set()

        procedimento = {
            "ProcedimentoId": registro["ProcedimentoId"],
            "DescricaoProcedimento": registro["DescricaoProcedimento"],
            "FontePagadoraId": registro["FontePagadoraId"],
            "DescricaoFontePagadora": registro["DescricaoFontePagadora"],
        }
        chave_procedimento = (
            procedimento["ProcedimentoId"],
            procedimento["FontePagadoraId"],
        )

        if chave_procedimento not in procedimentos_vistos[codigo_os]:
            ordens_servico[codigo_os]["Procedimentos"].append(procedimento)
            procedimentos_vistos[codigo_os].add(chave_procedimento)

    return list(ordens_servico.values())


def montar_payload(registros):
    ordens_servico = agrupar_por_os(registros)
    return {
        "evento": "laudos_disponiveis",
        "dataHoraConsulta": datetime.now().astimezone().isoformat(),
        "quantidade": len(ordens_servico),
        "dados": ordens_servico,
    }


def imprimir_json(payload):
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def mascarar_dados_sensiveis(valor):
    if isinstance(valor, dict):
        return {
            chave: (
                "<mascarado>"
                if chave in {
                    "CPF",
                    "DataNascimento",
                    "Nome",
                    "DDD",
                    "telefoneNumero",
                    "PessoaFisicaId",
                    "CodigoOs",
                }
                else mascarar_dados_sensiveis(conteudo)
            )
            for chave, conteudo in valor.items()
        }
    if isinstance(valor, list):
        return [mascarar_dados_sensiveis(item) for item in valor]
    return valor


def construir_headers_webhook():
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if WEBHOOK_TOKEN:
        headers["X-Webhook-Token"] = WEBHOOK_TOKEN
    return headers


def disparar_webhook(payload):
    if not WEBHOOK_URL:
        raise RuntimeError(
            "Webhook nao configurado. Defina NOTIFICA_LAUDO_WEBHOOK_URL."
        )

    corpo = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    requisicao = Request(
        WEBHOOK_URL,
        data=corpo,
        headers=construir_headers_webhook(),
        method="POST",
    )

    with urlopen(requisicao, timeout=TIMEOUT_HTTP_SEGUNDOS) as resposta:
        if not 200 <= resposta.status < 300:
            raise RuntimeError(f"Webhook retornou HTTP {resposta.status}.")
        return resposta.status


def main():
    try:
        query = carregar_query()
        registros = consultar_laudos(query)
        payload = montar_payload(registros)
        disparar_webhook(payload)
        imprimir_json(mascarar_dados_sensiveis(payload))
        return 0
    except Exception as erro:
        imprimir_json({"sucesso": False, "erro": str(erro)})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
