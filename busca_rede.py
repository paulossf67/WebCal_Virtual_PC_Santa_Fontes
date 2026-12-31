# busca_rede.py - Pesquisa de cameras na rede (so biblioteca padrao).
# Versao: 2026.12.31.17.24
"""Descobre cameras na rede local do PC.

Duas formas, juntas:
1. Descoberta ONVIF (WS-Discovery): rapida, acha cameras ONVIF
   e devolve o endereco ONVIF delas.
2. Escaneamento de portas: varre a faixa 192.168.x.1 a .254 e
   anota em quais portas de camera cada IP responde.

Nenhuma senha e enviada em nenhuma das duas formas. Aparecer na
lista nao garante que a camera abre: ainda precisa clicar em
Testar conexao. Camera so de aplicativo (sem RTSP, sem ONVIF e
sem MJPEG) nao abre no PC mesmo que apareca na busca.
"""

import re
import socket
import urllib.request
from concurrent.futures import ThreadPoolExecutor

VERSAO = "2026.12.31.17.24"

PORTAS_CAMERA = [80, 554, 8554, 8899, 5000, 34567, 8080]
MARCAS_HTTP = ["seisa", "hikvision", "dahua", "xiongmai", "icsee"]


def ip_local_e_faixa():
    """Descobre o IP local e a faixa /24 dele.

    Devolve (ip_local, faixa), por exemplo ("192.168.1.5", "192.168.1.0/24").
    O socket UDP para 8.8.8.8 nao envia trafego: ele so pergunta ao
    sistema qual interface sairia para fora. Se falhar, devolve a
    faixa padrao 192.168.1.0/24 com o IP vazio.
    """
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect(("8.8.8.8", 80))
            ip = sock.getsockname()[0]
        finally:
            sock.close()
        partes = str(ip).split(".")
        if len(partes) != 4:
            raise ValueError("IP local invalido: %s" % ip)
        faixa = "%s.%s.%s.0/24" % (partes[0], partes[1], partes[2])
        return (ip, faixa)
    except Exception:
        return ("", "192.168.1.0/24")


def listar_ips_da_faixa(rede):
    """Devolve a lista de IPs .1 a .254 da faixa /24 dada.

    Aceita "192.168.1.0/24" ou "192.168.1.0". Levanta ValueError
    se a rede nao tiver 4 partes numericas.
    """
    base = str(rede).strip().split("/")[0]
    partes = base.split(".")
    if len(partes) != 4:
        raise ValueError("Rede invalida: %s. Use, por exemplo, 192.168.1.0/24." % rede)
    try:
        numeros = [int(p) for p in partes]
    except ValueError:
        raise ValueError("Rede invalida: %s. Use, por exemplo, 192.168.1.0/24." % rede)
    prefixo = "%d.%d.%d" % (numeros[0], numeros[1], numeros[2])
    return ["%s.%d" % (prefixo, i) for i in range(1, 255)]


