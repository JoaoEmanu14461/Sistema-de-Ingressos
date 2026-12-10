from django.contrib import admin
from .models import Evento, Compra, Pagamento, Ingresso, Notificacao


@admin.register(Evento)
class EventoAdmin(admin.ModelAdmin):
    list_display = ('nome', 'local', 'data_horario', 'valor_unitario', 'quantidade_disponivel', 'quantidade_total', 'status')
    list_filter = ('status',)
    search_fields = ('nome', 'local')


@admin.register(Compra)
class CompraAdmin(admin.ModelAdmin):
    list_display = ('id', 'nome_cliente', 'evento', 'quantidade', 'valor_total', 'status', 'criado_em')
    list_filter = ('status', 'evento')
    search_fields = ('nome_cliente', 'email_cliente')


@admin.register(Pagamento)
class PagamentoAdmin(admin.ModelAdmin):
    list_display = ('compra', 'status', 'processado_em')
    list_filter = ('status',)


@admin.register(Ingresso)
class IngressoAdmin(admin.ModelAdmin):
    list_display = ('codigo_unico', 'compra', 'evento', 'nome_cliente', 'data_emissao', 'status')
    list_filter = ('status', 'evento')
    search_fields = ('codigo_unico', 'nome_cliente')


@admin.register(Notificacao)
class NotificacaoAdmin(admin.ModelAdmin):
    list_display = ('compra', 'destinatario', 'data_envio', 'status')
    list_filter = ('status',)