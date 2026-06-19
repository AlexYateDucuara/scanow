import re
import subprocess
import socket
import ipaddress
import time
import platform
from concurrent.futures import ThreadPoolExecutor

TCP_PROBE_PORTS = [80, 443, 135, 445, 22, 3389, 139, 8080, 21, 8443]


# ─── ARP (método principal en LAN) ───────────────────────────────────────────

def _quick_ping_for_arp(ip: str) -> None:
    """Ping rápido solo para forzar resolución ARP. El resultado no importa."""
    try:
        cmd = ['ping', '-n', '1', '-w', '300', ip] if platform.system().lower() == 'windows' \
              else ['ping', '-c', '1', '-W', '1', ip]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1)
    except Exception:
        pass


def get_arp_online_ips(ips: list[str], max_workers: int = 150) -> set[str]:
    """
    Detección ARP para LAN:
    1. Ping rápido a todos (dispara resolución ARP, aunque el ping falle)
    2. Lee la tabla ARP del SO — cualquier IP con MAC = equipo encendido
    ARP no puede ser bloqueado por firewall: el SO lo maneja antes que cualquier regla.
    """
    ip_set = set(ips)

    with ThreadPoolExecutor(max_workers=min(max_workers, len(ips) or 1)) as ex:
        list(ex.map(_quick_ping_for_arp, ips))

    arp_online: set[str] = set()
    try:
        result = subprocess.run(['arp', '-a'], capture_output=True, text=True, timeout=5)
        for line in result.stdout.splitlines():
            m = re.search(r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})', line)
            if m:
                found_ip = m.group(1)
                if found_ip in ip_set and 'ff-ff-ff-ff-ff-ff' not in line.lower():
                    arp_online.add(found_ip)
    except Exception:
        pass

    return arp_online


# ─── TCP probe (para medir tiempo de respuesta) ───────────────────────────────

def probe_tcp(ip: str, timeout: float = 0.4) -> tuple[bool, float | None]:
    """Intenta abrir conexión TCP a puertos comunes. Retorna (abierto, ms)."""
    for port in TCP_PROBE_PORTS:
        try:
            start = time.time()
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            rc = sock.connect_ex((ip, port))
            sock.close()
            if rc == 0:
                return True, round((time.time() - start) * 1000, 2)
        except OSError:
            pass
    return False, None


# ─── ICMP ping ────────────────────────────────────────────────────────────────

def ping_icmp(ip: str) -> tuple[bool, float | None]:
    cmd = ['ping', '-n', '1', '-w', '500', ip] if platform.system().lower() == 'windows' \
          else ['ping', '-c', '1', '-W', '1', ip]
    try:
        start = time.time()
        r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
        elapsed = round((time.time() - start) * 1000, 2)
        if r.returncode == 0:
            return True, elapsed
    except Exception:
        pass
    return False, None


# ─── Resolución de nombre ─────────────────────────────────────────────────────

def resolve_hostname(ip: str) -> str:
    try:
        return socket.gethostbyaddr(ip)[0]
    except (socket.herror, socket.gaierror, OSError):
        return ''


# ─── Escaneo por host ─────────────────────────────────────────────────────────

def scan_single_host(ip: str, arp_online: set[str]) -> dict:
    """
    Si ARP confirma que el equipo está encendido, está online.
    Intenta ICMP o TCP solo para medir tiempo de respuesta.
    """
    if ip in arp_online:
        # Equipo confirmado vía ARP — intentar obtener tiempo de respuesta
        online_icmp, rt = ping_icmp(ip)
        if not online_icmp:
            _, rt = probe_tcp(ip)
        hostname = resolve_hostname(ip)
        return {'ip_address': ip, 'is_online': True, 'response_time': rt, 'hostname': hostname}

    # No detectado por ARP: offline
    return {'ip_address': ip, 'is_online': False, 'response_time': None, 'hostname': ''}


# ─── Parseo de rangos ─────────────────────────────────────────────────────────

def parse_ip_range(ip_range: str) -> list[str]:
    """
    Acepta:
      172.16.110.0/24     — CIDR
      172.16.110.1-50     — rango corto
      172.16.110.1-172.16.110.100  — rango completo
      172.16.110.*        — comodín (1–254)
      172.16.110.5        — IP individual
    """
    ip_range = ip_range.strip()

    if '/' in ip_range:
        network = ipaddress.ip_network(ip_range, strict=False)
        return [str(ip) for ip in network.hosts()]

    if '*' in ip_range:
        base = ip_range.rsplit('.', 1)[0]
        return [f"{base}.{i}" for i in range(1, 255)]

    if '-' in ip_range:
        parts = ip_range.split('-')
        if len(parts) == 2:
            start_ip = ipaddress.ip_address(parts[0].strip())
            end_str = parts[1].strip()
            if '.' in end_str:
                end_ip = ipaddress.ip_address(end_str)
            else:
                base = '.'.join(str(start_ip).split('.')[:3])
                end_ip = ipaddress.ip_address(f"{base}.{end_str}")
            ips = []
            current = start_ip
            while current <= end_ip:
                ips.append(str(current))
                current += 1
            return ips

    ipaddress.ip_address(ip_range)
    return [ip_range]


# ─── Escaneo principal ────────────────────────────────────────────────────────

def run_scan(session_id: int, ip_range: str, max_workers: int = 150):
    from django.utils import timezone
    from .models import ScanSession, ScanResult

    session = ScanSession.objects.get(pk=session_id)
    session.status = 'running'
    session.save(update_fields=['status'])

    try:
        ips = parse_ip_range(ip_range)
        session.total_hosts = len(ips)
        session.save(update_fields=['total_hosts'])

        # Fase 1 — detección ARP (confirma qué equipos están encendidos)
        arp_online = get_arp_online_ips(ips, max_workers)

        # Fase 2 — recopilar datos por host (hostname + tiempo de respuesta)
        results = []
        with ThreadPoolExecutor(max_workers=min(max_workers, len(ips) or 1)) as executor:
            futures = [executor.submit(scan_single_host, ip, arp_online) for ip in ips]
            for future in futures:
                data = future.result()
                results.append(ScanResult(
                    session=session,
                    ip_address=data['ip_address'],
                    hostname=data['hostname'],
                    is_online=data['is_online'],
                    response_time=data['response_time'],
                ))

        ScanResult.objects.bulk_create(results)

        online = sum(1 for r in results if r.is_online)
        session.online_hosts = online
        session.offline_hosts = len(results) - online
        session.status = 'completed'
        session.completed_at = timezone.now()
        session.save(update_fields=['online_hosts', 'offline_hosts', 'status', 'completed_at'])

    except Exception as e:
        session.status = 'error'
        session.save(update_fields=['status'])
        raise e
