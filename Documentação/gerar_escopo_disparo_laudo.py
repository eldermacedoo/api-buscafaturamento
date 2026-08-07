from pathlib import Path

from reportlab.lib.colors import HexColor, black, white
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas


W, H = 1024, 1536
BLUE = HexColor("#003F91")
BLUE_2 = HexColor("#0068E8")
NAVY = HexColor("#081633")
LIGHT = HexColor("#F3F8FF")
BORDER = HexColor("#BDD5F1")
GRAY = HexColor("#555555")
GREEN = HexColor("#EAF7E5")
GREEN_BORDER = HexColor("#83B96B")
RED = HexColor("#FFF0EE")
RED_BORDER = HexColor("#E66A61")

OUT = Path(__file__).resolve().with_name("Escopo_chamaia_disparoNotificaLaudo.pdf")


def text(c, x, y, value, size=11, color=black, font="Helvetica"):
    c.setFillColor(color)
    c.setFont(font, size)
    c.drawString(x, y, value)


def wrapped(c, x, y, value, width, size=11, leading=15, color=black, font="Helvetica"):
    words = value.split()
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if stringWidth(candidate, font, size) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    for line in lines:
        text(c, x, y, line, size, color, font)
        y -= leading
    return y


def section(c, x, y, w, title, height):
    c.setStrokeColor(BORDER)
    c.setFillColor(white)
    c.rect(x, y - height, w, height, fill=1, stroke=1)
    c.setFillColor(BLUE)
    c.rect(x, y - 31, w, 31, fill=1, stroke=0)
    text(c, x + 12, y - 21, title, 14, white, "Helvetica-Bold")
    return y - 45


def bullet(c, x, y, value, width, size=10.5):
    text(c, x, y, "•", size + 2, NAVY, "Helvetica-Bold")
    return wrapped(c, x + 14, y, value, width - 14, size, 14, black) - 3


def rounded(c, x, y, w, h, fill, stroke, title, lines):
    c.setFillColor(fill)
    c.setStrokeColor(stroke)
    c.roundRect(x, y, w, h, 8, fill=1, stroke=1)
    text(c, x + w / 2 - stringWidth(title, "Helvetica-Bold", 11) / 2, y + h - 19,
         title, 11, NAVY, "Helvetica-Bold")
    yy = y + h - 37
    for line in lines:
        text(c, x + w / 2 - stringWidth(line, "Helvetica", 9.5) / 2, yy, line, 9.5)
        yy -= 13