def porta_aberta(ip, porta, timeout=0.4):
    """True se a porta responde, False se nao responde. Nunca explode."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            return sock.connect_ex((ip, int(porta))) == 0
        finally:
            sock.close()
    except Exception:
        return False


def _suspeito_por_portas(portas):
    """Classifica o IP pelas portas abertas."""
    portas = set(portas or [])
    if 80 in portas and 554 in portas:
        return "possivel SEISA"
    if portas:
        return "possivel camera"
    return ""


def porta_http_de(portas):
    """Devolve a porta HTTP provavel da camera.

    80 se a 80 estiver aberta, senao 8080 se a 8080 estiver aberta,
    senao 80 (padrao). Foi o caso da foto: a camera .49 so tinha
    a 8080 aberta, e o programa tentava a 80 fixa.
    """
    portas = set(portas or [])
    if 80 in portas:
        return 80
    if 8080 in portas:
        return 8080
    return 80


def escanear_ip(ip, portas=None):
    """Escaneia um IP. Devolve {"ip", "portas", "suspeito", "porta_http"} ou None.

    Devolve None quando nenhuma porta de camera responde.
    """
    portas = list(portas) if portas is not None else list(PORTAS_CAMERA)
    abertas = [p for p in portas if porta_aberta(ip, p)]
    if not abertas:
        return None
    return {"ip": ip, "portas": sorted(abertas),
            "suspeito": _suspeito_por_portas(abertas),
            "porta_http": porta_http_de(abertas)}


def identificar_por_http(ip, timeout=2):
    """Tenta adivinhar a marca pela pagina inicial HTTP do IP.

    Le o cabecalho Server e um pedaco do corpo procurando
    "seisa", "hikvision", "dahua", "xiongmai" ou "icsee" sem
    diferenciar maiuscula. Devolve a marca achada (ex.: "seisa")
    ou "" quando nada foi achado. Nunca envia senha.
    """
    try:
        requisicao = urllib.request.Request(
            "http://%s/" % ip,
            headers={"User-Agent": "WebCal_Virtual_PC_Santa_Fontes"})
        with urllib.request.urlopen(requisicao, timeout=timeout) as resposta:
            servidor = str(resposta.headers.get("Server", "") or "")
            corpo = resposta.read(4096).decode("utf-8", errors="ignore")
    except Exception:
        return ""
    texto = (servidor + " " + corpo).lower()
    for marca in MARCAS_HTTP:
        if marca in texto:
            return marca
    return ""


def parse_resposta_onvif(texto):
    """Extrai IP e XAddr de uma resposta WS-Discovery ONVIF.

    Devolve {"ip", "xaddr", "suspeito": "ONVIF"} ou None quando
    o texto nao traz nenhum endereco http com IP.
    """
    if not texto:
        return None
    texto = str(texto)
    xaddr = ""
    achado = re.search(
        r"<[^>]*XAddr[^>]*>\s*(https?://[^\s<]+)\s*</[^>]*XAddr\s*>",
        texto, re.IGNORECASE)
    if achado:
        xaddr = achado.group(1).strip()
    else:
        achado = re.search(r"https?://(\d+\.\d+\.\d+\.\d+)(?::\d+)?[^\s\"'<]*",
                           texto)
        if achado:
            xaddr = achado.group(0)
    if not xaddr:
        return None
    ip_achado = re.search(r"(\d+\.\d+\.\d+\.\d+)", xaddr)
    if not ip_achado:
        return None
    return {"ip": ip_achado.group(1), "xaddr": xaddr, "suspeito": "ONVIF"}


def descoberta_onvif(timeout=5):
    """Descoberta ONVIF por WS-Discovery (multicast UDP).

    Devolve uma lista de dicts {"ip", "xaddr", "suspeito": "ONVIF"}.
    Se a rede bloquear multicast, devolve [] sem erro.
    """
    probe = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" '
        'xmlns:wsa="http://schemas.xmlsoap.org/ws/2004/08/addressing" '
        'xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery" '
        'xmlns:dn="http://www.onvif.org/ver10/network/wsdl">'
        '<s:Header><wsa:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</wsa:Action>'
        '<wsa:MessageID>urn:uuid:webcal-virtual-pc-santa-fontes</wsa:MessageID>'
        '<wsa:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</wsa:To></s:Header>'
        '<s:Body><d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types></d:Probe></s:Body>'
        '</s:Envelope>'
    ).encode("utf-8")
    achados = {}
    sock = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        sock.sendto(probe, ("239.255.255.250", 3702))
        while True:
            try:
                dados, _origem = sock.recvfrom(65535)
            except socket.timeout:
                break
            except Exception:
                break
            item = parse_resposta_onvif(dados.decode("utf-8", errors="ignore"))
            if item is not None:
                achados[item["ip"]] = item
    except Exception:
        return []
    finally:
        try:
            if sock is not None:
                sock.close()
        except Exception:
            pass
    return [achados[ip] for ip in sorted(achados)]


def _ordenar_ip(ip):
    try:
        return tuple(int(p) for p in str(ip).split("."))
    except Exception:
        return (999, 999, 999, 999)


def juntar_resultados(portas_lista, onvif_lista):
    """Une os dois tipos de resultado por IP, sem duplicar.

    Quem veio do ONVIF fica com suspeito "ONVIF". As portas dos
    dois lados sao unidas. Devolve a lista ordenada por IP.
    """
    unidos = {}
    for item in portas_lista or []:
        ip = item.get("ip")
        if not ip:
            continue
        portas_item = sorted(set(item.get("portas") or []))
        unidos[ip] = {"ip": ip,
                      "portas": portas_item,
                      "suspeito": item.get("suspeito") or "",
                      "porta_http": item.get("porta_http")
                      or porta_http_de(portas_item)}
        if item.get("xaddr"):
            unidos[ip]["xaddr"] = item["xaddr"]
    for item in onvif_lista or []:
        ip = item.get("ip")
        if not ip:
            continue
        if ip in unidos:
            unidos[ip]["suspeito"] = "ONVIF"
            unidos[ip]["portas"] = sorted(
                set(unidos[ip].get("portas") or []) | set(item.get("portas") or []))
            unidos[ip]["porta_http"] = porta_http_de(unidos[ip]["portas"])
            if item.get("xaddr"):
                unidos[ip]["xaddr"] = item["xaddr"]
        else:
            portas_item = sorted(set(item.get("portas") or []))
            novo = {"ip": ip,
                    "portas": portas_item,
                    "suspeito": "ONVIF",
                    "porta_http": item.get("porta_http")
                    or porta_http_de(portas_item)}
            if item.get("xaddr"):
                novo["xaddr"] = item["xaddr"]
            unidos[ip] = novo
    return [unidos[ip] for ip in sorted(unidos, key=_ordenar_ip)]


def linha_resultado(item):
    """Uma linha pronta para a lista da tela, ex.:
    192.168.1.10 — portas 80, 554 — possivel SEISA"""
    portas = ", ".join(str(p) for p in sorted(item.get("portas") or []))
    texto_portas = "portas %s" % portas if portas else "sem portas de camera"
    suspeito = item.get("suspeito") or "possivel camera"
    return "%s — %s — %s" % (item.get("ip", "?"), texto_portas, suspeito)


def escanear_rede(faixa=None, portas=None, timeout=0.4, max_workers=50,
                  progresso=None, parar=None):
    """Varre a faixa inteira e devolve a lista de IPs com camera.

    Cada item e {"ip", "portas", "suspeito", "porta_http"}. A lista
    sai ordenada por IP. `progresso(atual, total, ip)` e chamado a
    cada IP. `parar()` e checado a cada IP e aborta limpo (devolve
    o que ja foi achado ate ali). Se a faixa nao for dada, usa a
    faixa do IP local do PC.
    """
    if faixa is None:
        faixa = ip_local_e_faixa()[1]
    ips = listar_ips_da_faixa(faixa)
    portas = list(portas) if portas is not None else list(PORTAS_CAMERA)
    total = len(ips)
    resultados = []

    def _trabalhar(ip):
        if parar is not None:
            try:
                if parar():
                    return None
            except Exception:
                pass
        achado = escanear_ip(ip, portas)
        if achado is None:
            return None
        # Se a porta 80 responde, tenta identificar a marca por HTTP.
        if 80 in achado["portas"]:
            marca = identificar_por_http(ip, timeout=1)
            if marca == "seisa":
                achado["suspeito"] = "possivel SEISA"
        return achado

    executor = ThreadPoolExecutor(max_workers=max_workers)
    try:
        futuros = executor.map(_trabalhar, ips)
        for atual, (ip, achado) in enumerate(zip(ips, futuros), start=1):
            if achado is not None:
                resultados.append(achado)
            if progresso is not None:
                try:
                    progresso(atual, total, ip)
                except Exception:
                    pass
            if parar is not None:
                try:
                    if parar():
                        break
                except Exception:
                    pass
    finally:
        executor.shutdown(wait=False, cancel_futures=True)
    resultados.sort(key=lambda item: _ordenar_ip(item["ip"]))
    return resultados
