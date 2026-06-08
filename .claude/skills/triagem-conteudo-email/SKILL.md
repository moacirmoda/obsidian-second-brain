---
name: triagem-conteudo-email
description: Triagem das newsletters do Gmail (label "conteúdo" e subtags) na conta pessoal. Lê o corpo de cada e-mail, gera resumo executivo + takeaways e veredito sugerido (guardar/descartar), apresenta tabela numerada para o usuário decidir, e marca como lidos os descartados. Use quando o usuário pedir para triar e-mails de conteúdo, revisar newsletters acumuladas, ou limpar a fila de não-lidos do label conteúdo.
---

# Skill: triagem-conteudo-email

Ajuda o usuário a triar as newsletters acumuladas no Gmail (conta **pessoal**
`seu-email@exemplo.com`), lendo o conteúdo de cada e-mail e produzindo um resumo
executivo para ele decidir, batendo o olho, o que vale guardar para ler.

## Quando usar

Quando o usuário pedir para triar/revisar as newsletters do label `conteúdo`
(ou `conteúdo/pt-br`, `conteúdo/news`), limpar a fila de não-lidos, ou decidir
o que vale a pena ler.

## Pré-requisitos

- O `gws` precisa estar autenticado na **conta pessoal**, via um config dir
  separado: `~/.config/gws-personal` (o app OAuth da conta de trabalho é
  *org_internal* e não acessa o Gmail pessoal).
- O script auxiliar `triagem.py` já aponta para esse config dir.
- Se o login expirar, rodar:
  `GOOGLE_WORKSPACE_CLI_CONFIG_DIR=~/.config/gws-personal gws auth login`

## Inputs

- **Label** (default `conteúdo/pt-br`). IDs conhecidos:
  - `conteúdo/pt-br` → `Label_164912791924782081`
  - `conteúdo/news` → `Label_5486583847962735453`
  - `conteúdo` → `Label_7128463214735769396`
  - Em caso de dúvida, rodar `python3 triagem.py labels` para reconfirmar os IDs.
- **Tamanho do lote** (default 10).

## Semântica da triagem

- A fila é o conjunto de e-mails **NÃO-LIDOS** do label.
- **📥 Guardar** = "quero ler" → **não faz nada** (continua não-lido).
- **🗑️ Descartar** = "não quero ler" → **marca como lido** (sai da fila).

## Fluxo

Diretório da skill: `.claude/skills/triagem-conteudo/`. Rodar o script de lá.

### 1. Puxar o lote

```
python3 triagem.py fetch <LABEL_ID> <N>
```

Retorna JSON: `{"unread_total": N, "items": [{id, from, subject, date, body}, ...]}`.
O `body` já vem limpo (texto plano, sem HTML) e truncado em ~8000 caracteres.

### 2. Resumir e dar veredito

Para cada item, ler o `body` e gerar:

- **Resumo** denso o suficiente para muitas vezes **substituir a leitura** do
  original (não um teaser; entregue o miolo).
- **2–3 takeaways** — os pontos concretos do conteúdo.
- **Veredito sugerido**: 📥 guardar ou 🗑️ descartar, com motivo curto.

**Critério central (calibrado com o usuário):** o veredito NÃO é "isto é bom
conteúdo?", e sim **"depois do meu resumo, ainda vale o usuário abrir o
original?"**.

- 🗑️ **Descartar** quando o resumo **esgota** o e-mail — se ele já entendeu o
  ponto lendo o resumo, não precisa do original. Vale para análises/takes
  cujo miolo cabe em 2-3 frases (ex.: "paradoxo de Jevons no pricing da
  Anthropic" — entendeu, pronto). Também: divulgação (live/episódio/curso),
  promo, despedida de newsletter.
- 📥 **Guardar** quando abrir o original **premia** além do resumo: profundidade
  que não cabe no resumo, **narrativa que ele gosta de ler** (ex.: Paradigma
  contando uma história, casos reais), ou material de referência reaproveitável.
- Não há regra fixa por fonte — avaliar cada e-mail. Mas observar que o usuário
  gosta de **história/caso/princípio atemporal** e cansa de **take tático sobre
  o mercado de IA/SaaS** cujo essencial já vem no resumo.

### 3. Apresentar a tabela

Tabela numerada (1..N) com: nº, remetente curto, assunto, resumo (1 linha),
veredito sugerido. Os takeaways podem ir abaixo da tabela, por item, para o
usuário aprofundar quando quiser. Mostrar `unread_total` para dar noção do
quanto falta.

Perguntar ao usuário quais ele quer **mudar** em relação à sugestão (ex.:
"concordo, mas guarda o 3 e o 7"). Default = aceitar as sugestões.

### 4. Aplicar

Marcar como lidos os **descartados** (os que ficaram 🗑️ após o ajuste):

```
python3 triagem.py mark-read <id1,id2,id3>
```

Os "guardar" não recebem nenhuma ação — permanecem não-lidos.

### 5. Continuar

Informar quantos foram marcados como lidos e quantos não-lidos restam no label
(`unread_total` menos os marcados). Perguntar se quer puxar o próximo lote.

## Observações

- Processar do mais recente para o mais antigo (ordem default da API).
- Nunca marcar como lido algo que o usuário marcou para guardar.
- Em caso de erro de auth, ver "Pré-requisitos".
