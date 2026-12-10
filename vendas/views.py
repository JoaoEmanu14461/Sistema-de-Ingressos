import random
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.db import transaction
from django.contrib import messages
from django.views.decorators.http import require_POST
from .models import Evento, Compra, Pagamento, Ingresso
from .tasks import processar_pagamento


def _criar_reserva_e_enfileirar(evento_id, nome_cliente, email_cliente, quantidade, simular_recusa=False, simular_falha=False):
    
    with transaction.atomic():
        evento = Evento.objects.select_for_update().get(id=evento_id)

        if evento.status != 'ATIVO':
            raise ValueError("Este evento não está ativo para vendas.")

        if quantidade <= 0:
            raise ValueError("A quantidade de ingressos deve ser maior que zero.")

        if evento.quantidade_disponivel < quantidade:
            raise ValueError(f"Estoque insuficiente. Restam apenas {evento.quantidade_disponivel} ingresso(s).")

      
        evento.quantidade_disponivel -= quantidade
        if evento.quantidade_disponivel == 0:
            evento.status = 'ESGOTADO'
        evento.save(update_fields=['quantidade_disponivel', 'status'])

        valor_total = evento.valor_unitario * quantidade

        compra = Compra.objects.create(
            evento=evento,
            nome_cliente=nome_cliente,
            email_cliente=email_cliente,
            quantidade=quantidade,
            valor_total=valor_total,
            status='AGUARDANDO_PAGAMENTO',
            simular_recusa=simular_recusa,
            simular_falha_temporaria=simular_falha
        )

     
        transaction.on_commit(lambda: processar_pagamento.delay(compra.id))
        return compra


def lista_eventos(request):
    
    eventos = Evento.objects.all().order_by('data_horario')
    ultimas_compras = Compra.objects.select_related('evento').order_by('-criado_em')[:10]
    return render(request, 'vendas/index.html', {
        'eventos': eventos,
        'ultimas_compras': ultimas_compras
    })


@require_POST
def realizar_compra(request):
    
    evento_id = request.POST.get('evento_id')
    nome_cliente = request.POST.get('nome_cliente', '').strip()
    email_cliente = request.POST.get('email_cliente', '').strip()

    try:
        quantidade = int(request.POST.get('quantidade', 1))
    except ValueError:
        quantidade = 1

    
    simular_recusa = request.POST.get('simular_recusa') == 'on'
    simular_falha = request.POST.get('simular_falha') == 'on'

    if not nome_cliente or not email_cliente or not evento_id:
        messages.error(request, "Preencha todos os campos obrigatórios.")
        return redirect('lista_eventos')

    try:
        compra = _criar_reserva_e_enfileirar(
            evento_id=evento_id,
            nome_cliente=nome_cliente,
            email_cliente=email_cliente,
            quantidade=quantidade,
            simular_recusa=simular_recusa,
            simular_falha=simular_falha
        )
        return redirect('acompanhar_compra', compra_id=compra.id)
    except ValueError as err:
        messages.error(request, str(err))
        return redirect('lista_eventos')


def acompanhar_compra(request, compra_id):
    
    compra = get_object_or_404(Compra.objects.select_related('evento'), id=compra_id)
    return render(request, 'vendas/acompanhar.html', {'compra': compra})


def api_status_compra(request, compra_id):
   
    compra = get_object_or_404(Compra, id=compra_id)
    ingressos = list(
        compra.ingressos.values('codigo_unico', 'nome_cliente', 'data_emissao', 'status')
    )
    for ing in ingressos:
        ing['codigo_unico'] = str(ing['codigo_unico'])
        ing['data_emissao'] = ing['data_emissao'].strftime('%d/%m/%Y %H:%M:%S')

    notificacao_msg = None
    if hasattr(compra, 'notificacao'):
        notificacao_msg = compra.notificacao.mensagem

    return JsonResponse({
        'id': compra.id,
        'status': compra.status,
        'status_display': compra.get_status_display(),
        'mensagem_erro': compra.mensagem_erro,
        'ingressos': ingressos,
        'notificacao': notificacao_msg,
    })


def dashboard_admin(request):
    
    eventos = Evento.objects.filter(status='ATIVO').order_by('data_horario')
    return render(request, 'vendas/dashboard.html', {'eventos': eventos})


def api_dashboard_dados(request):
  
    pendentes_status = [
        'AGUARDANDO_PAGAMENTO',
        'PROCESSANDO_PAGAMENTO',
        'PAGAMENTO_APROVADO',
        'EMITINDO_INGRESSOS',
        'AGUARDANDO_NOTIFICACAO',
    ]

    compras_recentes = Compra.objects.select_related('evento').order_by('-id')[:30]
    lista_compras = []
    for c in compras_recentes:
        lista_compras.append({
            'id': c.id,
            'cliente': c.nome_cliente,
            'evento': c.evento.nome,
            'quantidade': c.quantidade,
            'valor_total': f"{c.valor_total:.2f}",
            'status': c.status,
            'status_display': c.get_status_display(),
            'erro': c.mensagem_erro or '',
        })

    eventos_lista = list(
        Evento.objects.values('id', 'nome', 'quantidade_disponivel', 'quantidade_total', 'status')
    )

    return JsonResponse({
        'total_eventos': Evento.objects.count(),
        'total_compras': Compra.objects.count(),
        'compras_pendentes': Compra.objects.filter(status__in=pendentes_status).count(),
        'compras_concluidas': Compra.objects.filter(status='CONCLUIDO').count(),
        'pagamentos_aprovados': Pagamento.objects.filter(status='APROVADO').count(),
        'pagamentos_recusados': Pagamento.objects.filter(status='RECUSADO').count(),
        'ingressos_emitidos': Ingresso.objects.filter(status='EMITIDO').count(),
        'compras_erro': Compra.objects.filter(status='ERRO').count(),
        'compras': lista_compras,
        'eventos': eventos_lista,
    })


@require_POST
def simular_demanda(request):
    
    evento_id = request.POST.get('evento_id')
    try:
        lote = int(request.POST.get('quantidade_lote', 10))
    except ValueError:
        lote = 10

    if not evento_id:
        messages.error(request, "Selecione um evento para simular a demanda.")
        return redirect('dashboard_admin')

    criadas = 0
    rejeitadas = 0

    for i in range(1, lote + 1):
        try:
            _criar_reserva_e_enfileirar(
                evento_id=evento_id,
                nome_cliente=f"Cliente Carga #{i}",
                email_cliente=f"cliente{i}@teste.com",
                quantidade=1,
                simular_recusa=False,
                simular_falha=False
            )
            criadas += 1
        except ValueError:
            rejeitadas += 1

    messages.success(
        request,
        f"Simulação concluída: {criadas} compras enfileiradas e {rejeitadas} bloqueadas por falta de estoque."
    )
    return redirect('dashboard_admin')