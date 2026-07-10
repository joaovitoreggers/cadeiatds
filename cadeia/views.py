"""Views da app cadeia.

PODERIA EVOLUIR:
- Substituir o polling JSON (painel_json) por WebSockets (Django Channels)
  para atualização instantânea do telão sem setTimeout.
- Adicionar view/export de relatório de arrecadação (CSV/PDF).
"""
import json

from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_GET, require_POST

from .forms import PresoForm, TURMAS_SUGERIDAS
from .models import Preso
from .constants import (
    PRECO_POR_INCREMENTO_MINUTOS,
    INCREMENTO_MINUTOS,
    TEMPOS_MINUTOS_CHOICES,
    AJUSTE_MENOS_MINUTOS,
    AJUSTE_MAIS_MINUTOS,
    RANKING_TOP_N,
)


def login(request):
    """Tela de login — entrada única para todas as funcionalidades."""
    # Quem já está autenticado não precisa ver o login de novo.
    if request.user.is_authenticated:
        return redirect("cadeia:painel")
    erro = None
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            auth_login(request, user)
            next_url = request.GET.get("next") or request.POST.get("next") or "cadeia:painel"
            return redirect(next_url)
        erro = "Usuário ou senha inválidos."
    return render(request, "cadeia/login.html", {"erro": erro})


def logout(request):
    """Encerra a sessão e volta para a tela de login."""
    auth_logout(request)
    return redirect("cadeia:login")


def _serialize_preso(p: Preso) -> dict:
    """Serializa um Preso para o painel JSON.

    O frontend calcula o cronômetro a partir de `solta_prevista` (ISO 8601),
    evitando dependência do relógio do cliente para durações — apenas o
    instante de referência travels do servidor.
    """
    return {
        "id": p.id,
        "nome": p.nome,
        "serie": p.serie,
        "valor": float(p.valor),
        "tempo_minutos": p.tempo_minutos,
        "hora_prisao": p.hora_prisao.isoformat() if p.hora_prisao else None,
        "solta_prevista": p.solta_prevista.isoformat() if p.solta_prevista else None,
        "is_solto": p.is_solto,
        "hora_solto": p.hora_solto.isoformat() if p.hora_solto else None,
    }


def _ranking_qs():
    """Top RANKING_TOP_N presos por tempo de prisão, soltos ou não."""
    return Preso.objects.all().order_by("-tempo_minutos")[:RANKING_TOP_N]


@login_required
def cadastrar(request):
    """Página 1 — cadastro de um novo preso, com preview do valor."""
    valor_preview = None
    if request.method == "POST":
        form = PresoForm(request.POST)
        if form.is_valid():
            preso = form.save()
            return redirect("cadeia:painel")
        valor_preview = form.cleaned_data.get("valor_calculado")
    else:
        form = PresoForm()
    tabela_precos = [
        {"min": m, "valor": float(round((m // INCREMENTO_MINUTOS) * PRECO_POR_INCREMENTO_MINUTOS, 2))}
        for m, _ in TEMPOS_MINUTOS_CHOICES
    ]
    return render(
        request,
        "cadeia/cadastrar.html",
        {
            "form": form,
            "valor_preview": valor_preview,
            "tabela_precos": mark_safe(json.dumps(tabela_precos)),
            "turmas": TURMAS_SUGERIDAS,
        },
    )


def painel(request):
    """Página 2 — painel de presos em tempo real (telão). Público; os botões
    de ação só aparecem e funcionam para usuários autenticados."""
    presos_atuais = Preso.objects.filter(hora_solto__isnull=True)
    return render(
        request,
        "cadeia/painel.html",
        {
            "presos_iniciais": mark_safe(json.dumps([_serialize_preso(p) for p in presos_atuais])),
            "qtd_presos": presos_atuais.count(),
            "pode_editar": request.user.is_authenticated,
            "ajuste_menos_minutos": AJUSTE_MENOS_MINUTOS,
            "ajuste_mais_minutos": AJUSTE_MAIS_MINUTOS,
            "ranking": _ranking_qs(),
        },
    )


@require_GET
def painel_json(request):
    """Endpoint JSON consumido pelo polling do painel.

    Retorna todos os presos atuais (não soltos) + ranking. Suficiente para
    o telão refletir cadastros/solturas feitos em outros dispositivos.
    """
    presos = Preso.objects.filter(hora_solto__isnull=True)
    return JsonResponse(
        {
            "presos": [_serialize_preso(p) for p in presos],
            "qtd_presos": presos.count(),
            "server_time": timezone.now().isoformat(),
            "pode_editar": request.user.is_authenticated,
            "ranking": [_serialize_preso(p) for p in _ranking_qs()],
        }
    )


@require_POST
@login_required
def ajustar_tempo(request, preso_id):
    """Ajusta o tempo pago de um preso: -AJUSTE_MENOS_MINUTOS ou +AJUSTE_MAIS_MINUTOS.

    Recalcula `tempo_minutos` e `valor` accordingly (a regra de preço em
    constants.py determina quando o valor muda). Se o tempo zerar, o cartão
    entra em estado de alerta no frontend.
    """
    try:
        preso = Preso.objects.get(pk=preso_id)
    except Preso.DoesNotExist:
        return JsonResponse({"ok": False, "erro": "Preso não encontrado."}, status=404)

    if preso.is_solto:
        return JsonResponse({"ok": False, "erro": "Já solto."}, status=400)

    delta = request.POST.get("delta", request.GET.get("delta", "0"))
    try:
        delta = int(delta)
    except (TypeError, ValueError):
        delta = 0
    deltas_validos = (-AJUSTE_MENOS_MINUTOS, AJUSTE_MAIS_MINUTOS)
    if delta not in deltas_validos:
        return JsonResponse(
            {"ok": False, "erro": f"Delta inválido (use {deltas_validos[0]} ou {deltas_validos[1]})."},
            status=400,
        )

    preso.ajustar_minutos(delta)
    preso.save(update_fields=["solta_prevista", "tempo_minutos", "valor", "atualizado_em"])
    return JsonResponse({"ok": True, "preso": _serialize_preso(preso)})


@require_POST
@login_required
def soltar(request, preso_id):
    """Soltar um preso: registra hora_solto."""
    try:
        preso = Preso.objects.get(pk=preso_id)
    except Preso.DoesNotExist:
        return JsonResponse({"ok": False, "erro": "Preso não encontrado."}, status=404)

    if preso.is_solto:
        return JsonResponse({"ok": True, "preso": _serialize_preso(preso)})

    preso.hora_solto = timezone.now()
    preso.save(update_fields=["hora_solto", "atualizado_em"])
    return JsonResponse({"ok": True, "preso": _serialize_preso(preso)})