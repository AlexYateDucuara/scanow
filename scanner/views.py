import threading
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.contrib import messages
from .models import ScanSession, ScanResult
from .scanner_utils import parse_ip_range, run_scan


@login_required
def dashboard(request):
    recent_scans = ScanSession.objects.filter(user=request.user)[:5]
    return render(request, 'scanner/dashboard.html', {'recent_scans': recent_scans})


@login_required
def scan(request):
    if request.method == 'POST':
        ip_range = request.POST.get('ip_range', '').strip()
        if not ip_range:
            messages.error(request, 'Por favor ingresa un rango de IPs.')
            return redirect('dashboard')

        try:
            ips = parse_ip_range(ip_range)
            if len(ips) > 1024:
                messages.error(request, 'El rango no puede superar 1024 hosts.')
                return redirect('dashboard')
            if len(ips) == 0:
                messages.error(request, 'No se encontraron IPs válidas en el rango.')
                return redirect('dashboard')
        except Exception:
            messages.error(request, 'Formato de rango inválido. Usa: 192.168.1.0/24, 192.168.1.1-50, o 192.168.1.*')
            return redirect('dashboard')

        session = ScanSession.objects.create(user=request.user, ip_range=ip_range)
        thread = threading.Thread(target=run_scan, args=(session.pk, ip_range), daemon=True)
        thread.start()

        return redirect('scan_status', scan_id=session.pk)

    return redirect('dashboard')


@login_required
def scan_status(request, scan_id):
    session = get_object_or_404(ScanSession, pk=scan_id, user=request.user)

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        results = []
        if session.status == 'completed':
            for r in session.results.all():
                results.append({
                    'ip': r.ip_address,
                    'hostname': r.hostname or '—',
                    'online': r.is_online,
                    'response_time': r.response_time,
                })
        return JsonResponse({
            'status': session.status,
            'total': session.total_hosts,
            'online': session.online_hosts,
            'offline': session.offline_hosts,
            'results': results,
        })

    return render(request, 'scanner/scan_status.html', {'session': session})


@login_required
def historial(request):
    scans = ScanSession.objects.filter(user=request.user)
    return render(request, 'scanner/historial.html', {'scans': scans})


@login_required
def scan_detail(request, scan_id):
    session = get_object_or_404(ScanSession, pk=scan_id, user=request.user)
    online_results = session.results.filter(is_online=True)
    offline_results = session.results.filter(is_online=False)
    return render(request, 'scanner/scan_detail.html', {
        'session': session,
        'online_results': online_results,
        'offline_results': offline_results,
    })


@login_required
def scan_delete(request, scan_id):
    session = get_object_or_404(ScanSession, pk=scan_id, user=request.user)
    if request.method == 'POST':
        session.delete()
        messages.success(request, 'Escaneo eliminado correctamente.')
        return redirect('historial')
    return render(request, 'scanner/confirm_delete.html', {'session': session})
