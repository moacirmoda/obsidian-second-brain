---
name: tecnofit-wods
description: Baixa os WODs de CrossFit dos dias em que o usuário fez check-in na Tecnofit Box e funde com as notas de treino do vault (ou cria uma nota nova). Use quando o usuário pedir para importar os WODs da Tecnofit, atualizar os treinos de CrossFit, ou registrar os workouts do box no vault.
---

# Skill: tecnofit-wods

Baixa o WOD de CrossFit de **todos os dias em que o usuário fez check-in** na Tecnofit Box e salva no vault, de forma **incremental** e **idempotente**: funde com a nota de treino do dia ou cria uma nota nova.

## Quando usar

Use quando o usuário:

- Pedir para importar os WODs da Tecnofit / do box
- Pedir para atualizar os treinos de CrossFit
- Quiser registrar os workouts feitos no vault

## Pré-requisitos

- `TECNOFIT_EMAIL` e `TECNOFIT_PASS` no `.env` global do vault (`/path/to/your-vault/.env`). O `.env` está no `.gitignore`.
- `certifi` recomendado (evita erro de cert no Python do python.org); o script funciona sem, usando o trust store padrão.

## Como rodar

```bash
# Incremental (usa o marcador .tecnofit-last-import; primeira vez varre desde 2024-04-01)
python3 .claude/skills/tecnofit-wods/tecnofit_wods.py

# Um mês específico
python3 .claude/skills/tecnofit-wods/tecnofit_wods.py 2026-05

# Intervalo explícito
python3 .claude/skills/tecnofit-wods/tecnofit_wods.py 2024-04-01 2026-06-05

# Varredura completa, ignorando o marcador
python3 .claude/skills/tecnofit-wods/tecnofit_wods.py --full
```

## Como funciona

1. Lê as credenciais do `.env` global e faz login fresh em `POST /auth` (token não é persistido).
2. Decodifica o JWT para obter `empresa_id` (gym) e `user_id`, e descobre o `programId` do CrossFit (`name == "CROSSFIT"`, fallback `24369`).
3. Resolve a janela de datas: incremental a partir do marcador `.tecnofit-last-import` (com folga retroativa de 3 dias), ou desde `2024-04-01` na primeira vez.
4. Para cada dia, chama `GET /v2/{gym}/crossfit/wod/{data}/programs/{programId}`. Se `checkinId > 0` e houver `wods[]`, monta a seção markdown `## WOD — CROSSFIT`.
5. Grava no vault:
   - Se já existe `YYYY-MM-DD *.md` com `categorias: [[Treinos]]` → anexa a seção (a menos que já tenha `## WOD — CROSSFIT`, caso em que pula — idempotente).
   - Senão → cria `YYYY-MM-DD CrossFit.md` pelo template de Treinos (`tipo: [[CrossFit]]`, métricas vazias — vêm depois da fusão com o Apple Health).
6. Atualiza `.tecnofit-last-import` e imprime relatório (criadas / fundidas / puladas).

A seção do WOD carrega um comentário `<!-- tecnofit-checkin: {id} -->` para rastreio e idempotência.

## Observações

- **Idempotente**: rodar de novo sobre dias já importados não duplica nada (pula notas que já têm `## WOD — CROSSFIT`).
- **Sinal de check-in**: usar apenas `checkinId` do endpoint `/programs/{programId}`. Os endpoints de catraca/presença NÃO servem.
- **Primeira varredura** (2024-04-01 → hoje, ~430 dias) faz ~1 request/dia — leva alguns minutos; depois é incremental.
- **Teste de aceitação**: maio/2026 deve dar **19 dias de check-in** (04, 06, 07, 08, 11–15, 18–22, 25–29).
- As métricas (duração/calorias/FC) ficam vazias nas notas novas — são preenchidas pela skill `apple-health-import` ao fundir com os dados do Apple Health.
