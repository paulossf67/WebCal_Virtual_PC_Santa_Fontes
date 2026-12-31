# test_seisa_webcam.py - Testes do WebCal_Virtual_PC_Santa_Fontes (sem camera real).
# Versao: 2026.12.31.17.24
"""Rode: python -m pytest test_seisa_webcam.py -v"""

import sys
from unittest import mock

import numpy as np
import pytest

import camera_seisa
import webcam_virtual
from camera_seisa import montar_urls, montar_urls_detalhadas, testar_conexao
from seisa_webcam import carregar_config, salvar_config


# --- Preset SEISA JK-H616WS ---

def test_h616ws_primeira_url_e_videostream():
    urls = montar_urls("192.168.1.10", 554, "admin", "senha123", "seisa_h616ws")
    assert urls[0] == ("http://192.168.1.10:80/videostream.cgi"
                       "?user=admin&pwd=senha123")


def test_h616ws_ordem_completa():
    urls = montar_urls("192.168.1.10", 554, "admin", "senha123", "seisa_h616ws")
    assert len(urls) == 6
    assert "password=senha123" in urls[1]
    assert "usr=admin" in urls[2]
    assert urls[3] == "http://admin:senha123@192.168.1.10:80/user/videostream.cgi"
    assert urls[4] == "rtsp://admin:senha123@192.168.1.10:554/11"
    assert urls[5] == "rtsp://admin:senha123@192.168.1.10:554/live/ch00_0"


def test_h616ws_porta_rtsp_personalizada():
    urls = montar_urls("192.168.1.10", 8554, "admin", "senha123", "seisa_h616ws")
    assert urls[4] == "rtsp://admin:senha123@192.168.1.10:8554/11"
    # A porta HTTP continua 80.
    assert urls[0].startswith("http://192.168.1.10:80/")


# --- Preset SEISA JK-C7823W ---

def test_c7823w_primeira_url_e_foto_snapshot():
    urls = montar_urls("192.168.1.10", 554, "admin", "senha123", "seisa_c7823w")
    assert urls[0] == ("http://192.168.1.10:80/snapshot.cgi"
                       "?user=admin&pwd=senha123")
    assert "videostream.cgi" in urls[1]


def test_c7823w_detalhada_marca_foto():
    itens = montar_urls_detalhadas("192.168.1.10", 554, "admin", "senha123",
                                   "seisa_c7823w")
    assert itens[0]["tipo"] == "foto"
    assert itens[1]["tipo"] == "video"
    assert itens[0]["url"].endswith("snapshot.cgi?user=admin&pwd=senha123")


# --- Presets genericos ---

def test_rtsp_generico_ordem():
    urls = montar_urls("192.168.1.10", 554, "admin", "senha123",
                       "seisa_rtsp_generico")
    assert urls == [
        "rtsp://admin:senha123@192.168.1.10:554/stream1",
        "rtsp://admin:senha123@192.168.1.10:554/live/ch00_0",
        "rtsp://admin:senha123@192.168.1.10:554/11",
        "rtsp://admin:senha123@192.168.1.10:554/h264Preview_01_main",
        "rtsp://admin:senha123@192.168.1.10:554/cam/realmonitor?channel=1&subtype=0",
    ]


def test_mjpeg_generico():
    urls = montar_urls("192.168.1.10", 554, "admin", "senha123", "mjpeg_generico")
    assert urls[0] == ("http://192.168.1.10:80/videostream.cgi"
                       "?user=admin&pwd=senha123")
    assert urls[1] == "http://192.168.1.10:80/video/mjpg.cgi"


def test_rtsp_generico_detalhada_tudo_video():
    itens = montar_urls_detalhadas("192.168.1.10", 554, "admin", "senha123",
                                   "seisa_rtsp_generico")
    assert all(item["tipo"] == "video" for item in itens)


# --- URL manual e preset desconhecido ---

def test_url_manual_usada_sozinha():
    url = "rtsp://admin:senha123@192.168.1.20:554/minha-rota"
    urls = montar_urls("192.168.1.20", 554, "admin", "senha123",
                       "url_manual", url_manual=url)
    assert urls == [url]


def test_url_manual_vazia_levanta_erro():
    with pytest.raises(ValueError, match="URL manual"):
        montar_urls("192.168.1.20", 554, "admin", "senha123",
                    "url_manual", url_manual="")


def test_preset_desconhecido_levanta_erro_claro():
    with pytest.raises(ValueError, match="Preset desconhecido"):
        montar_urls("192.168.1.10", 554, "admin", "senha123", "preset_que_nao_existe")


# --- Codificacao e validacao ---

def test_usuario_senha_com_caracteres_especiais_codificados():
    urls = montar_urls("192.168.1.10", 554, "ad@min", "se@nha 1",
                       "seisa_h616ws")
    assert "%40" in urls[0]  # @ codificado na query
    assert "se%40nha%201" in urls[0]
    # Na URL com usuario:senha@, o @ do endereco continua e o @ do
    # usuario vem codificado.
    assert "ad%40min:se%40nha%201@192.168.1.10" in urls[3]


