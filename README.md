# Sistema de Venda de Ingressos

Aplicação web desenvolvida para gerenciamento de eventos e venda de ingressos com processamento assíncrono, utilizando Django, RabbitMQ, Celery, MySQL e Docker.

O objetivo do projeto é evitar gargalos durante picos de acesso: quando o cliente realiza uma compra, o sistema reserva o ingresso no banco de dados, publica a solicitação em uma fila e retorna a resposta imediatamente, deixando o processamento de pagamento, emissão e notificação para workers independentes.

---

## Tecnologias Utilizadas

- **Backend:** Python 3.11 e Django 5.1
- **Mensageria e Tarefas Assíncronas:** RabbitMQ 3.13 e Celery 5.4
- **Banco de Dados:** MySQL 8.0
- **Frontend:** HTML, JavaScript (Fetch API) e Tailwind CSS
- **Infraestrutura:** Docker e Docker Compose

---

## Arquivos de Configuração do Docker

O ambiente é composto pelos seguintes arquivos na raiz do repositório:

- `Dockerfile`: constrói a imagem da aplicação Python com as dependências do Django, Celery e cliente MySQL (`mysqlclient`).
- `docker-compose.yml`: orquestra os 6 serviços isolados do sistema:
  - `db`: servidor MySQL 8.0 (exposto na porta `3307` localmente e `3306` na rede interna).
  - `rabbitmq`: broker de mensagens com painel web de gerenciamento ativo nas portas `5672` (AMQP) e `15672` (Interface Web).
  - `web`: servidor Django rodando na porta `8000`.
  - `worker_pagamentos`: consumidor dedicado exclusivamente à fila `pagamentos`.
  - `worker_ingressos`: consumidor dedicado exclusivamente à fila `ingressos`.
  - `worker_notificacoes`: consumidor dedicado exclusivamente à fila `notificacoes`.
- `.env`: centraliza as variáveis de ambiente de conexão com o banco e o RabbitMQ.

---

## Instruções de Instalação e Execução

### Pré-requisitos
- Docker e Docker Compose instalados na máquina.

### Passo a passo para rodar

1. Clone este repositório e acesse a pasta do projeto:
   ```bash
   git clone [https://github.com/JoaoEmanu14461/Sistema-de-Ingressos.git](https://github.com/JoaoEmanu14461/Sistema-de-Ingressos.git)
   cd Sistema-de-Ingressos
   ```

2. Suba todos os contêineres (banco de dados, RabbitMQ, aplicação Django e os 3 workers):
   ```bash
   docker compose up -d --build
   ```

3. Crie um usuário administrador para cadastrar eventos:
   ```bash
   docker compose run --rm web python manage.py createsuperuser
   ```

4. Acesse os serviços no navegador:
   - **Página de Compra de Ingressos:** `http://localhost:8000/`
   - **Dashboard Administrativo e Simulador:** `http://localhost:8000/dashboard/`
   - **Administração do Django (Cadastro de Eventos):** `http://localhost:8000/admin/`
   - **Painel RabbitMQ Management:** `http://localhost:15672/` (usuário: `admin` / senha: `admin`)

---

## Arquitetura do Sistema

A aplicação separa a recepção dos pedidos (síncrona) do processamento pesado (assíncrono), permitindo escalar ou reiniciar os workers sem interromper o site.

```mermaid
flowchart TD
    Cliente[Cliente Web] -->|1. HTTP POST Compra| Django[Aplicação Django]
    Django -->|2. Resposta Imediata| Cliente
    Django <-->|3. Reserva Estoque / Atualiza Status| MySQL[(MySQL 8.0)]
    Django -->|4. Publica Tarefa| RabbitMQ{{RabbitMQ Broker}}
    
    RabbitMQ -->|Fila: pagamentos| W1[Worker Pagamentos]
    RabbitMQ -->|Fila: ingressos| W2[Worker Ingressos]
    RabbitMQ -->|Fila: notificacoes| W3[Worker Notificações]
    
    W1 <--> MySQL
    W2 <--> MySQL
    W3 <--> MySQL
```

### Relação entre as etapas e ferramentas
1. **Django + MySQL:** Ao receber uma compra, o Django inicia uma transação atômica (`transaction.atomic`) e bloqueia o registro do evento (`select_for_update`) para descontar os ingressos com segurança, impedindo vendas acima do limite ou estoque negativo.
2. **Django -> RabbitMQ:** Após confirmar a gravação da compra no MySQL (`transaction.on_commit`), o Celery publica a tarefa na fila `pagamentos` e o Django redireciona o cliente para a página de acompanhamento.
3. **Workers Celery + RabbitMQ:** Cada worker escuta apenas a sua fila específica. Quando uma etapa termina com sucesso, ela atualiza o status no MySQL e enfileira a tarefa da etapa seguinte.

