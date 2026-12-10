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
   git clone <URL_DO_SEU_REPOSITORIO>
   cd Trabalho-Mensageria


  
