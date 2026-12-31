# seisa_webcam.py - WebCal_Virtual_PC_Santa_Fontes: camera SEISA Wi-Fi como webcam no Zoom.
# Versao: 2026.12.31.17.24
"""App Tkinter. Le a camera SEISA pela rede e entrega o video como
webcam virtual para Zoom, Teams e Meet.

Pre-requisitos no PC:
1. OBS Studio instalado, aberto uma vez, com a Camera Virtual ligada.
   Sem o driver da Camera Virtual do OBS, a webcam virtual nao aparece.
2. Camera e PC na mesma rede Wi-Fi 2.4 GHz.

Uso: python seisa_webcam.py
     python seisa_webcam.py --testar-modulos   (nao abre janela)
"""

import json
import os
import queue
import subprocess
import sys
import threading
import time

import registro
from registro import mascarar_url, registrar_erro

VERSAO = "2026.12.31.17.24"
CONFIG_ARQUIVO = "config.json"

# Nome do arquivo de config ao lado do programa, mesmo quando e exe.
try:
    _BASE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    _BASE = os.getcwd()


def caminho_config():
    return os.path.join(_BASE, CONFIG_ARQUIVO)


CONFIG_PADRAO = {
    "ip": "",
    "porta": 554,
    "porta_http": 80,
    "usuario": "admin",
    "senha": "",
    "preset": "seisa_h616ws",
    "url_manual": "",
    "resolucao": "1280x720",
    "fps": 30,
    "espelhar": False,
}


