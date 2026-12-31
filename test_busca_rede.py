# test_busca_rede.py - Testes da pesquisa de cameras na rede (sem camera real).
# Versao: 2026.12.31.17.24
"""Rode: python -m pytest test_busca_rede.py -v"""

import socket
import threading
from unittest import mock

import busca_rede
from busca_rede import (
    descoberta_onvif,
    escanear_ip,
    escanear_rede,
    identificar_por_http,
    ip_local_e_faixa,
    juntar_resultados,
    linha_resultado,
    listar_ips_da_faixa,
    parse_resposta_onvif,
    porta_aberta,
)


# --- Faixa e lista de IPs ---

def test_ip_local_e_faixa_formato():
    ip, faixa = ip_local_e_faixa()
    assert faixa.endswith("/24")
    partes = faixa.split("/")[0].split(".")
    assert len(partes) == 4
    assert all(p.isdigit() for p in partes)
    if ip:
        assert len(ip.split(".")) == 4


def test_listar_ips_da_faixa_1_a_254():
    ips = listar_ips_da_faixa("192.168.1.0/24")
    assert len(ips) == 254
    assert ips[0] == "192.168.1.1"
    assert ips[-1] == "192.168.1.254"
    assert "192.168.1.0" not in ips


def test_listar_ips_da_faixa_sem_barra():
    ips = listar_ips_da_faixa("192.168.100.0")
    assert ips[0] == "192.168.100.1"
    assert ips[-1] == "192.168.100.254"


def test_listar_ips_da_faixa_invalida_levanta_erro():
    import pytest
    with pytest.raises(ValueError, match="Rede invalida"):
        listar_ips_da_faixa("nao-e-rede")


# --- Porta aberta / fechada ---

def _servidor_local():
    """Abre um servidor TCP de teste em 127.0.0.1 e devolve (socket, porta)."""
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    servidor.bind(("127.0.0.1", 0))
    servidor.listen(1)
    return servidor, servidor.getsockname()[1]


def test_porta_aberta_verdadeira_num_servidor_local():
    servidor, porta = _servidor_local()
    try:
        assert porta_aberta("127.0.0.1", porta) is True
    finally:
        servidor.close()


def test_porta_aberta_falsa_numa_porta_fechada():
    servidor, porta = _servidor_local()
    servidor.close()
    # Porta fechada agora: nada escutando nela.
    assert porta_aberta("127.0.0.1", porta, timeout=0.2) is False


def test_porta_aberta_ip_invalido_nao_explode():
    assert porta_aberta("999.999.999.999", 80, timeout=0.2) is False


# --- Escanear um IP ---

def test_escanear_ip_porta_fechada_devolve_none():
    assert escanear_ip("127.0.0.1", portas=[59998]) is None


def test_escanear_ip_porta_aberta_devolve_dict():
    servidor, porta = _servidor_local()
    try:
        achado = escanear_ip("127.0.0.1", portas=[porta])
    finally:
        servidor.close()
    assert achado is not None
    assert achado["ip"] == "127.0.0.1"
    assert achado["portas"] == [porta]
    assert achado["suspeito"] == "possivel camera"


def test_escanear_ip_suspeito_seisa_quando_80_e_554():
    with mock.patch("busca_rede.porta_aberta",
                    side_effect=lambda ip, porta, timeout=0.4: porta in (80, 554)):
        achado = escanear_ip("192.168.1.10", portas=[80, 554, 8080])
    assert achado is not None
    assert achado["suspeito"] == "possivel SEISA"
    assert achado["portas"] == [80, 554]


# --- Juntar resultados ---

def test_juntar_resultados_sem_duplicar_ip():
    portas = [{"ip": "192.168.1.10", "portas": [80, 554],
               "suspeito": "possivel SEISA"}]
    onvif = [{"ip": "192.168.1.10",
              "xaddr": "http://192.168.1.10:80/onvif/device_service",
              "suspeito": "ONVIF", "portas": []}]
    unidos = juntar_resultados(portas, onvif)
    assert len(unidos) == 1
    assert unidos[0]["ip"] == "192.168.1.10"
    assert unidos[0]["suspeito"] == "ONVIF"
    assert unidos[0]["portas"] == [80, 554]
    assert "onvif" in unidos[0]["xaddr"]


def test_juntar_resultados_ordena_por_ip():
    portas = [{"ip": "192.168.1.20", "portas": [554], "suspeito": "possivel camera"},
              {"ip": "192.168.1.3", "portas": [80], "suspeito": "possivel camera"}]
    unidos = juntar_resultados(portas, [])
    assert [item["ip"] for item in unidos] == ["192.168.1.3", "192.168.1.20"]