def test_ip_vazio_levanta_erro():
    with pytest.raises(ValueError, match="IP da camera"):
        montar_urls("", 554, "admin", "senha123", "seisa_h616ws")


def test_porta_invalida_rejeitada():
    for porta_ruim in (0, 99999, "abc", None):
        with pytest.raises(ValueError, match="Porta invalida"):
            camera_seisa.validar_porta(porta_ruim)


def test_porta_valida():
    assert camera_seisa.validar_porta(554) == 554
    assert camera_seisa.validar_porta("8554") == 8554


def test_resolucao_valida_e_invalida():
    assert camera_seisa.validar_resolucao(1280, 720) == (1280, 720)
    assert camera_seisa.validar_resolucao(640, 480) == (640, 480)
    for largura, altura in [(1920, 1080), (800, 600), ("x", 720)]:
        with pytest.raises(ValueError, match="Resolucao invalida"):
            camera_seisa.validar_resolucao(largura, altura)


def test_fps_valido_e_invalido():
    assert camera_seisa.validar_fps(15) == 15
    assert camera_seisa.validar_fps(30) == 30
    for fps_ruim in (10, 60, "abc"):
        with pytest.raises(ValueError, match="FPS invalido"):
            camera_seisa.validar_fps(fps_ruim)


# --- testar_conexao com cv2 mockado (sem camera real) ---

def _cap_mock(aberto=True, leu=True):
    cap = mock.MagicMock()
    cap.isOpened.return_value = aberto
    cap.read.return_value = (leu, np.zeros((10, 10, 3), dtype=np.uint8))
    return cap


def test_testar_conexao_falso_quando_nao_abre():
    cap = _cap_mock(aberto=False)
    with mock.patch("camera_seisa.porta_da_url_aberta", return_value=True):
        with mock.patch("cv2.VideoCapture", return_value=cap):
            ok, msg = testar_conexao("rtsp://admin:senha123@192.168.1.10:554/11")
    assert ok is False
    assert msg


def test_testar_conexao_verdadeiro_quando_le_frame():
    cap = _cap_mock(aberto=True, leu=True)
    with mock.patch("camera_seisa.porta_da_url_aberta", return_value=True):
        with mock.patch("cv2.VideoCapture", return_value=cap):
            ok, msg = testar_conexao("rtsp://admin:senha123@192.168.1.10:554/11")
    assert ok is True
    assert "Conectado" in msg
    cap.release.assert_called()


def test_testar_conexao_falso_quando_nao_le_frame():
    cap = _cap_mock(aberto=True, leu=False)
    with mock.patch("camera_seisa.porta_da_url_aberta", return_value=True):
        with mock.patch("cv2.VideoCapture", return_value=cap):
            ok, msg = testar_conexao("rtsp://admin:senha123@192.168.1.10:554/11")
    assert ok is False


def test_testar_conexao_url_vazia():
    ok, msg = testar_conexao("")
    assert ok is False
    assert msg


def test_abrir_stream_devolve_videocapture():
    cap = _cap_mock()
    with mock.patch("cv2.VideoCapture", return_value=cap) as criar:
        resultado = camera_seisa.abrir_stream("rtsp://x:554/11")
    import cv2
    criar.assert_called_once_with("rtsp://x:554/11", cv2.CAP_FFMPEG, [
        cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000,
        cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000])
    assert resultado is cap


# --- Config salvar / carregar ---

def test_config_salvar_carregar(tmp_path):
    caminho = tmp_path / "config.json"
    config = {"ip": "192.168.1.10", "usuario": "admin",
              "preset": "seisa_c7823w", "resolucao": "640x480",
              "fps": 15, "espelhar": True}
    assert salvar_config(str(caminho), config) is True
    lido = carregar_config(str(caminho))
    assert lido["ip"] == "192.168.1.10"
    assert lido["preset"] == "seisa_c7823w"
    assert lido["resolucao"] == "640x480"
    assert lido["fps"] == 15
    assert lido["espelhar"] is True


def test_config_carregar_arquivo_inexistente_usa_padrao(tmp_path):
    lido = carregar_config(str(tmp_path / "nao-existe.json"))
    assert lido["preset"] == "seisa_h616ws"
    assert lido["porta"] == 554
    assert lido["resolucao"] == "1280x720"


def test_config_carregar_arquivo_corrompido_usa_padrao(tmp_path):
    caminho = tmp_path / "config.json"
    caminho.write_text("{json quebrado", encoding="utf-8")
    lido = carregar_config(str(caminho))
    assert lido["preset"] == "seisa_h616ws"


# --- Webcam virtual sem pyvirtualcam ---

def test_disponivel_devolve_bool_sem_explodir_quando_falta_pyvirtualcam():
    with mock.patch.dict(sys.modules, {"pyvirtualcam": None}):
        resultado = webcam_virtual.disponivel()
    assert resultado is False


def test_disponivel_devolve_bool():
    assert isinstance(webcam_virtual.disponivel(), bool)


def test_enviar_frame_sem_ligar_levanta_erro():
    webcam_virtual.parar()
    with pytest.raises(RuntimeError, match="nao ligada"):
        webcam_virtual.enviar_frame(np.zeros((720, 1280, 3), dtype=np.uint8))