def salvar_config(caminho, config):
    """Salva o dict de config em JSON. Devolve True se salvou."""
    try:
        dados = dict(CONFIG_PADRAO)
        dados.update(config or {})
        with open(caminho, "w", encoding="utf-8") as arq:
            json.dump(dados, arq, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def carregar_config(caminho):
    """Carrega o JSON de config. Se nao existir ou estiver ruim, usa o padrao."""
    dados = dict(CONFIG_PADRAO)
    try:
        with open(caminho, "r", encoding="utf-8") as arq:
            lido = json.load(arq)
        if isinstance(lido, dict):
            dados.update(lido)
    except Exception:
        pass
    return dados


def testar_modulos():
    """Modo --testar-modulos: testa os imports e sai. Nao abre janela.

    Sai com 0 se os essenciais (cv2, numpy, PIL) passarem.
    O pyvirtualcam e mostrado, mas nao reprova o teste sozinho.
    """
    essenciais_ok = True
    for nome in ("cv2", "numpy", "PIL"):
        try:
            __import__(nome)
            print("%s: OK" % nome)
        except Exception as exc:
            essenciais_ok = False
            print("%s: FALHOU - %s" % (nome, exc))
    try:
        __import__("pyvirtualcam")
        print("pyvirtualcam: OK")
    except Exception as exc:
        print("pyvirtualcam: FALHOU - %s" % exc)
        print("pyvirtualcam: instale com pip install pyvirtualcam e instale o OBS Studio.")
    if essenciais_ok:
        print("Modulos essenciais OK.")
        return 0
    print("Faltam modulos essenciais. Rode: pip install -r requirements.txt")
    return 1


# Nao e teste do pytest: o nome comeca com "test", mas e funcao do programa.
testar_modulos.__test__ = False  # type: ignore[attr-defined]


# --- Interface grafica (so importada quando o app abre de verdade) ---

def main():
    if "--testar-modulos" in sys.argv:
        sys.exit(testar_modulos())

    import tkinter as tk
    from tkinter import messagebox, scrolledtext, ttk

    import busca_rede
    import camera_seisa
    import webcam_virtual

    # Cria a pasta logs/ e o logs/erros.log na primeira abertura,
    # e registra a abertura (a senha nunca vai para o log).
    registro.inicializar_logs(VERSAO)
    registro.registrar("Programa aberto - versao %s" % VERSAO)

    config = carregar_config(caminho_config())

    janela = tk.Tk()
    janela.title("WebCal_Virtual_PC_Santa_Fontes %s" % VERSAO)
    janela.geometry("720x830")
    janela.minsize(680, 760)

    # --- Variaveis da tela ---
    var_ip = tk.StringVar(value=config.get("ip", ""))
    var_porta = tk.StringVar(value=str(config.get("porta", 554)))
    var_usuario = tk.StringVar(value=config.get("usuario", "admin"))
    var_senha = tk.StringVar(value=config.get("senha", ""))
    var_preset = tk.StringVar(value=config.get("preset", "seisa_h616ws"))
    var_url_manual = tk.StringVar(value=config.get("url_manual", ""))
    var_resolucao = tk.StringVar(value=config.get("resolucao", "1280x720"))
    var_fps = tk.StringVar(value=str(config.get("fps", 30)))
    var_espelhar = tk.BooleanVar(value=bool(config.get("espelhar", False)))
    var_mostrar_senha = tk.BooleanVar(value=False)

    estado = {
        "cap": None,
        "url_ativa": "",
        "previa": False,
        "virtual": False,
        "thread": None,
        "parar_thread": False,
        "ultimo_frame": None,
        "porta_http": int(config.get("porta_http", 80) or 80),
    }
    fila_frames = queue.Queue(maxsize=2)

    # --- Aviso fixo no topo ---
    aviso = tk.Label(
        janela,
        text=("Aviso: se a camera so funciona pelo aplicativo do celular, "
              "sem RTSP nem ONVIF, nenhum programa no PC abre ela.\n"
              "Camera e PC precisam estar na mesma rede Wi-Fi 2.4 GHz."),
        fg="#7a3b00", bg="#fff3cd", wraplength=680, justify="left")
    aviso.pack(fill="x", padx=8, pady=(8, 4))

    # --- Formulario ---
    form = tk.Frame(janela)
    form.pack(fill="x", padx=8, pady=4)

    def linha(rotulo, widget, coluna=0):
        tk.Label(form, text=rotulo).grid(row=linha.n, column=coluna * 2,
                                         sticky="w", padx=2, pady=2)
        widget.grid(row=linha.n, column=coluna * 2 + 1, sticky="ew",
                    padx=2, pady=2)
        linha.n += 1
    linha.n = 0

    ent_ip = tk.Entry(form, textvariable=var_ip, width=22)
    linha("IP da camera:", ent_ip)
    ent_porta = tk.Entry(form, textvariable=var_porta, width=8)
    linha("Porta RTSP:", ent_porta)
    ent_usuario = tk.Entry(form, textvariable=var_usuario, width=22)
    linha("Usuario:", ent_usuario)

    ent_senha = tk.Entry(form, textvariable=var_senha, width=22, show="*")
    linha("Senha:", ent_senha)

    def alternar_senha():
        ent_senha.config(show="" if var_mostrar_senha.get() else "*")
    chk_senha = tk.Checkbutton(form, text="Mostrar senha",
                               variable=var_mostrar_senha,
                               command=alternar_senha)
    chk_senha.grid(row=3, column=2, sticky="w")

    nomes_presets = list(camera_seisa.PRESETS.keys())
    rotulos_presets = [camera_seisa.PRESETS[k]["rotulo"] for k in nomes_presets]
    combo_preset = ttk.Combobox(form, values=rotulos_presets,
                                state="readonly", width=30)
    try:
        combo_preset.current(nomes_presets.index(var_preset.get()))
    except ValueError:
        combo_preset.current(0)
        var_preset.set(nomes_presets[0])
    combo_preset.grid(row=4, column=1, sticky="ew", padx=2, pady=2)
    tk.Label(form, text="Preset:").grid(row=4, column=0, sticky="w", padx=2, pady=2)

    def ao_trocar_preset(_evento=None):
        idx = combo_preset.current()
        if 0 <= idx < len(nomes_presets):
            var_preset.set(nomes_presets[idx])
    combo_preset.bind("<<ComboboxSelected>>", ao_trocar_preset)

    ent_url = tk.Entry(form, textvariable=var_url_manual, width=50)
    tk.Label(form, text="URL manual:").grid(row=5, column=0, sticky="w", padx=2, pady=2)
    ent_url.grid(row=5, column=1, columnspan=3, sticky="ew", padx=2, pady=2)
    tk.Label(form, text="(So vale com o preset URL manual)",
             fg="gray").grid(row=6, column=1, sticky="w", padx=2)

    combo_res = ttk.Combobox(form, textvariable=var_resolucao,
                             values=["1280x720", "640x480"],
                             state="readonly", width=12)
    tk.Label(form, text="Resolucao de saida:").grid(row=7, column=0, sticky="w", padx=2, pady=2)
    combo_res.grid(row=7, column=1, sticky="w", padx=2, pady=2)
    combo_fps = ttk.Combobox(form, textvariable=var_fps, values=["15", "30"],
                             state="readonly", width=8)
    tk.Label(form, text="FPS:").grid(row=7, column=2, sticky="w", padx=2, pady=2)
    combo_fps.grid(row=7, column=3, sticky="w", padx=2, pady=2)
    chk_esp = tk.Checkbutton(form, text="Espelhar imagem",
                             variable=var_espelhar)
    chk_esp.grid(row=8, column=1, sticky="w", padx=2, pady=2)

    form.columnconfigure(1, weight=1)
    form.columnconfigure(3, weight=1)

    # --- Botoes ---
    botoes = tk.Frame(janela)
    botoes.pack(fill="x", padx=8, pady=4)
    btn_testar = tk.Button(botoes, text="Testar conexao", width=16)
    btn_previa = tk.Button(botoes, text="Iniciar previa", width=16)
    btn_parar_previa = tk.Button(botoes, text="Parar previa", width=16)
    btn_virtual = tk.Button(botoes, text="Ligar webcam virtual", width=20)
    btn_desligar_virtual = tk.Button(botoes, text="Desligar webcam virtual", width=22)
    for b in (btn_testar, btn_previa, btn_parar_previa, btn_virtual,
              btn_desligar_virtual):
        b.pack(side="left", padx=3)

    # --- Pesquisar cameras na rede ---
    quadro_busca = tk.LabelFrame(janela, text="Pesquisar cameras na rede")
    quadro_busca.pack(fill="x", padx=8, pady=4)
    linha_busca = tk.Frame(quadro_busca)
    linha_busca.pack(fill="x", padx=4, pady=2)
    btn_buscar = tk.Button(linha_busca, text="Pesquisar cameras na rede", width=28)
    btn_buscar.pack(side="left", padx=3)
    btn_cancelar_busca = tk.Button(linha_busca, text="Cancelar", width=10,
                                   state="disabled")
    btn_cancelar_busca.pack(side="left", padx=3)
    btn_usar_camera = tk.Button(linha_busca, text="Usar esta camera", width=16)
    btn_usar_camera.pack(side="left", padx=3)
    var_busca = tk.StringVar(value="A busca so acha cameras na rede onde o PC esta.")
    lbl_busca = tk.Label(quadro_busca, textvariable=var_busca, anchor="w",
                         fg="#003366")
    lbl_busca.pack(fill="x", padx=4)
    barra_busca = ttk.Progressbar(quadro_busca, maximum=100, value=0)
    barra_busca.pack(fill="x", padx=4, pady=2)
    quadro_lista = tk.Frame(quadro_busca)
    quadro_lista.pack(fill="x", padx=4, pady=2)
    barra_lista = tk.Scrollbar(quadro_lista, orient="vertical")
    lista_busca = tk.Listbox(quadro_lista, height=5,
                             yscrollcommand=barra_lista.set)
    barra_lista.config(command=lista_busca.yview)
    lista_busca.pack(side="left", fill="x", expand=True)
    barra_lista.pack(side="left", fill="y")

    # Estado da busca (a busca roda em thread, nunca congela a janela).
    busca_estado = {
        "ativa": False,
        "parar": False,
        "thread": None,
        "resultados": [],
    }
    fila_busca = queue.Queue()

    # --- Previa ---
    lbl_previa = tk.Label(janela, text="Previa parada. Clique em Iniciar previa.",
                          bg="#222222", fg="white", width=80, height=14)
    lbl_previa.pack(fill="x", padx=8, pady=4)

    # --- Status e registro ---
    var_status = tk.StringVar(value="Pronto.")
    lbl_status = tk.Label(janela, textvariable=var_status, anchor="w",
                          fg="#003366")
    lbl_status.pack(fill="x", padx=8)
    txt_log = scrolledtext.ScrolledText(janela, height=8, state="disabled")
    txt_log.pack(fill="both", expand=True, padx=8, pady=4)

    # --- Botoes de log (o arquivo de log de erros que o Paulo pediu) ---
    linha_logs = tk.Frame(janela)
    linha_logs.pack(fill="x", padx=8, pady=(0, 8))
    btn_ver_registro = tk.Button(
        linha_logs, text="Ver registro", width=16,
        command=lambda: abrir_arquivo_log(registro.caminho_registro(),
                                          "Registro - logs/registro.log"))
    btn_ver_registro.pack(side="left", padx=3)
    btn_ver_erros = tk.Button(
        linha_logs, text="Ver erros", width=16,
        command=lambda: abrir_arquivo_log(registro.caminho_erros(),
                                          "Erros - logs/erros.log"))
    btn_ver_erros.pack(side="left", padx=3)
    tk.Label(linha_logs, text="Erros ficam em logs/erros.log, na pasta do programa.",
             fg="gray").pack(side="left", padx=6)

    def log(msg):
        txt_log.config(state="normal")
        txt_log.insert("end", "%s - %s\n" % (
            time.strftime("%H:%M:%S"), mascarar_url(msg)))
        txt_log.see("end")
        txt_log.config(state="disabled")
        var_status.set(mascarar_url(msg))

    def erro(msg):
        """Mostra o erro na tela E grava em logs/erros.log (mascarado)."""
        msg = mascarar_url(msg)
        log(msg)
        registrar_erro(msg)

    def abrir_arquivo_log(caminho, titulo):
        """Abre o log no Bloco de Notas. Se nao abrir, mostra numa janela."""
        try:
            subprocess.Popen(["notepad.exe", caminho])
            return
        except Exception:
            pass
        try:
            with open(caminho, "r", encoding="utf-8") as arq:
                conteudo = arq.read()
        except Exception as exc:
            messagebox.showwarning("WebCal_Virtual_PC_Santa_Fontes",
                                   "Nao consegui abrir o log: %s" % exc)
            return
        janela_log = tk.Toplevel(janela)
        janela_log.title(titulo)
        janela_log.geometry("640x420")
        texto = scrolledtext.ScrolledText(janela_log)
        texto.pack(fill="both", expand=True)
        texto.insert("end", conteudo)
        texto.config(state="disabled")

    def ler_config_tela():
        try:
            largura, altura = [int(x) for x in var_resolucao.get().split("x")]
        except Exception:
            largura, altura = 1280, 720
        return {
            "ip": var_ip.get().strip(),
            "porta": var_porta.get().strip(),
            "porta_http": estado.get("porta_http", 80),
            "usuario": var_usuario.get(),
            "senha": var_senha.get(),
            "preset": var_preset.get(),
            "url_manual": var_url_manual.get().strip(),
            "resolucao": var_resolucao.get(),
            "fps": var_fps.get(),
            "espelhar": bool(var_espelhar.get()),
            "_largura": largura,
            "_altura": altura,
        }

    def salvar_tela():
        cfg = ler_config_tela()
        cfg.pop("_largura", None)
        cfg.pop("_altura", None)
        salvar_config(caminho_config(), cfg)

    def montar_lista_urls():
        cfg = ler_config_tela()
        return camera_seisa.montar_urls(
            cfg["ip"], cfg["porta"], cfg["usuario"], cfg["senha"],
            cfg["preset"], cfg["url_manual"],
            porta_http=cfg["porta_http"])

    def parar_captura():
        estado["parar_thread"] = True
        estado["previa"] = False
        if estado["thread"] is not None:
            estado["thread"].join(timeout=2)
            estado["thread"] = None
        try:
            if estado["cap"] is not None:
                estado["cap"].release()
        except Exception:
            pass
        estado["cap"] = None

    def loop_captura():
        import cv2
        while not estado["parar_thread"]:
            cap = estado["cap"]
            if cap is None:
                break
            ok, frame = cap.read()
            if not ok or frame is None:
                log("A camera parou de mandar video. Verifique a rede.")
                break
            if var_espelhar.get():
                frame = cv2.flip(frame, 1)
            try:
                fila_frames.put_nowait(frame)
            except queue.Full:
                try:
                    fila_frames.get_nowait()
                except queue.Empty:
                    pass
                try:
                    fila_frames.put_nowait(frame)
                except queue.Full:
                    pass
            time.sleep(0.01)

    def atualizar_previa():
        try:
            frame = fila_frames.get_nowait()
            estado["ultimo_frame"] = frame
        except queue.Empty:
            frame = estado["ultimo_frame"]
        if frame is not None and estado["previa"]:
            try:
                import cv2
                from PIL import Image, ImageTk
                cfg = ler_config_tela()
                saida = cv2.resize(frame, (cfg["_largura"], cfg["_altura"]))
                if estado["virtual"]:
                    try:
                        webcam_virtual.enviar_frame(saida)
                    except Exception as exc:
                        erro("Webcam virtual falhou: %s" % exc)
                        desligar_virtual()
                altura_previa = 320
                largura_previa = int(altura_previa * saida.shape[1] / saida.shape[0])
                mini = cv2.resize(saida, (largura_previa, altura_previa))
                rgb = cv2.cvtColor(mini, cv2.COLOR_BGR2RGB)
                img = ImageTk.PhotoImage(Image.fromarray(rgb))
                lbl_previa.config(image=img, text="")
                lbl_previa.image = img  # type: ignore[attr-defined]
            except Exception as exc:
                erro("Erro na previa: %s" % exc)
        if estado["previa"] or estado["virtual"]:
            janela.after(33, atualizar_previa)

    def testar():
        salvar_tela()
        try:
            urls = montar_lista_urls()
        except ValueError as exc:
            # NAO usar "as erro" aqui: `erro` e a funcao de log definida
            # acima, e o `except ... as erro` a apagaria no fim do bloco,
            # quebrando o `erro(...)` la embaixo com UnboundLocalError
            # (foi o defeito da versao 16.53).
            messagebox.showwarning("WebCal_Virtual_PC_Santa_Fontes", str(exc))
            return
        log("Testando %d URL(s)..." % len(urls))
        url_ok, _ultimo_msg = camera_seisa.primeira_url_que_funciona(
            urls, timeout=6, ao_tentar=lambda _url, _ok, msg: log(msg))
        if url_ok:
            estado["url_ativa"] = url_ok
            messagebox.showinfo("WebCal_Virtual_PC_Santa_Fontes",
                                "Conexao OK.\nURL que funcionou:\n%s"
                                % mascarar_url(url_ok))
            return
        erro("Nenhuma URL funcionou para o IP %s. Veja logs/erros.log."
             % ler_config_tela()["ip"])
        messagebox.showwarning(
            "WebCal_Virtual_PC_Santa_Fontes",
            "Nenhuma URL funcionou.\n"
            "Veja o LEIA-ME: teste a URL no VLC e no ONVIF Device Manager. "
            "Se a camera so funciona pelo aplicativo, ela nao abre no PC.")

    def iniciar_previa():
        salvar_tela()
        if estado["previa"]:
            return
        try:
            urls = montar_lista_urls()
        except ValueError as exc:
            # Mesmo motivo do testar(): nunca "as erro" aqui.
            messagebox.showwarning("WebCal_Virtual_PC_Santa_Fontes", str(exc))
            return
        def _ao_tentar(url, _ok, msg):
            log("Tentando: %s" % mascarar_url(url))
            log(msg)

        url_ok, _ultimo_msg = camera_seisa.primeira_url_que_funciona(
            urls, timeout=6, ao_tentar=_ao_tentar)
        if not url_ok:
            erro("Nenhuma URL funcionou para o IP %s. Veja logs/erros.log."
                 % ler_config_tela()["ip"])
            messagebox.showwarning("WebCal_Virtual_PC_Santa_Fontes", "Nenhuma URL funcionou. Veja o registro.")
            return
        cap = camera_seisa.abrir_stream(url_ok)
        if not cap.isOpened():
            erro("Nao abriu o video: %s" % mascarar_url(url_ok))
            messagebox.showwarning("WebCal_Virtual_PC_Santa_Fontes", "Nao abriu o video: %s" % mascarar_url(url_ok))
            return
        parar_captura()
        estado["cap"] = cap
        estado["url_ativa"] = url_ok
        estado["previa"] = True
        estado["parar_thread"] = False
        estado["thread"] = threading.Thread(target=loop_captura, daemon=True)
        estado["thread"].start()
        lbl_previa.config(text="Conectando...")
        log("Previa ligada: %s" % mascarar_url(url_ok))
        janela.after(33, atualizar_previa)

    def parar_previa():
        parar_captura()
        if estado["virtual"]:
            desligar_virtual()
        lbl_previa.config(image="", text="Previa parada. Clique em Iniciar previa.")
        lbl_previa.image = None  # type: ignore[attr-defined]
        log("Previa parada.")

    def ligar_virtual():
        if estado["virtual"]:
            return
        if not estado["previa"]:
            messagebox.showwarning(
                "WebCal_Virtual_PC_Santa_Fontes",
                "Ligue a previa primeiro (botao Iniciar previa).")
            return
        if not webcam_virtual.disponivel():
            messagebox.showerror(
                "WebCal_Virtual_PC_Santa_Fontes",
                "pyvirtualcam nao instalado. Rode: pip install pyvirtualcam")
            return
        cfg = ler_config_tela()
        try:
            largura, altura = camera_seisa.validar_resolucao(
                cfg["_largura"], cfg["_altura"])
            fps = camera_seisa.validar_fps(cfg["fps"])
            webcam_virtual.iniciar(largura, altura, fps)
        except Exception as exc:
            erro("Webcam virtual falhou: %s" % exc)
            messagebox.showerror("WebCal_Virtual_PC_Santa_Fontes", str(exc))
            return
        estado["virtual"] = True
        log("Webcam virtual ligada (%dx%d, %d fps). "
            "No Zoom, escolha a webcam virtual." % (largura, altura, fps))

    def desligar_virtual():
        try:
            webcam_virtual.parar()
        except Exception:
            pass
        if estado["virtual"]:
            estado["virtual"] = False
            log("Webcam virtual desligada.")

    # --- Pesquisa de cameras na rede (roda em thread) ---
    def _botoes_busca(buscando):
        btn_buscar.config(state="disabled" if buscando else "normal")
        btn_cancelar_busca.config(state="normal" if buscando else "disabled")
        btn_usar_camera.config(state="disabled" if buscando else "normal")
        btn_testar.config(state="disabled" if buscando else "normal")
        btn_previa.config(state="disabled" if buscando else "normal")

    def _mostrar_resultados_busca(lista):
        busca_estado["resultados"] = list(lista)
        lista_busca.delete(0, "end")
        for item in lista:
            lista_busca.insert("end", busca_rede.linha_resultado(item))
        if lista:
            lista_busca.selection_set(0)

    def _verificar_busca():
        while True:
            try:
                tipo, dado = fila_busca.get_nowait()
            except queue.Empty:
                break
            if tipo == "faixa":
                busca_estado["faixa"] = dado
                var_busca.set("Procurando em %s ..." % dado)
            elif tipo == "progresso":
                atual, total, ip = dado
                try:
                    barra_busca.config(value=int(atual * 100 / max(total, 1)))
                except Exception:
                    pass
                faixa = busca_estado.get("faixa", "")
                var_busca.set("Procurando em %s ... %d/%d - %s" % (
                    faixa, atual, total, ip))
            elif tipo == "onvif":
                log("Descoberta ONVIF achou %d camera(s)." % dado)
            elif tipo == "fim":
                busca_estado["ativa"] = False
                _mostrar_resultados_busca(dado)
                _botoes_busca(False)
                barra_busca.config(value=100)
                if dado:
                    var_busca.set("Busca pronta: %d camera(s) achada(s). "
                                  "Clique duas vezes numa camera para usar ela."
                                  % len(dado))
                    log("Busca pronta: %d camera(s) achada(s)." % len(dado))
                else:
                    var_busca.set("Busca pronta: nenhuma camera achada "
                                  "nesta rede. Veja o LEIA-ME.")
                    log("Busca pronta: nenhuma camera achada nesta rede.")
            elif tipo == "cancelado":
                busca_estado["ativa"] = False
                _botoes_busca(False)
                barra_busca.config(value=0)
                var_busca.set("Busca cancelada.")
                log("Busca cancelada.")
            elif tipo == "erro":
                busca_estado["ativa"] = False
                _botoes_busca(False)
                barra_busca.config(value=0)
                var_busca.set("A busca falhou: %s" % dado)
                erro("A busca falhou: %s" % dado)
        if busca_estado["ativa"]:
            janela.after(200, _verificar_busca)

    def _thread_busca():
        try:
            _ip_local, faixa = busca_rede.ip_local_e_faixa()
            busca_estado["faixa"] = faixa
            fila_busca.put(("faixa", faixa))
            onvif = busca_rede.descoberta_onvif(timeout=5)
            if busca_estado["parar"]:
                fila_busca.put(("cancelado", None))
                return
            fila_busca.put(("onvif", len(onvif)))
            portas = busca_rede.escanear_rede(
                faixa=faixa,
                progresso=lambda a, t, i: fila_busca.put(("progresso", (a, t, i))),
                parar=lambda: busca_estado["parar"])
            if busca_estado["parar"]:
                fila_busca.put(("cancelado", None))
                return
            lista = busca_rede.juntar_resultados(portas, onvif)
            fila_busca.put(("fim", lista))
        except Exception as exc:
            fila_busca.put(("erro", str(exc)))

    def iniciar_busca():
        if busca_estado["ativa"]:
            return
        salvar_tela()
        busca_estado["parar"] = False
        busca_estado["ativa"] = True
        busca_estado["resultados"] = []
        lista_busca.delete(0, "end")
        barra_busca.config(value=0)
        var_busca.set("Procurando cameras na rede... Pode levar 1 a 2 minutos.")
        log("Pesquisando cameras na rede...")
        _botoes_busca(True)
        busca_estado["thread"] = threading.Thread(target=_thread_busca,
                                                  daemon=True)
        busca_estado["thread"].start()
        janela.after(200, _verificar_busca)

    def cancelar_busca():
        busca_estado["parar"] = True
        var_busca.set("Cancelando a busca...")
        log("Cancelando a busca...")

    def usar_camera_selecionada():
        selecao = lista_busca.curselection()
        if not selecao:
            messagebox.showwarning(
                "WebCal_Virtual_PC_Santa_Fontes",
                "Escolha uma camera na lista da busca primeiro.")
            return
        linha = lista_busca.get(selecao[0])
        ip_achado = linha.split(" — ")[0].strip()
        item = None
        for achado in busca_estado["resultados"]:
            if achado.get("ip") == ip_achado:
                item = achado
                break
        var_ip.set(ip_achado)
        if item is not None:
            portas = item.get("portas") or []
            # Porta HTTP detectada na busca: 80, ou 8080 quando a
            # camera so tem a 8080 aberta (caso da .49 na foto).
            # As URLs MJPEG passam a usar essa porta, e nao mais a 80 fixa.
            try:
                estado["porta_http"] = int(item.get("porta_http") or 80)
            except (TypeError, ValueError):
                estado["porta_http"] = 80 if 80 in portas else (
                    8080 if 8080 in portas else 80)
            if 554 in portas:
                var_porta.set("554")
            # A porta RTSP continua 554 mesmo sem a 554 aberta: o RTSP
            # tenta a 554 padrao e o teste descarta rapido se fechada.
            suspeito = item.get("suspeito") or ""
            if "SEISA" in suspeito or suspeito == "ONVIF":
                var_preset.set("seisa_h616ws")
                try:
                    combo_preset.current(nomes_presets.index("seisa_h616ws"))
                except ValueError:
                    pass
                log("Camera %s: preset SEISA JK-H616WS sugerido." % ip_achado)
            log("Camera %s: porta HTTP %s." % (ip_achado, estado["porta_http"]))
        salvar_tela()
        log("IP preenchido: %s. Agora clique em Testar conexao." % ip_achado)

    btn_buscar.config(command=iniciar_busca)
    btn_cancelar_busca.config(command=cancelar_busca)
    btn_usar_camera.config(command=usar_camera_selecionada)
    lista_busca.bind("<Double-Button-1>",
                     lambda _e: usar_camera_selecionada())

    btn_testar.config(command=testar)
    btn_previa.config(command=iniciar_previa)
    btn_parar_previa.config(command=parar_previa)
    btn_virtual.config(command=ligar_virtual)
    btn_desligar_virtual.config(command=desligar_virtual)

    def ao_fechar():
        salvar_tela()
        desligar_virtual()
        parar_captura()
        janela.destroy()

    janela.protocol("WM_DELETE_WINDOW", ao_fechar)
    log("WebCal_Virtual_PC_Santa_Fontes %s pronta. Digite o IP, escolha o preset e clique em Testar conexao." % VERSAO)
    janela.mainloop()


if __name__ == "__main__":
    main()