---

## Filas e Responsabilidades

| Fila | Worker Responsável | Responsabilidade | Tempo Simulado |
| :--- | :--- | :--- | :--- |
| `pagamentos` | `worker_pagamentos` | Simula a análise financeira. Se aprovado, envia a compra para emissão de ingressos. Se recusado, cancela a compra e devolve os ingressos reservados ao evento. | 5 a 10 segundos |
| `ingressos` | `worker_ingressos` | Gera os ingressos individuais vinculados à compra com código UUID único e aciona o envio de notificação. | 3 a 5 segundos |
| `notificacoes` | `worker_notificacoes` | Registra a confirmação enviada ao e-mail do cliente no banco de dados e altera o status da compra para `CONCLUIDO`. | ~1,5 segundo |

---

## Diagrama do Fluxo de Mensageria

```mermaid
flowchart TD
    A[Cliente realiza compra] --> B[Reserva estoque no MySQL - AGUARDANDO_PAGAMENTO]
    B --> C[Publica na fila: pagamentos]
    C --> D[Worker Pagamentos processa 5 a 10s - PROCESSANDO_PAGAMENTO]
    D -->|Recusado| E[PAGAMENTO_RECUSADO e devolve estoque]
    D -->|Aprovado| F[PAGAMENTO_APROVADO]
    F --> G[Publica na fila: ingressos]
    G --> H[Worker Ingressos gera UUIDs 3 a 5s - EMITINDO_INGRESSOS]
    H --> I[Publica na fila: notificacoes - AGUARDANDO_NOTIFICACAO]
    I --> J[Worker Notificações registra envio - CONCLUIDO]
```

---

## Concorrência e Tolerância a Falhas

- **Controle de Concorrência:** Uso de `transaction.atomic()` combinado com `select_for_update()` no MySQL durante a reserva e o estorno de ingressos, evitando condições de corrida (*race conditions*) em compras simultâneas.
- **Confirmação Tardia (ACK):** Configurado com `CELERY_TASK_ACKS_LATE = True` e `CELERY_WORKER_PREFETCH_MULTIPLIER = 1`. Caso um worker seja interrompido abruptamente antes de concluir a tarefa, o RabbitMQ devolve a mensagem para a fila para ser reprocessada por outro consumidor.
- **Retentativas Automáticas:** Em caso de falha temporária, as tarefas realizam até **3 novas tentativas** (`max_retries=3`) com intervalo de 3 segundos entre elas antes de marcar a compra como `ERRO`.
- **Idempotência:** Verificações no banco impedem o processamento duplo de pagamentos (`OneToOneField`), a emissão de ingressos além da quantidade comprada ou a devolução duplicada de estoque.

---

## Resultados dos Testes de Escalabilidade

Os testes foram realizados através do **Simulador de Demanda** no Dashboard Administrativo utilizando um lote padrão de **50 solicitações simultâneas**, mantendo tempo simulado equivalente (média de ~7,5s por pagamento e ~4s por emissão) e `--concurrency=1` por worker, variando apenas a quantidade de réplicas do serviço `worker_pagamentos` via comando `docker compose up -d --scale worker_pagamentos=N`.

| Cenário | Workers de Pagamento | Quantidade de Solicitações | Tempo Total de Processamento | Comportamento da Fila (`pagamentos`) |
| :--- | :---: | :---: | :---: | :--- |
| **Cenário 1** | 1 worker | 50 compras | ~385 segundos (~6 min 25s) | Alto acúmulo inicial (49 mensagens `Ready`) e consumo sequencial de 1 em 1 tarefa. |
| **Cenário 2** | 2 workers | 50 compras | ~195 segundos (~3 min 15s) | Acúmulo reduzido pela metade; 2 mensagens consumidas em paralelo (`Unacked: 2`). |
| **Cenário 3** | 3 workers | 50 compras | ~132 segundos (~2 min 12s) | Vazão aproximadamente 3x maior que o cenário base, esvaziando a fila rapidamente. |

### Conclusão dos Testes
O desacoplamento via RabbitMQ permitiu que todas as 50 requisições fossem aceitas pelo Django em menos de 1 segundo, sem travar a navegação do usuário. Ao escalar horizontalmente apenas o `worker_pagamentos` (gargalo principal do sistema devido ao tempo de processamento de 5 a 10 segundos), o tempo total de vazão caiu proporcionalmente ao número de consumidores ativos, sem necessidade de reiniciar a aplicação web ou alterar o código-fonte.