def test_juntar_resultados_onvif_sozinho_entra_na_lista():
    onvif = [{"ip": "192.168.1.15",
              "xaddr": "http://192.168.1.15/onvif/device_service",
              "suspeito": "ONVIF", "portas": []}]
    unidos = juntar_resultados([], onvif)
    assert len(unidos) == 1
    assert unidos[0]["suspeito"] == "ONVIF"


# --- ONVIF: parse da resposta ---

XML_ONVIF_EXEMPLO = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">'
    '<s:Body><d:ProbeMatches xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery">'
    '<d:ProbeMatch><d:XAddrs>http://192.168.1.10:80/onvif/device_service</d:XAddrs>'
    '</d:ProbeMatch></d:ProbeMatches></s:Body></s:Envelope>'
)


def test_parse_resposta_onvif_exemplo():
    item = parse_resposta_onvif(XML_ONVIF_EXEMPLO)
    assert item is not None
    assert item["ip"] == "192.168.1.10"
    assert item["xaddr"] == "http://192.168.1.10:80/onvif/device_service"
    assert item["suspeito"] == "ONVIF"


def test_parse_resposta_onvif_sem_endereco_devolve_none():
    assert parse_resposta_onvif("<Envelope>sem nada aqui</Envelope>") is None
    assert parse_resposta_onvif("") is None
    assert parse_resposta_onvif(None) is None


def test_descoberta_onvif_sem_rede_devolve_lista_vazia_sem_erro():
    # Multicast bloqueado ou sem camera: nao pode explodir.
    # Timeout curto para o teste nao demorar.
    resultado = descoberta_onvif(timeout=1)
    assert isinstance(resultado, list)


# --- Identificar por HTTP com urllib mockado ---

def _resposta_http_mock(servidor, corpo=b""):
    resposta = mock.MagicMock()
    resposta.headers.get.return_value = servidor
    resposta.read.return_value = corpo
    resposta.__enter__.return_value = resposta
    resposta.__exit__.return_value = False
    return resposta


def test_identificar_por_http_acha_seisa_no_servidor():
    resposta = _resposta_http_mock("Seisa Camera")
    with mock.patch("urllib.request.urlopen", return_value=resposta):
        assert identificar_por_http("192.168.1.10") == "seisa"


def test_identificar_por_http_acha_marca_no_corpo():
    resposta = _resposta_http_mock("Apache", corpo=b"<title>Hikvision Camera</title>")
    with mock.patch("urllib.request.urlopen", return_value=resposta):
        assert identificar_por_http("192.168.1.10") == "hikvision"


def test_identificar_por_http_nada_achado_devolve_vazio():
    resposta = _resposta_http_mock("Apache", corpo=b"<html>pagina qualquer</html>")
    with mock.patch("urllib.request.urlopen", return_value=resposta):
        assert identificar_por_http("192.168.1.10") == ""


def test_identificar_por_http_erro_devolve_vazio():
    with mock.patch("urllib.request.urlopen",
                    side_effect=Exception("conexao recusada")):
        assert identificar_por_http("192.168.1.10") == ""


# --- Escanear a rede com parar() ---

def test_escanear_rede_parar_aborta_limpo():
    # parar() sempre True: a busca deve devolver lista vazia, sem travar.
    resultado = escanear_rede(faixa="127.0.0.1/24", portas=[59998],
                              timeout=0.05, max_workers=10,
                              parar=lambda: True)
    assert resultado == []


def test_escanear_rede_acha_ip_com_porta_aberta_mockada():
    vistos = []

    def progresso(atual, total, ip):
        vistos.append((atual, total, ip))

    with mock.patch("busca_rede.porta_aberta",
                    side_effect=lambda ip, porta, timeout=0.4: ip == "127.0.0.5" and porta == 554):
        with mock.patch("busca_rede.identificar_por_http", return_value=""):
            resultado = escanear_rede(faixa="127.0.0.1/24", portas=[554],
                                      timeout=0.05, max_workers=10,
                                      progresso=progresso)
    assert [item["ip"] for item in resultado] == ["127.0.0.5"]
    assert resultado[0]["suspeito"] == "possivel camera"
    assert vistos[-1][1] == 254  # total da faixa
    assert vistos[0][0] == 1


# --- Linha para a lista da tela ---

def test_linha_resultado_formato():
    item = {"ip": "192.168.1.10", "portas": [80, 554],
            "suspeito": "possivel SEISA"}
    assert linha_resultado(item) == "192.168.1.10 — portas 80, 554 — possivel SEISA"
