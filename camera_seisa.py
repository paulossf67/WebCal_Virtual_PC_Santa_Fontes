# camera_seisa.py - Logica pura da camera SEISA (sem Tkinter).
# Versao: 2026.12.31.17.24
"""Monta as URLs candidatas da camera SEISA e testa a conexao.

Nenhuma URL aqui e garantida. Cada modelo SEISA usa um caminho
diferente. O programa testa as candidatas uma por uma e mostra
qual funcionou. Se nenhuma funcionar, a camera pode ser so de
aplicativo (sem RTSP, sem ONVIF e sem MJPEG) e nenhum programa
no PC consegue abrir ela.

Correcoes desta versao: as URLs MJPEG usam a porta HTTP detectada
na busca (80 ou 8080), e nao mais a 80 fixa; o teste verifica se
a porta esta aberta antes de chamar o OpenCV; a abertura usa o
backend ffmpeg com timeout de 6 s; e nenhuma URL com senha vai
para o log sem passar por mascarar_url().
"""

import os

# Silencia o barulho do OpenCV no console antes de importar o cv2.
os.environ.setdefault("OPENCV_LOG_LEVEL", "OFF")
# Limite de 5 s por operacao de rede do ffmpeg (em microssegundos).
# Medido aqui com um servidor RTSP falso que aceita e fica calado:
# sem esta opcao o OpenCV esperava 30,2 s; com ela, 5,3 s. Sem ela,
# o aviso "Stream timeout triggered after 30101 ms" aparecia no
# terminal do Paulo mesmo com o limite de 6 s por thread, porque a
# thread do ffmpeg continuava viva em segundo plano.
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp|timeout;5000000")

import socket
import threading
from urllib.parse import quote, urlparse

import registro
from registro import mascarar_url, registrar_erro

VERSAO = "2026.12.31.17.24"

RESOLUCOES_VALIDAS = [(1280, 720), (640, 480)]
FPS_VALIDOS = [15, 30]

# Cada preset tem: rotulo, descricao e a lista de modelos de URL.
# {ip} = endereco da camera, {porta} = porta RTSP (padrao 554),
# {porta_http} = porta HTTP detectada na busca (80 ou 8080),
# {usuario} e {senha} ja chegam codificados para URL.
PRESETS = {
    "seisa_h616ws": {
        "rotulo": "SEISA JK-H616WS",
        "descricao": "Modelo SEISA mais comum. Primeiro tenta MJPEG na porta HTTP detectada.",
        "urls": [
            "http://{ip}:{porta_http}/videostream.cgi?user={usuario}&pwd={senha}",
            "http://{ip}:{porta_http}/videostream.cgi?user={usuario}&password={senha}",
            "http://{ip}:{porta_http}/videostream.cgi?usr={usuario}&pwd={senha}",
            "http://{usuario}:{senha}@{ip}:{porta_http}/user/videostream.cgi",
            "rtsp://{usuario}:{senha}@{ip}:{porta}/11",
            "rtsp://{usuario}:{senha}@{ip}:{porta}/live/ch00_0",
        ],
        "tipos": ["video", "video", "video", "video", "video", "video"],
    },
    "seisa_c7823w": {
        "rotulo": "SEISA JK-C7823W",
        "descricao": "Primeira candidata e foto (snapshot), nao video. Depois tenta video.",
        "urls": [
            "http://{ip}:{porta_http}/snapshot.cgi?user={usuario}&pwd={senha}",
            "http://{ip}:{porta_http}/videostream.cgi?user={usuario}&pwd={senha}",
            "http://{ip}:{porta_http}/videostream.cgi?user={usuario}&password={senha}",
            "rtsp://{usuario}:{senha}@{ip}:{porta}/11",
            "rtsp://{usuario}:{senha}@{ip}:{porta}/live/ch00_0",
        ],
        "tipos": ["foto", "video", "video", "video", "video"],
    },
    "seisa_rtsp_generico": {
        "rotulo": "SEISA RTSP generico",
        "descricao": "So RTSP, porta 554. Tenta os caminhos mais comuns.",
        "urls": [
            "rtsp://{usuario}:{senha}@{ip}:{porta}/stream1",
            "rtsp://{usuario}:{senha}@{ip}:{porta}/live/ch00_0",
            "rtsp://{usuario}:{senha}@{ip}:{porta}/11",
            "rtsp://{usuario}:{senha}@{ip}:{porta}/h264Preview_01_main",
            "rtsp://{usuario}:{senha}@{ip}:{porta}/cam/realmonitor?channel=1&subtype=0",
        ],
        "tipos": ["video", "video", "video", "video", "video"],
    },
    "mjpeg_generico": {
        "rotulo": "MJPEG generico",
        "descricao": "Video MJPEG por HTTP, na porta HTTP detectada.",
        "urls": [
            "http://{ip}:{porta_http}/videostream.cgi?user={usuario}&pwd={senha}",
            "http://{ip}:{porta_http}/video/mjpg.cgi",
        ],
        "tipos": ["video", "video"],
    },
    "url_manual": {
        "rotulo": "URL manual",
        "descricao": "Usa so a URL digitada no campo URL manual.",
        "urls": [],
        "tipos": [],
    },
}