def draw():
    c = canvas.Canvas(str(OUT), pagesize=(W, H))
    c.setTitle("Escopo - Disparo de Notificação de Laudo")
    c.setAuthor("Aline Balbinotti")

    c.setFillColor(white)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(BLUE)
    c.rect(0, H - 42, W, 42, fill=1, stroke=0)
    text(c, 22, H - 27, "Escopo - Disparo de Notificação de Laudo", 13, white, "Helvetica-Bold")
    text(c, 946, H - 27, "Página 1", 11, white)

    c.setStrokeColor(HexColor("#D8E5F3"))
    c.rect(22, 26, W - 44, H - 80, fill=0, stroke=1)

    text(c, 64, 1450, "ESCOPO DO PROJETO", 17, BLUE, "Helvetica-Bold")
    text(c, 64, 1404, "Notificação de Laudos", 35, NAVY, "Helvetica-Bold")
    c.setStrokeColor(BLUE_2)
    c.setLineWidth(4)
    c.line(64, 1380, 256, 1380)

    labels = [
        ("Tecnologia:", "Python 3"),
        ("Banco de Dados:", "InterSystems IRIS (dado)"),
        ("Arquivo:", "chamaia_disparoNotificaLaudo.py"),
        ("Integração:", "Webhook HTTP POST / JSON"),
        ("Execução:", "Única, sob demanda"),
        ("Tempo estimado:", "6 horas (4h desenvolvimento + 2h SSL)"),
    ]
    yy = 1340
    for label, value in labels:
        text(c, 64, yy, label, 11, GRAY)
        text(c, 190, yy, value, 11, black, "Helvetica-Bold" if label == "Tempo estimado:" else "Helvetica")
        yy -= 21

    # Cartão de responsável
    c.setFillColor(LIGHT)
    c.setStrokeColor(BORDER)
    c.roundRect(605, 1231, 365, 219, 6, fill=1, stroke=1)
    c.setFillColor(BLUE_2)
    c.circle(654, 1412, 11, fill=1, stroke=0)
    c.roundRect(635, 1377, 38, 25, 8, fill=1, stroke=0)
    text(c, 694, 1410, "Responsável pelo Projeto", 12, BLUE, "Helvetica-Bold")
    text(c, 694, 1387, "Aline Balbinotti", 12, NAVY, "Helvetica-Bold")
    c.setStrokeColor(BORDER)
    c.line(605, 1360, 970, 1360)
    text(c, 632, 1333, "Descrição", 12, BLUE, "Helvetica-Bold")
    wrapped(c, 632, 1313,
            "Rotina que consulta notificações recentes no IRIS, monta um payload JSON e o envia para um webhook HTTPS.",
            310, 10.5, 14)
    text(c, 632, 1271, "Objetivo Central", 12, BLUE, "Helvetica-Bold")
    wrapped(c, 632, 1252,
            "Executar sob demanda, com rastreabilidade, segurança SSL e encerramento após um único disparo.",
            310, 10.5, 14)

    # Objetivo e fluxo
    y1 = section(c, 38, 1197, 385, "1. OBJETIVO", 235)
    y1 = wrapped(c, 52, y1,
                 "Consultar no InterSystems IRIS os disparos de notificação realizados nos últimos 30 minutos e encaminhar os registros ao webhook em formato JSON.",
                 355, 11, 15)
    text(c, 52, y1 - 20, "Resultado esperado:", 11, BLUE, "Helvetica-Bold")
    wrapped(c, 52, y1 - 40,
            "Ao executar o arquivo Python, a consulta é feita uma vez, o JSON é enviado e o processo termina com registro do status HTTP.",
            355, 11, 15)

    y2 = section(c, 452, 1197, 534, "2. FLUXO DO MODELO DE USO", 415)
    rounded(c, 635, 1123, 170, 38, GREEN, GREEN_BORDER, "INÍCIO", [])
    text(c, 717, 1107, "↓", 18, NAVY, "Helvetica-Bold")
    rounded(c, 607, 1025, 226, 72, LIGHT, BORDER, "Executar arquivo Python",
            ["Carrega SQL e configurações", "do webhook"])
    text(c, 717, 1008, "↓", 18, NAVY, "Helvetica-Bold")
    rounded(c, 607, 925, 226, 72, LIGHT, BORDER, "Consulta no IRIS",
            ["Notificações dos últimos", "30 minutos"])
    text(c, 717, 908, "↓", 18, NAVY, "Helvetica-Bold")
    rounded(c, 607, 808, 226, 90, GREEN, GREEN_BORDER, "Monta e envia JSON",
            ["evento, dataHoraConsulta,", "quantidade e dados", "HTTP POST via SSL"])
    rounded(c, 468, 815, 125, 76, RED, RED_BORDER, "ERRO", ["Registra falha", "e encerra"])
    rounded(c, 848, 815, 122, 76, RED, RED_BORDER, "HTTP inválido", ["Registra status", "e encerra"])
    text(c, 717, 790, "↓", 18, NAVY, "Helvetica-Bold")
    rounded(c, 635, 730, 170, 38, GREEN, GREEN_BORDER, "FIM", [])

    # Escopo funcional
    ys = section(c, 38, 947, 385, "3. ESCOPO FUNCIONAL", 165)
    for item in [
        "Abrir conexão com o banco InterSystems IRIS.",
        "Executar a consulta configurada em notifica_laudo.sql.",
        "Converter datas e valores para tipos compatíveis com JSON.",
        "Enviar via POST HTTPS e registrar o código HTTP.",
        "Fechar cursor e conexão mesmo quando ocorrer erro.",
    ]:
        ys = bullet(c, 51, ys, item, 355, 10)

    # Execução
    ye = section(c, 38, 768, 385, "4. EXECUÇÃO", 150)
    rows = [
        ("Comando", "python chamaia_disparoNotificaLaudo.py"),
        ("Método", "POST"),
        ("Content-Type", "application/json; charset=utf-8"),
        ("Periodicidade", "Uma execução por chamada"),
    ]
    for label, value in rows:
        text(c, 51, ye, label, 10, GRAY, "Helvetica-Bold")
        text(c, 153, ye, value, 10)
        c.setStrokeColor(BORDER)
        c.line(49, ye - 7, 410, ye - 7)
        ye -= 25

    # SQL
    ysql = section(c, 38, 602, 610, "5. SELECT NO IRIS", 266)
    sql_lines = [
        "SELECT tbn.Os->CodigoOs AS codigoOs,",
        "       tbn.Paciente->PessoaFisica AS pessoaFisicaId,",
        "       tbn.Paciente->PessoaFisica->CPF AS cpf,",
        "       tbn.Paciente->PessoaFisica->Nome AS nome,",
        "       tbn.Paciente->PessoaFisica->TelefoneDdd AS telefoneDdd,",
        "       tbn.Paciente->PessoaFisica->TelefoneNumero AS telefoneNumero,",
        "       tbn.ContatoEnviado AS telefoneEnviado,",
        "       tbn.DataEnvio AS dataEnvio, tbn.HoraEnvio AS horaEnvio",
        "FROM dado.TblNotificacao tbn",
        "WHERE CAST(CAST(tbn.DataEnvio AS VARCHAR(10)) || ' ' ||",
        "      CAST(tbn.HoraEnvio AS VARCHAR(8)) AS TIMESTAMP)",
        "      BETWEEN DATEADD('minute', -30, GETDATE()) AND GETDATE()",
        "  AND tbn.ContatoEnviado IS NOT NULL AND tbn.ContatoEnviado NOT LIKE '%@%'",
        "ORDER BY tbn.DataEnvio DESC, tbn.HoraEnvio DESC;",
    ]
    c.setFillColor(LIGHT)
    c.setStrokeColor(BORDER)
    c.roundRect(50, 350, 586, 203, 6, fill=1, stroke=1)
    yy = 535
    for line in sql_lines:
        text(c, 63, yy, line, 8.2, NAVY, "Courier")
        yy -= 13

    # JSON
    yj = section(c, 660, 602, 326, "6. JSON ENVIADO", 266)
    json_lines = [
        '{',
        '  "evento": "laudos_disponiveis",',
        '  "dataHoraConsulta": "...",',
        '  "quantidade": 1,',
        '  "dados": [{',
        '    "codigoOs": "...",',
        '    "pessoaFisicaId": 123,',
        '    "cpf": "...",',
        '    "nome": "...",',
        '    "telefoneDdd": "46",',
        '    "telefoneNumero": "999999999",',
        '    "telefoneEnviado": "5546999999999",',
        '    "dataEnvio": "...",',
        '    "horaEnvio": "..."',
        '  }]',
        '}',
    ]
    c.setFillColor(GREEN)
    c.setStrokeColor(GREEN_BORDER)
    c.roundRect(672, 350, 302, 203, 6, fill=1, stroke=1)
    yy = 536
    for line in json_lines:
        text(c, 685, yy, line, 7.7, NAVY, "Courier")
        yy -= 11.5

    # Rodapé em três blocos
    ya = section(c, 38, 321, 300, "7. REGRAS / TRATAMENTO", 267)
    for item in [
        "A janela consultada é de 30 minutos até o horário atual.",
        "O webhook é chamado mesmo quando dados estiver vazio.",
        "Timeout HTTP configurável, com padrão de 30 segundos.",
        "Credenciais do IRIS devem ficar protegidas no ambiente.",
    ]:
        ya = bullet(c, 49, ya, item, 276, 9.5)

    yp = section(c, 350, 321, 300, "8. PONTOS DE ATENÇÃO", 267)
    for item in [
        "Validar certificado SSL do destino em produção.",
        "Evitar duplicidade caso o arquivo seja executado novamente dentro da mesma janela.",
        "CPF e nome são dados pessoais e exigem tratamento conforme LGPD.",
        "Monitorar logs e respostas HTTP não 2xx.",
    ]:
        yp = bullet(c, 361, yp, item, 276, 9.5)

    ys = section(c, 662, 321, 324, "9. ASSINATURA E ESTIMATIVA", 267)
    text(c, 677, ys, "Responsável pelo Projeto:", 10, BLUE, "Helvetica-Bold")
    c.setStrokeColor(GRAY)
    c.line(680, 206, 960, 206)
    text(c, 776, 190, "Aline Balbinotti", 10, NAVY)
    text(c, 677, 160, "Desenvolvimento:", 10, GRAY)
    text(c, 900, 160, "4 horas", 10, NAVY, "Helvetica-Bold")
    text(c, 677, 139, "Configuração / validação SSL:", 10, GRAY)
    text(c, 900, 139, "2 horas", 10, NAVY, "Helvetica-Bold")
    c.setStrokeColor(BORDER)
    c.line(677, 127, 960, 127)
    text(c, 677, 108, "Tempo total estimado:", 11, BLUE, "Helvetica-Bold")
    text(c, 900, 108, "6 horas", 11, BLUE, "Helvetica-Bold")
    text(c, 677, 78, "Data:", 10, BLUE, "Helvetica-Bold")
    text(c, 718, 78, "____ / ____ / ______", 10, NAVY)

    c.save()
    print(OUT)


if __name__ == "__main__":
    draw()
