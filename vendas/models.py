import uuid
from django.db import models


class Evento(models.Model):
    STATUS_CHOICES = [
        ('ATIVO', 'Ativo'),
        ('ESGOTADO', 'Esgotado'),
        ('CANCELADO', 'Cancelado'),
    ]

    nome = models.CharField(max_length=200)
    descricao = models.TextField()
    local = models.CharField(max_length=200)
    data_horario = models.DateTimeField()
    valor_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    quantidade_total = models.PositiveIntegerField()
    quantidade_disponivel = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ATIVO')

    def __str__(self):
        return f"{self.nome} ({self.quantidade_disponivel} disponíveis)"


class Compra(models.Model):
    STATUS_CHOICES = [
        ('AGUARDANDO_PAGAMENTO', 'Aguardando Pagamento'),
        ('PROCESSANDO_PAGAMENTO', 'Processando Pagamento'),
        ('PAGAMENTO_APROVADO', 'Pagamento Aprovado'),
        ('PAGAMENTO_RECUSADO', 'Pagamento Recusado'),
        ('EMITINDO_INGRESSOS', 'Emitindo Ingressos'),
        ('AGUARDANDO_NOTIFICACAO', 'Aguardando Notificação'),
        ('CONCLUIDO', 'Concluído'),
        ('ERRO', 'Erro'),
    ]

    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, related_name='compras')
    nome_cliente = models.CharField(max_length=200)
    email_cliente = models.EmailField()
    quantidade = models.PositiveIntegerField()
    valor_total = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='AGUARDANDO_PAGAMENTO')
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    estoque_devolvido = models.BooleanField(default=False)
    simular_recusa = models.BooleanField(default=False)
    simular_falha_temporaria = models.BooleanField(default=False)
    mensagem_erro = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"Compra #{self.id} - {self.nome_cliente} ({self.status})"


class Pagamento(models.Model):
    STATUS_CHOICES = [
        ('APROVADO', 'Aprovado'),
        ('RECUSADO', 'Recusado'),
    ]

    
    compra = models.OneToOneField(Compra, on_delete=models.CASCADE, related_name='pagamento')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    processado_em = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Pagamento Compra #{self.compra.id} - {self.status}"


class Ingresso(models.Model):
    STATUS_CHOICES = [
        ('EMITIDO', 'Emitido'),
        ('CANCELADO', 'Cancelado'),
    ]

    codigo_unico = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    compra = models.ForeignKey(Compra, on_delete=models.CASCADE, related_name='ingressos')
    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, related_name='ingressos')
    nome_cliente = models.CharField(max_length=200)
    data_emissao = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='EMITIDO')

    def __str__(self):
        return f"Ingresso {self.codigo_unico} - {self.nome_cliente}"


class Notificacao(models.Model):
    STATUS_CHOICES = [
        ('ENVIADA', 'Enviada'),
        ('FALHA', 'Falha'),
    ]

   
    compra = models.OneToOneField(Compra, on_delete=models.CASCADE, related_name='notificacao')
    destinatario = models.EmailField()
    mensagem = models.TextField()
    data_envio = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ENVIADA')

    def __str__(self):
        return f"Notificação Compra #{self.compra.id} -> {self.destinatario}"