def _codificar(texto):
    """Codifica usuario/senha para caber na URL (ex.: @ vira %40)."""
    return quote(str(texto), safe="")


def validar_porta(porta):
    """Devolve a porta como int ou levanta ValueError com texto claro."""
    try:
        porta = int(porta)
    except (TypeError, ValueError):
        raise ValueError("Porta invalida. Use um numero, por exemplo 554.")
    if porta < 1 or porta > 65535:
        raise ValueError("Porta invalida. Use um numero de 1 a 65535.")
    return porta


def validar_resolucao(largura, altura):
    """Devolve (largura, altura) ou levanta ValueError."""
    try:
        largura = int(largura)
        altura = int(altura)
    except (TypeError, ValueError):
        raise ValueError("Resolucao invalida. Use 1280x720 ou 640x480.")
    if (largura, altura) not in RESOLUCOES_VALIDAS:
        raise ValueError("Resolucao invalida. Use 1280x720 ou 640x480.")
    return (largura, altura)


def validar_fps(fps):
    """Devolve o FPS como int ou levanta ValueError."""
    try:
        fps = int(fps)
    except (TypeError, ValueError):
        raise ValueError("FPS invalido. Use 15 ou 30.")
    if fps not in FPS_VALIDOS:
        raise ValueError("FPS invalido. Use 15 ou 30.")
    return fps


def montar_urls(ip, porta=554, usuario="admin", senha="", preset="seisa_h616ws",
                url_manual=None, porta_http=80):
    """Devolve a lista ORDENADA de URLs candidatas para tentar.

    A ordem importa: o programa testa na ordem da lista e para
    na primeira que funcionar. As URLs MJPEG usam `porta_http`
    (80 ou 8080, a porta HTTP detectada na busca); as RTSP usam
    `porta` (554 por padrao).
    """
    if not ip or not str(ip).strip():
        raise ValueError("Digite o IP da camera.")
    ip = str(ip).strip()
    porta = validar_porta(porta)
    porta_http = validar_porta(porta_http)
    if preset not in PRESETS:
        validos = ", ".join(sorted(PRESETS))
        raise ValueError(
            "Preset desconhecido: %s. Presets validos: %s." % (preset, validos)
        )
    if preset == "url_manual":
        if not url_manual or not str(url_manual).strip():
            raise ValueError("Digite a URL manual.")
        return [str(url_manual).strip()]

    usuario_cod = _codificar(usuario)
    senha_cod = _codificar(senha)
    urls = []
    for modelo in PRESETS[preset]["urls"]:
        urls.append(modelo.format(
            ip=ip, porta=porta, porta_http=porta_http,
            usuario=usuario_cod, senha=senha_cod))
    return urls


def montar_urls_detalhadas(ip, porta=554, usuario="admin", senha="",
                           preset="seisa_h616ws", url_manual=None,
                           porta_http=80):
    """Igual a montar_urls, mas marca cada URL como 'foto' ou 'video'."""
    urls = montar_urls(ip, porta, usuario, senha, preset, url_manual,
                       porta_http=porta_http)
    if preset == "url_manual":
        return [{"url": urls[0], "tipo": "video"}]
    tipos = PRESETS[preset]["tipos"]
    return [{"url": url, "tipo": tipos[i]} for i, url in enumerate(urls)]


def _silenciar_opencv():
    """Tenta silenciar os avisos do OpenCV no console. Nunca explode."""
    try:
        import cv2
        cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_SILENT)
    except Exception:
        pass


def _criar_captura(cv2, url):
    """VideoCapture com limite de 5 s para abrir e para ler.

    Os limites precisam ir na criacao: com cap.set() depois de
    aberto eles nao valem.
    """
    return cv2.VideoCapture(url, cv2.CAP_FFMPEG, [
        cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000,
        cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000])


