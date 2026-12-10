import os
from celery import Celery
from kombu import Queue

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

app = Celery('core')


app.config_from_object('django.conf:settings', namespace='CELERY')


app.conf.task_queues = (
    Queue('pagamentos'),
    Queue('ingressos'),
    Queue('notificacoes'),
)


app.conf.task_routes = {
    'vendas.tasks.processar_pagamento': {'queue': 'pagamentos'},
    'vendas.tasks.emitir_ingressos': {'queue': 'ingressos'},
    'vendas.tasks.enviar_notificacao': {'queue': 'notificacoes'},
}


app.autodiscover_tasks()