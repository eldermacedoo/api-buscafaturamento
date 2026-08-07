import os

import iris


def variavel_obrigatoria(nome):
    valor = os.getenv(nome, "").strip()
    if not valor:
        raise RuntimeError(f"Variavel de ambiente obrigatoria nao configurada: {nome}.")
    return valor


def get_connection():
    try:
        porta = int(os.getenv("IRIS_PORT", "56773"))
    except ValueError as erro:
        raise RuntimeError("IRIS_PORT deve ser um numero inteiro.") from erro

    return iris.connect(
        variavel_obrigatoria("IRIS_HOST"),
        porta,
        os.getenv("IRIS_NAMESPACE", "PLATANO"),
        variavel_obrigatoria("IRIS_USERNAME"),
        variavel_obrigatoria("IRIS_PASSWORD"),
    )
