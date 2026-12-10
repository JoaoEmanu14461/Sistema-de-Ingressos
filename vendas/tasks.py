import random
import time
import logging
from celery import shared_task
from django.db import transaction
from .models import Compra, Evento, Pagamento, Ingresso, Notificacao

logger = logging.getLogger(__name__)


def _registrar_erro_final(compra_id, mensagem):
   
    Compra.objects.filter(id=compra_id).update(
        status='ERRO',
        mensagem_erro=mensagem
    )


@shared_task(bind=True, max_retries=3, default_retry_delay=3)
def processar_pagamento(self, compra_id):
    try:
        with transaction.atomic():
            
            compra = Compra.objects.select_for_update().get(id=compra_id)

            if hasattr(compra, 'pagamento') or compra.status not in ['AGUARDANDO_PAGAMENTO', 'PROCESSANDO_PAGAMENTO', 'ERRO']:
                logger.info(f"[Pagamento] Compra #{compra_id} já processada. Ignorando duplicidade.")
                return f"Compra #{compra_id} já processada"

            compra.status = 'PROCESSANDO_PAGAMENTO'
            compra.save(update_fields=['status', 'atualizado_em'])

        if compra.simular_falha_temporaria and self.request.retries < 2:
            raise RuntimeError(f"Falha temporária simulada no pagamento (tentativa {self.request.retries + 1})")

        
        tempo_espera = random.uniform(5.0, 10.0)
        logger.info(f"[Pagamento] Processando Compra #{compra_id} por {tempo_espera:.1f}s...")
        time.sleep(tempo_espera)

        
        aprovado = not compra.simular_recusa and (random.random() > 0.15)

        with transaction.atomic():
            compra = Compra.objects.select_for_update().get(id=compra_id)

           
            if hasattr(compra, 'pagamento'):
                return f"Compra #{compra_id} já finalizada anteriormente"

            if aprovado:
                Pagamento.objects.create(compra=compra, status='APROVADO')
                compra.status = 'PAGAMENTO_APROVADO'
                compra.mensagem_erro = None
                compra.save(update_fields=['status', 'mensagem_erro', 'atualizado_em'])

               
                transaction.on_commit(lambda: emitir_ingressos.delay(compra.id))
                logger.info(f"[Pagamento] Compra #{compra_id} APROVADA.")
            else:
                Pagamento.objects.create(compra=compra, status='RECUSADO')
                compra.status = 'PAGAMENTO_RECUSADO'

               
                if not compra.estoque_devolvido:
                    evento = Evento.objects.select_for_update().get(id=compra.evento_id)
                    evento.quantidade_disponivel += compra.quantidade
                    if evento.status == 'ESGOTADO' and evento.quantidade_disponivel > 0:
                        evento.status = 'ATIVO'
                    evento.save(update_fields=['quantidade_disponivel', 'status'])
                    compra.estoque_devolvido = True

                compra.save(update_fields=['status', 'estoque_devolvido', 'atualizado_em'])
                logger.info(f"[Pagamento] Compra #{compra_id} RECUSADA. Estoque devolvido.")

    except Exception as exc:
        logger.error(f"[Pagamento] Erro na Compra #{compra_id}: {exc}")
        if self.request.retries >= self.max_retries:
            _registrar_erro_final(compra_id, f"Falha definitiva no pagamento após 3 tentativas: {exc}")
            return
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=3)
def emitir_ingressos(self, compra_id):
   
    try:
        with transaction.atomic():
            compra = Compra.objects.select_for_update().get(id=compra_id)

          
            if compra.ingressos.count() >= compra.quantidade:
                logger.info(f"[Ingressos] Compra #{compra_id} já possui ingressos emitidos.")
                return f"Ingressos da Compra #{compra_id} já emitidos"

            if compra.status not in ['PAGAMENTO_APROVADO', 'EMITINDO_INGRESSOS', 'ERRO']:
                return f"Status inválido para emissão: {compra.status}"

            compra.status = 'EMITINDO_INGRESSOS'
            compra.save(update_fields=['status', 'atualizado_em'])

        tempo_espera = random.uniform(3.0, 5.0)
        logger.info(f"[Ingressos] Emitindo {compra.quantidade} ingresso(s) da Compra #{compra_id} ({tempo_espera:.1f}s)...")
        time.sleep(tempo_espera)

        with transaction.atomic():
            compra = Compra.objects.select_for_update().get(id=compra_id)

            existentes = compra.ingressos.count()
            faltantes = compra.quantidade - existentes

            novos_ingressos = [
                Ingresso(
                    compra=compra,
                    evento=compra.evento,
                    nome_cliente=compra.nome_cliente,
                    status='EMITIDO'
                )
                for _ in range(faltantes)
            ]
            if novos_ingressos:
                Ingresso.objects.bulk_create(novos_ingressos)

            compra.status = 'AGUARDANDO_NOTIFICACAO'
            compra.mensagem_erro = None
            compra.save(update_fields=['status', 'mensagem_erro', 'atualizado_em'])

            transaction.on_commit(lambda: enviar_notificacao.delay(compra.id))
            logger.info(f"[Ingressos] Compra #{compra_id}: {faltantes} ingresso(s) emitido(s).")

    except Exception as exc:
        logger.error(f"[Ingressos] Erro na Compra #{compra_id}: {exc}")
        if self.request.retries >= self.max_retries:
            _registrar_erro_final(compra_id, f"Falha definitiva na emissão após 3 tentativas: {exc}")
            return
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=3)
def enviar_notificacao(self, compra_id):
    try:
        with transaction.atomic():
            compra = Compra.objects.select_for_update().get(id=compra_id)

            if hasattr(compra, 'notificacao'):
                if compra.status != 'CONCLUIDO':
                    compra.status = 'CONCLUIDO'
                    compra.save(update_fields=['status', 'atualizado_em'])
                return f"Notificação da Compra #{compra_id} já enviada"

            time.sleep(1.5) 

            codigos = ", ".join(str(ing.codigo_unico)[:8] for ing in compra.ingressos.all())
            mensagem = (
                f"Olá {compra.nome_cliente}! Sua compra #{compra.id} para o evento "
                f"'{compra.evento.nome}' foi concluída. Ingressos ({compra.quantidade}): {codigos}."
            )

            Notificacao.objects.create(
                compra=compra,
                destinatario=compra.email_cliente,
                mensagem=mensagem,
                status='ENVIADA'
            )

            compra.status = 'CONCLUIDO'
            compra.mensagem_erro = None
            compra.save(update_fields=['status', 'mensagem_erro', 'atualizado_em'])
            logger.info(f"[Notificação] Compra #{compra_id} CONCLUÍDA com sucesso.")

    except Exception as exc:
        logger.error(f"[Notificação] Erro na Compra #{compra_id}: {exc}")
        if self.request.retries >= self.max_retries:
            _registrar_erro_final(compra_id, f"Falha definitiva na notificação após 3 tentativas: {exc}")
            return
        raise self.retry(exc=exc)