def _tentar_abrir(url):
    """Abre a URL com o OpenCV (backend ffmpeg) e le 1 frame.

    Devolve (ok, mensagem) com a URL sempre mascarada.
    """
    _silenciar_opencv()
    try:
        import cv2
    except ImportError:
        return (False, "OpenCV (cv2) nao instalado. Rode: pip install opencv-python")
    cap = None
    try:
        cap = _criar_captura(cv2, url)
        if not cap.isOpened():
            return (False, "Nao abriu: %s" % mascarar_url(url))
        ok, frame = cap.read()
        if not ok or frame is None:
            return (False, "Abriu mas nao leu nenhum frame: %s"
                    % mascarar_url(url))
        return (True, "Conectado: %s" % mascarar_url(url))
    except Exception as exc:
        return (False, "Erro ao testar %s: %s" % (mascarar_url(url), exc))
    finally:
        try:
            if cap is not None:
                cap.release()
        except Exception:
            pass


def porta_da_url_aberta(url, timeout=1):
    """True se a porta da URL responde, False se fechada.

    Devolve True quando a URL nao tem host/porta para verificar,
    para o OpenCV tentar do mesmo jeito. Nunca explode.
    """
    try:
        partes = urlparse(str(url).strip())
        host = partes.hostname
        if not host:
            return True
        porta = partes.port
        if porta is None:
            porta = 554 if partes.scheme == "rtsp" else 80
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            return sock.connect_ex((host, int(porta))) == 0
        finally:
            sock.close()
    except Exception:
        return False


def _porta_e_host_da_url(url):
    """Devolve (host, porta) da URL para a mensagem de porta fechada."""
    try:
        partes = urlparse(str(url).strip())
        porta = partes.port
        if porta is None:
            porta = 554 if partes.scheme == "rtsp" else 80
        return (partes.hostname or "", int(porta))
    except Exception:
        return ("", 0)


def testar_conexao(url, timeout=6):
    """Testa uma URL. Devolve (True/False, mensagem curta, mascarada).

    Primeiro verifica se a porta da URL esta aberta com socket
    rapido (1 s). Porta fechada devolve False na hora, sem chamar
    o OpenCV — era isso que fazia o teste da foto demorar minutos.
    Depois a abertura roda numa thread e o teste desiste depois
    de `timeout` segundos (padrao 6 s).
    """
    if not url or not str(url).strip():
        return (False, "URL vazia.")
    url = str(url).strip()
    if not porta_da_url_aberta(url, timeout=1):
        host, porta = _porta_e_host_da_url(url)
        msg = ("Porta %s fechada em %s. A camera nao responde nessa "
               "porta. URL: %s" % (porta, host, mascarar_url(url)))
        registrar_erro(msg)
        return (False, msg)
    resultado = {}

    def _rodar():
        resultado["valor"] = _tentar_abrir(url)

    thread = threading.Thread(target=_rodar, daemon=True)
    thread.start()
    thread.join(timeout=timeout)
    if thread.is_alive():
        msg = "Tempo esgotado (%ss) ao testar: %s" % (timeout, mascarar_url(url))
        registrar_erro(msg)
        return (False, msg)
    return resultado.get("valor", (False, "Teste sem resposta: %s"
                                  % mascarar_url(url)))


# Nao e teste do pytest: o nome comeca com "test", mas e funcao do programa.
testar_conexao.__test__ = False  # type: ignore[attr-defined]


def primeira_url_que_funciona(urls, timeout=6, ao_tentar=None):
    """Tenta cada URL ate uma funcionar. Devolve (url_ou_None, ultimo_msg).

    O laco vivia duplicado em testar() e iniciar_previa() — e era
    no caminho de falha dele que o UnboundLocalError aparecia.
    Agora o laco e um so, testavel, e as duas telas usam ele.
    `ao_tentar(url, ok, msg)` e chamado a cada tentativa, se dado,
    para a tela mostrar o que esta acontecendo. Nunca explode:
    se `urls` for vazia, devolve (None, "Nenhuma URL para testar.").
    """
    ultimo_msg = "Nenhuma URL para testar."
    for url in urls or []:
        ok, msg = testar_conexao(url, timeout=timeout)
        ultimo_msg = msg
        if ao_tentar is not None:
            try:
                ao_tentar(url, ok, msg)
            except Exception:
                pass
        if ok:
            return (url, msg)
    return (None, ultimo_msg)


def abrir_stream(url):
    """Devolve um cv2.VideoCapture aberto para a URL (backend ffmpeg).

    Quem chama deve conferir cap.isOpened() e chamar cap.release()
    quando terminar.
    """
    _silenciar_opencv()
    import cv2
    return _criar_captura(cv2, url)
