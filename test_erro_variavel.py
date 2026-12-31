# test_erro_variavel.py - Regressao do UnboundLocalError da versao 16.53.
# Versao: 2026.12.31.17.24
"""Na versao 16.53, testar() e iniciar_previa() tinham
`except ValueError as erro:`. Isso fazia o Python tratar `erro`
como variavel LOCAL e apaga-la no fim do bloco except. Depois,
o codigo chamava `erro("Nenhuma URL funcionou...")` querendo a
funcao de log — e quebrava com UnboundLocalError em vez de
mostrar o aviso. A correcao: toda variavel de excecao se chama
`exc`; a funcao de log continua se chamando `erro`.

Nenhum teste aqui usa senha real: so "senha-exemplo".
"""

import ast
import re
import time
from pathlib import Path

import camera_seisa

PASTA = Path(__file__).resolve().parent


def _handlers_erro(caminho):
    """Devolve os `except ... as erro` de um arquivo (via AST, sem
    contar comentarios). Lista vazia = arquivo limpo."""
    arvore = ast.parse(Path(caminho).read_text(encoding="utf-8"))
    achados = []
    for no in ast.walk(arvore):
        if isinstance(no, ast.ExceptHandler) and no.name == "erro":
            achados.append(no.lineno)
    return achados


def test_nenhum_except_as_erro_no_seisa_webcam():
    """Regressao (a): seisa_webcam.py nao tem `except ... as erro`."""
    assert _handlers_erro(PASTA / "seisa_webcam.py") == []


def test_nenhum_except_as_erro_em_nenhum_py_do_projeto():
    """Regressao (a2): nenhum .py do projeto usa `as erro`.
    Exceto este proprio arquivo de teste: a reproducao do padrao
    antigo vive dentro de uma string (via exec), nao como codigo,
    para nao sujar a checagem."""
    sujos = {}
    for caminho in sorted(PASTA.glob("*.py")):
        if caminho.name == "test_erro_variavel.py":
            continue
        achados = _handlers_erro(caminho)
        if achados:
            sujos[caminho.name] = achados
    assert sujos == {}


def test_funcao_erro_continua_existindo_e_chamavel():
    """Regressao (b): a funcao de log `erro` dentro de main() existe
    e as funcoes que falhavam chamam ela; o modulo importa limpo."""
    import seisa_webcam

    assert callable(seisa_webcam.testar_modulos)
    arvore = ast.parse((PASTA / "seisa_webcam.py").read_text(encoding="utf-8"))
    main = next(n for n in ast.walk(arvore)
                if isinstance(n, ast.FunctionDef) and n.name == "main")
    funcoes = {n.name: n for n in main.body
               if isinstance(n, ast.FunctionDef)}
    assert "erro" in funcoes, "a funcao de log erro() sumiu de main()"
    for nome in ("testar", "iniciar_previa"):
        corpo = funcoes[nome]
        chamadas = [n.func.id for n in ast.walk(corpo)
                    if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Name)]
        assert "erro" in chamadas, "%s() nao chama mais erro()" % nome
        for no in ast.walk(corpo):
            assert not (isinstance(no, ast.ExceptHandler)
                        and no.name == "erro")


def test_primeira_url_para_na_primeira_que_funciona(monkeypatch):
    """Regressao (c1): para na primeira URL que funciona."""
    chamadas = []

    def falso(url, timeout=6):
        chamadas.append(url)
        if url == "http://192.0.2.1/segunda":
            return (True, "Conectado: segunda")
        return (False, "Falhou: %s" % url)

    monkeypatch.setattr(camera_seisa, "testar_conexao", falso)
    url, msg = camera_seisa.primeira_url_que_funciona(
        ["http://192.0.2.1/primeira", "http://192.0.2.1/segunda",
         "http://192.0.2.1/terceira"])
    assert url == "http://192.0.2.1/segunda"
    assert "Conectado" in msg
    assert chamadas == ["http://192.0.2.1/primeira",
                        "http://192.0.2.1/segunda"]


def test_primeira_url_todas_falham_devolve_none_sem_explodir(monkeypatch):
    """Regressao (c2): todas falham -> (None, ultima mensagem)."""
    vistos = []

    def falso(url, timeout=6):
        vistos.append(url)
        return (False, "Tempo esgotado (6s) ao testar: %s" % url)

    monkeypatch.setattr(camera_seisa, "testar_conexao", falso)
    url, msg = camera_seisa.primeira_url_que_funciona(
        ["http://192.0.2.1/a", "http://192.0.2.1/b"],
        ao_tentar=lambda u, ok, m: vistos.append(("tentou", u, ok)))
    assert url is None
    assert "Tempo esgotado" in msg
    assert vistos.count("http://192.0.2.1/a") == 1
    assert vistos.count("http://192.0.2.1/b") == 1


def test_primeira_url_lista_vazia():
    """Regressao (c3): lista vazia nao explode."""
    assert camera_seisa.primeira_url_que_funciona([]) == (
        None, "Nenhuma URL para testar.")
    assert camera_seisa.primeira_url_que_funciona(None)[0] is None


def test_testar_conexao_ip_inexistente_nao_explode():
    """Regressao (d): IP que nao existe devolve False rapido,
    com mensagem de porta fechada ou tempo esgotado, sem explodir.
    192.0.2.1 e um IP de teste (TEST-NET-1) que nao existe."""
    inicio = time.time()
    ok, msg = camera_seisa.testar_conexao(
        "rtsp://admin:senha-exemplo@192.0.2.1:554/11", timeout=6)
    duracao = time.time() - inicio
    assert ok is False
    assert ("Porta" in msg) or ("Tempo esgotado" in msg) or ("Nao abriu" in msg)
    assert "senha-exemplo" not in msg, "a senha vazou na mensagem!"
    assert duracao < 30, "o teste demorou demais: %.1fs" % duracao


def test_padrao_antigo_quebra_e_padrao_novo_nao():
    """Regressao (e): reproduz a classe do defeito. O padrao antigo
    (`except ... as erro` + chamar `erro()`) da UnboundLocalError;
    o padrao novo (`except ... as exc`) funciona."""

    def erro(msg):
        return "log: %s" % msg

    # O padrao antigo vive numa string e roda via exec, para este
    # arquivo de teste nao conter ele mesmo um `except as erro`
    # (a checagem estatica acima reprovaria o teste).
    codigo_antigo = (
        "def padrao_antigo():\n"
        "    try:\n"
        "        pass\n"
        "    except ValueError as erro:\n"
        "        return str(erro)\n"
        "    return erro('Nenhuma URL funcionou')\n"
    )
    espaco = {"erro": erro}
    exec(codigo_antigo, espaco)

    def padrao_novo():
        try:
            pass
        except ValueError as exc:
            return str(exc)
        return erro("Nenhuma URL funcionou")

    try:
        espaco["padrao_antigo"]()
    except UnboundLocalError:
        quebrou = True
    else:
        quebrou = False
    assert quebrou, "o padrao antigo deveria quebrar com UnboundLocalError"
    assert padrao_novo() == "log: Nenhuma URL funcionou"
