# webcam_virtual.py - Webcam virtual com pyvirtualcam (import preguicoso).
# Versao: 2026.12.31.17.24
"""Envia frames para a webcam virtual do Windows.

O pyvirtualcam so e importado DENTRO das funcoes, nunca no topo.
Assim o programa abre e o --testar-modulos roda mesmo sem ele.

No Windows, o pyvirtualcam precisa do driver da Camera Virtual
do OBS Studio instalado. Sem esse driver, iniciar() levanta
RuntimeError com a instrucao em portugues.
"""

_camera = None
_largura = 0
_altura = 0
_fps = 30

MENSAGEM_SEM_DRIVER = (
    "Webcam virtual nao encontrada. Instale o OBS Studio, abra o OBS "
    "uma vez e ligue a Camera Virtual, depois tente de novo."
)


def disponivel():
    """True se o pyvirtualcam importa, False se ele falta. Nunca explode."""
    try:
        import pyvirtualcam  # noqa: F401
        return True
    except Exception:
        return False


def esta_ligada():
    """True se a webcam virtual esta ligada agora."""
    return _camera is not None


def iniciar(largura, altura, fps=30):
    """Liga a webcam virtual com a resolucao e o FPS dados.

    Levanta RuntimeError com texto claro se o driver nao existir.
    """
    global _camera, _largura, _altura, _fps
    try:
        from camera_seisa import validar_fps, validar_resolucao
        largura, altura = validar_resolucao(largura, altura)
        fps = validar_fps(fps)
    except ImportError:
        # Se camera_seisa nao estiver no caminho, valida aqui mesmo.
        if (int(largura), int(altura)) not in [(1280, 720), (640, 480)]:
            raise ValueError("Resolucao invalida. Use 1280x720 ou 640x480.")
        if int(fps) not in [15, 30]:
            raise ValueError("FPS invalido. Use 15 ou 30.")

    if _camera is not None:
        parar()
    try:
        import pyvirtualcam
        from pyvirtualcam import PixelFormat
    except ImportError as exc:
        raise RuntimeError(MENSAGEM_SEM_DRIVER + " (pyvirtualcam: %s)" % exc)
    try:
        _camera = pyvirtualcam.Camera(
            width=int(largura), height=int(altura), fps=int(fps),
            fmt=PixelFormat.BGR, print_fps=False)
    except Exception as exc:
        _camera = None
        raise RuntimeError(MENSAGEM_SEM_DRIVER + " (detalhe: %s)" % exc)
    _largura = int(largura)
    _altura = int(altura)
    _fps = int(fps)
    return True


def enviar_frame(frame_bgr):
    """Envia um frame BGR (numpy) para a webcam virtual.

    O frame precisa ter o tamanho da webcam ligada. Se for de outro
    tamanho, ele e redimensionado para o tamanho certo.
    """
    if _camera is None:
        raise RuntimeError("Webcam virtual nao ligada. Clique em Ligar webcam virtual.")
    if frame_bgr is None:
        return
    frame = frame_bgr
    try:
        altura, largura = frame.shape[0], frame.shape[1]
    except Exception:
        raise ValueError("Frame invalido para a webcam virtual.")
    if (largura, altura) != (_largura, _altura):
        import cv2
        frame = cv2.resize(frame, (_largura, _altura))
    try:
        _camera.send(frame)
    except Exception as exc:
        raise RuntimeError("Falha ao enviar frame para a webcam virtual: %s" % exc)
    try:
        _camera.sleep_until_next_frame()
    except Exception:
        pass


def parar():
    """Desliga a webcam virtual. Nao explode se ja estiver desligada."""
    global _camera, _largura, _altura
    if _camera is None:
        return
    try:
        _camera.close()
    except Exception:
        pass
    _camera = None
    _largura = 0
    _altura = 0


if __name__ == "__main__":
    # Teste rapido: liga a webcam virtual e envia 5 segundos de tela verde.
    import numpy as np

    try:
        iniciar(1280, 720, 30)
        print("Webcam virtual ligada. Enviando tela verde por 5 segundos...")
        verde = np.full((720, 1280, 3), (0, 255, 0), dtype=np.uint8)
        for _ in range(150):
            enviar_frame(verde)
        print("Teste OK. Para usar a camera de verdade, execute seisa_webcam.py")
    except RuntimeError as exc:
        print(exc)
    finally:
        parar()
