# registro.py - Registro e log de erros do WebCal_Virtual_PC_Santa_Fontes.
# Versao: 2026.12.31.17.24
"""Escreve os arquivos de log do programa, sempre sem senha.

Arquivos (na pasta logs/, ao lado do programa):
- registro.log: tudo que acontece (info e erros).
- erros.log: so os erros. E o arquivo de log de erros que o Paulo
  pediu. Ele e criado na primeira abertura do programa, mesmo que
  nao haja erro ainda, com uma primeira linha dizendo quando o
  programa abriu e qual a versao.

NUNCA escreva uma senha real num log. Toda mensagem passa por
mascarar_url() antes de ser escrita: "usuario:senha@" vira
"usuario:***@" e "pwd=senha" vira "pwd=***". Logs antigos nunca
sao apagados ao abrir: tudo e acrescentado no fim do arquivo.
"""

import os
import re
from datetime import datetime

VERSAO = "2026.12.31.17.24"

try:
    _BASE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    _BASE = os.getcwd()


def pasta_logs():
    """Devolve a pasta logs/ ao lado do programa."""
    return os.path.join(_BASE, "logs")


def caminho_registro():
    """Devolve o caminho de logs/registro.log."""
    return os.path.join(pasta_logs(), "registro.log")


def caminho_erros():
    """Devolve o caminho de logs/erros.log."""
    return os.path.join(pasta_logs(), "erros.log")


def mascarar_url(texto):
    """Esconde a senha de qualquer URL ou texto com senha.

    Exemplos:
    - rtsp://admin:senha-exemplo@192.168.1.10:554/11
      vira rtsp://admin:***@192.168.1.10:554/11
    - http://192.168.1.10/videostream.cgi?user=admin&pwd=senha-exemplo
      vira ...?user=admin&pwd=***
    - password=senha-exemplo vira password=***

    Devolve "" para texto vazio ou None. Nunca explode.
    """
    if texto is None:
        return ""
    texto = str(texto)
    if not texto:
        return ""
    # usuario:senha@ dentro da URL (rtsp://, http://, ...).
    texto = re.sub(r"(://[^:/\s@]+:)[^@\s/]+@", r"\1***@", texto)
    # senha solta depois de pwd=, password= ou passwd=.
    texto = re.sub(r"((?:pwd|password|passwd)=)[^&\s\"']+",
                   r"\1***", texto, flags=re.IGNORECASE)
    return texto


def _garantir_pasta():
    try:
        os.makedirs(pasta_logs(), exist_ok=True)
    except Exception:
        pass


def _linha(nivel, mensagem):
    agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return "%s [%s] %s\n" % (agora, nivel, mascarar_url(mensagem))


def registrar(mensagem, nivel="INFO"):
    """Acrescenta uma linha em logs/registro.log. Devolve True se escreveu."""
    _garantir_pasta()
    try:
        with open(caminho_registro(), "a", encoding="utf-8") as arq:
            arq.write(_linha(nivel, mensagem))
        return True
    except Exception:
        return False


def registrar_erro(mensagem):
    """Acrescenta o erro em registro.log E em erros.log (mascarado).

    Devolve True se escreveu em pelo menos um dos dois.
    """
    _garantir_pasta()
    linha = _linha("ERRO", mensagem)
    ok = False
    for caminho in (caminho_registro(), caminho_erros()):
        try:
            with open(caminho, "a", encoding="utf-8") as arq:
                arq.write(linha)
            ok = True
        except Exception:
            pass
    return ok


def inicializar_logs(versao=None):
    """Cria a pasta logs/ e o erros.log na primeira abertura.

    Se logs/erros.log ainda nao existir, cria ele com uma primeira
    linha dizendo quando o programa abriu e qual a versao. Se ele
    ja existir, nao apaga nada: os logs antigos ficam.
    """
    _garantir_pasta()
    versao = versao or VERSAO
    try:
        if not os.path.exists(caminho_erros()):
            agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open(caminho_erros(), "a", encoding="utf-8") as arq:
                arq.write("%s [INFO] Programa aberto - versao %s. "
                          "Este e o log de erros. A senha nunca aparece "
                          "aqui: ela e trocada por ***.\n" % (agora, versao))
    except Exception:
        pass
    try:
        if not os.path.exists(caminho_registro()):
            registrar("Programa aberto - versao %s" % versao)
    except Exception:
        pass
