# Cadeia da Festa Junina — 3º TDS

Sistema web em **Django** para gerenciar a brincadeira da "cadeia" na festa
junina do 3º ano do curso técnico em Desenvolvimento de Sistemas (3º TDS).
Projeto da turma, pensado para ser expandido.

## Funcionalidades

- **Cadastro de presos** com nome, série/turma e tempo de prisão (de 5 em 5
  minutos). O valor a pagar é calculado automaticamente e exibido no formulário
  **antes** de confirmar, para o voluntário cobrar o valor certo.
- **Painel em tempo real** (telão): grade com um cartão por aluno preso, cada
  um com cronômetro regressivo independente (mm:ss) rodando no navegador.
- **Sincronização automática** via polling de um endpoint JSON a cada 1.5s —
  novos presos/solturas aparecem no telão mesmo se cadastrados em outro
  dispositivo/aba (ex.: cadastro no celular, painel projetado no telão).
- **Ajuste de tempo** com botões **−1 min** e **+5 min** por cartão (passo
  assimétrico de propósito — diminuir é mais granular, ver
  `AJUSTE_MENOS_MINUTOS`/`AJUSTE_MAIS_MINUTOS` em `cadeia/constants.py`),
  com atualização otimista + persistência no backend. O valor acompanha o
  tempo pela mesma regra de preço do cadastro. Se o tempo zerar, o cartão
  entra no estado de alerta.
- **Alerta de tempo esgotado**: o cartão pisca e fica vermelho, e toca um
  alarme sonoro uma vez por aluno no momento em que o cronômetro chega a zero.
- **Soltar** um preso (registra a hora da soltura).
- **Django admin** habilitado para o model `Preso` (busca por nome/série,
  filtro por série).
- **Total de presos no momento** exibido no painel (o valor por aluno
  continua visível no cartão e no admin, mas o total arrecadado agregado
  não é mais exibido no telão).
- **Tema visual de festa junina** (bandeirinhas, vermelho/amarelo/verde),
  fontes grandes para leitura à distância.

## Regra de preço

A regra de preço fica em **um único lugar**: `cadeia/constants.py`.

```python
INCREMENTO_MINUTOS = 5
PRECO_POR_INCREMENTO_MINUTOS = 5.00   # R$5,00 a cada 5 minutos
```

Para mudar a tabela de preços, altere apenas essas constantes (e, se quiser,
as opções em `TEMPOS_MINUTOS_CHOICES`). Nada de números mágicos espalhados
pelo código.

## Stack

- Backend: **Django** (app dedicado `cadeia`)
- Banco: **SQLite** em desenvolvimento (fácil de trocar por PostgreSQL depois)
- Frontend: templates Django + **JavaScript puro** para cronômetros e alarme
  (sem frameworks JS)

## Como rodar localmente

```bash
# 1. Crie e ative um ambiente virtual
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 2. Instale as dependências
pip install -r requirements.txt

# 3. Aplique as migrações (cria o banco SQLite)
python manage.py migrate

# 4. (Opcional) Crie um superusuário para acessar o /admin
python manage.py createsuperuser

# 5. Rode o servidor
python manage.py runserver
```

Abra no navegador:

- Painel (telão): <http://127.0.0.1:8000/>
- Cadastro: <http://127.0.0.1:8000/cadastrar/>
- Admin: <http://127.0.0.1:8000/admin/>

> Dica: abra o painel no telão/TV e o cadastro no celular — o painel se
> atualiza sozinho.

## Áudio do alarme

O arquivo do alarme fica em `static/cadeia/audio/alarme.wav` (um beep curto
gerado para o projeto funcionar "out of the box"). Para usar uma música/efeito
próprio, basta substituir o arquivo e atualizar a referência em
`cadeia/templates/cadeia/painel.html` (`{% static 'cadeia/audio/...' %}`) —
ou rodar `python manage.py collectstatic` em produção.

⚠️ Navegadores **bloqueiam áudio automático sem interação prévia** do
usuário. Por isso o painel exibe um aviso ("🔊 Clique em qualquer lugar para
permitir o som do alarme"): no primeiro toque/click, o áudio é liberado e o
alarme passa a tocar quando o tempo de algum preso se esgota.

## Trocar para PostgreSQL

Em `cadeia_tds/settings.py`, troque `DATABASES`:

```python
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "cadeia_tds",
        "USER": "...",
        "PASSWORD": "...",
        "HOST": "localhost",
        "PORT": "5432",
    }
}
```

Adicione `psycopg[binary]` ao `requirements.txt` e rode `migrate` novamente.

## Estrutura do projeto

```
cadeia-tds/
├── manage.py
├── requirements.txt
├── cadeia_tds/            # pacote do projeto (settings, urls, asgi/wsgi)
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── cadeia/                # app dedicado à brincadeira
│   ├── constants.py       # regras de negócio (preço/tempo) — ponto único
│   ├── models.py          # model Preso
│   ├── forms.py           # PresoForm
│   ├── admin.py           # admin do Preso (busca + filtro por série)
│   ├── views.py           # cadastrar, painel, painel_json, ajustar, soltar
│   ├── urls.py
│   ├── migrations/
│   ├── templates/cadeia/  # base.html, cadastrar.html, painel.html
│   └── static/cadeia/     # css, js, audio
└── static/                # staticfiles do projeto (CSS/JS/áudio)
    └── cadeia/
        ├── css/           # base.css, cadastrar.css, painel.css
        ├── js/            # cadastrar.js, painel.js (cronômetros + alarme)
        └── audio/         # alarme.wav
```

## Pontos para evoluir (deixados marcados no código)

- **Tempo real instantâneo**: o painel usa *polling* (5s). Para atualização
  sem latência, troque por **WebSockets via Django Channels** — o
  `asgi.py` já está pronto para isso. Marcados em `views.py` (`painel_json`)
  e em `static/cadeia/js/painel.js`.
- **Relatório de arrecadação**: exportar CSV/PDF dos presos e do total
  arrecadado (placeholder em `views.py`).
- **Autenticação** para o cadastro/soltura (hoje qualquer um na rede pode
  cadastrar; o admin já tem login).
- **Multi-tela com layouts** diferentes (telão x mesa de cobrança).

---

Projeto do 3º TDS · Festa Junina