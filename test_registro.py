# test_registro.py - Testes do log de erros e das correcoes da foto.
# Versao: 2026.12.31.17.24
"""Rode: python -m pytest test_registro.py -v

Sem camera real e sem nenhuma senha real: a senha de exemplo
usada aqui e "senha-exemplo", e nenhum teste grava senha em log.
"""

import time
from unittest import mock

import numpy as np
import pytest

import busca_rede
import camera_seisa
import registro
from camera_seisa import montar_urls, testar_conexao
from registro import (
    caminho_erros,
    caminho_registro,
    inicializar_logs,
    mascarar_url,
    registrar,
    registrar_erro,
)

SENHA_EXEMPLO = "senha-exemplo"


# --- Mascarar URL: a senha nunca aparece ---

def test_mascarar_url_rtsp_esconde_senha():
    url = "rtsp://admin:%s@192.168.100.49:554/11" % SENHA_EXEMPLO
    mascarada = mascarar_url(url)
    assert SENHA_EXEMPLO not in mascarada
    assert mascarada == "rtsp://admin:***@192.168.100.49:554/11"


def test_mascarar_url_http_pwd_esconde_senha():
    url = ("http://192.168.100.23:80/videostream.cgi?user=admin&pwd="
           + SENHA_EXEMPLO)
    mascarada = mascarar_url(url)
    assert SENHA_EXEMPLO not in mascarada
    assert mascarada.endswith("pwd=***")
    assert "user=admin" in mascarada


def test_mascarar_url_password_esconde_senha():
    url = "http://192.168.100.23/videostream.cgi?user=admin&password=" + SENHA_EXEMPLO
    assert SENHA_EXEMPLO not in mascarar_url(url)
    assert mascarar_url(url).endswith("password=***")


def test_mascarar_url_sem_senha_nao_muda():
    url = "rtsp://192.168.100.23:554/11"
    assert mascarar_url(url) == url
    assert mascarar_url("") == ""
    assert mascarar_url(None) == ""


# --- Registrar: cria pasta e arquivos, nunca apaga o antigo ---

def test_registrar_cria_pasta_logs_e_arquivo(tmp_path, monkeypatch):
    monkeypatch.setattr(registro, "_BASE", str(tmp_path))
    assert registrar("Teste de registro") is True
    assert caminho_registro().startswith(str(tmp_path))
    conteudo = open(caminho_registro(), encoding="utf-8").read()
    assert "Teste de registro" in conteudo


def test_registrar_nao_apaga_log_antigo(tmp_path, monkeypatch):
    monkeypatch.setattr(registro, "_BASE", str(tmp_path))
    registrar("primeira linha")
    registrar("segunda linha")
    conteudo = open(caminho_registro(), encoding="utf-8").read()
    assert "primeira linha" in conteudo
    assert "segunda linha" in conteudo


def test_registrar_erro_escreve_nos_dois_arquivos(tmp_path, monkeypatch):
    monkeypatch.setattr(registro, "_BASE", str(tmp_path))
    assert registrar_erro("Porta 80 fechada em 192.168.100.49") is True
    assert "Porta 80 fechada" in open(caminho_registro(), encoding="utf-8").read()
    assert "Porta 80 fechada" in open(caminho_erros(), encoding="utf-8").read()


def test_log_nunca_contem_a_senha_de_exemplo(tmp_path, monkeypatch):
    monkeypatch.setattr(registro, "_BASE", str(tmp_path))
    url = "rtsp://admin:%s@192.168.100.49:554/11" % SENHA_EXEMPLO
    registrar_erro("Falhou: %s" % url)
    for caminho in (caminho_registro(), caminho_erros()):
        conteudo = open(caminho, encoding="utf-8").read()
        assert SENHA_EXEMPLO not in conteudo
        assert "admin:***@" in conteudo


def test_inicializar_logs_cria_erros_log_com_versao(tmp_path, monkeypatch):
    monkeypatch.setattr(registro, "_BASE", str(tmp_path))
    inicializar_logs("2026.12.31.17.24")
    conteudo = open(caminho_erros(), encoding="utf-8").read()
    assert "Programa aberto" in conteudo
    assert "2026.12.31.17.24" in conteudo
    assert SENHA_EXEMPLO not in conteudo


def test_inicializar_logs_nao_apaga_erros_log_existente(tmp_path, monkeypatch):
    monkeypatch.setattr(registro, "_BASE", str(tmp_path))
    registrar_erro("erro antigo que tem que ficar")
    inicializar_logs("2026.12.31.17.24")
    conteudo = open(caminho_erros(), encoding="utf-8").read()
    assert "erro antigo que tem que ficar" in conteudo


# --- Porta HTTP 8080 nas URLs ---

def test_montar_urls_porta_http_8080():
    urls = montar_urls("192.168.100.49", 554, "admin", SENHA_EXEMPLO,
                       "seisa_h616ws", porta_http=8080)
    assert urls[0] == ("http://192.168.100.49:8080/videostream.cgi"
                       "?user=admin&pwd=" + SENHA_EXEMPLO)
    assert ":80/" not in urls[0]
    # O RTSP continua na 554.
    assert urls[4] == "rtsp://admin:%s@192.168.100.49:554/11" % SENHA_EXEMPLO


def test_montar_urls_porta_http_padrao_e_80():
    urls = montar_urls("192.168.100.23", 554, "admin", SENHA_EXEMPLO,
                       "seisa_h616ws")
    assert urls[0].startswith("http://192.168.100.23:80/")


def test_porta_http_de_8080_quando_so_8080_aberta():
    assert busca_rede.porta_http_de([8080]) == 8080
    assert busca_rede.porta_http_de([80, 554]) == 80
    assert busca_rede.porta_http_de([554]) == 80


def test_escanear_ip_guarda_porta_http_8080():
    with mock.patch("busca_rede.porta_aberta",
                    side_effect=lambda ip, porta, timeout=0.4: porta == 8080):
        achado = busca_rede.escanear_ip("192.168.100.49",
                                        portas=[80, 554, 8080])
    assert achado is not None
    assert achado["portas"] == [8080]
    assert achado["porta_http"] == 8080


# --- Testar conexao: porta fechada devolve rapido, sem OpenCV ---

def test_testar_conexao_porta_fechada_devolve_falso_rapido_sem_cv2():
    comeco = time.time()
    with mock.patch("camera_seisa.porta_da_url_aberta", return_value=False):
        with mock.patch("cv2.VideoCapture") as criar:
            ok, msg = testar_conexao(
                "http://192.168.100.49:80/videostream.cgi?user=admin&pwd="
                + SENHA_EXEMPLO)
    duracao = time.time() - comeco
    assert ok is False
    assert "Porta 80 fechada" in msg
    assert SENHA_EXEMPLO not in msg
    assert duracao < 3
    criar.assert_not_called()


def test_testar_conexao_timeout_devolve_falso():
    cap = mock.MagicMock()
    cap.isOpened.return_value = True
    cap.read.return_value = (True, np.zeros((10, 10, 3), dtype=np.uint8))
    with mock.patch("camera_seisa.porta_da_url_aberta", return_value=True):
        with mock.patch("camera_seisa._tentar_abrir",
                        side_effect=lambda url: time.sleep(10)):
            comeco = time.time()
            ok, msg = testar_conexao("rtsp://admin:%s@192.168.100.23:554/11"
                                     % SENHA_EXEMPLO, timeout=1)
            duracao = time.time() - comeco
    assert ok is False
    assert "Tempo esgotado" in msg
    assert SENHA_EXEMPLO not in msg
    assert duracao < 3
