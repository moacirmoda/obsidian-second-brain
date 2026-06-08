---
name: apple-health-import
description: Importa treinos do Apple Health para o vault Obsidian a partir do export.zip gerado pelo app Saúde do iPhone. Cria uma nota por treino na raiz do vault usando o template de Treinos, de forma incremental e idempotente. Use quando o usuário pedir para importar treinos do Apple Health, processar o export do iPhone, ou atualizar o vault com atividades físicas recentes.
---

# Skill: apple-health-import

Processa o `export.zip` gerado pelo app Saúde do iPhone e cria/atualiza notas de treino no vault Obsidian, de forma **incremental** e **idempotente**. Nunca apaga nada.

## Quando usar

Use quando o usuário:

- Pedir para importar treinos do Apple Health
- Mencionar que fez o export do iPhone (`export.zip`)
- Pedir para atualizar o vault com atividades físicas

## Como rodar

```bash
# Incremental (usa o marcador .health-last-import; primeira vez varre tudo)
python3 .claude/skills/apple-health-import/apple_health_import.py

# ZIP em caminho específico
python3 .claude/skills/apple-health-import/apple_health_import.py ~/Downloads/export.zip

# Varredura completa, ignorando o marcador (ainda assim só mescla, não apaga)
python3 .claude/skills/apple-health-import/apple_health_import.py --full
```

## Como funciona

1. Resolve a janela: incremental a partir do marcador `.health-last-import`, ou tudo na primeira vez (ou com `--full`).
2. Faz parsing dos `Workout` do `export.xml` via **SAX** (ver observação abaixo), extraindo tipo, duração, calorias, distância, FC média/máxima e pace.
3. Para cada treino, o alvo é `YYYY-MM-DD Tipo.md` na raiz (dois treinos do mesmo tipo no mesmo dia viram `... 2.md`):
   - **Nota não existe** → cria pelo template de Treinos.
   - **Nota já existe** → **mescla, sem apagar**:
     - Preenche apenas as propriedades de frontmatter gerenciadas que estão **vazias** (`duração`, `calorias`, `frequência média`, `frequência máxima`). Valores já preenchidos nunca são sobrescritos; propriedades ausentes são inseridas.
     - Insere a tabela de métricas no corpo, sob `## Sessão`, se ainda não houver tabela lá.
     - Qualquer outra seção (ex.: `## WOD — CROSSFIT` da skill `tecnofit-wods`) é preservada intacta.
4. Atualiza `.health-last-import` e imprime relatório (`criadas | mescladas | já completas`).

## Frontmatter gerado

```yaml
---
categorias:
  - "[[Treinos]]"
tipo: "[[Corrida]]"        # Corrida | Caminhada | Musculação | Cross Training | Outros
data: 2026-05-07
duração: 46                # minutos
calorias: 353
frequência média: 156      # bpm — universal a todo treino
frequência máxima: 178     # bpm
---

## Sessão

| Métrica | Valor |
|---|---|
| Distância | 7.4 km |     # só Corrida/Caminhada
| Pace médio | 6:21 /km |  # só Corrida
```

## Interação com a skill `tecnofit-wods`

As duas skills alimentam a **mesma nota de treino do dia**. A `tecnofit-wods` adiciona a seção `## WOD — CROSSFIT`; esta skill preenche as métricas (frontmatter) e a tabela de `## Sessão`. A ordem não importa: ambas são aditivas e idempotentes. **Nunca** rodar uma reimportação destrutiva (apagar e recriar) — isso destruiria os WODs.

## Observações importantes

- **Nunca apaga**: a importação é sempre aditiva. Não remover nem recriar notas em massa.
- **Usar SAX, nunca `iterparse`**: o DTD interno do Apple Health faz o `iterparse` descartar os atributos dos elementos filhos (`WorkoutStatistics`), resultando em calorias, distância e FC sempre vazios. SAX com `feature_external_ges=False` resolve.
- **Distância já vem em km**: a Apple exporta `DistanceWalkingRunning` em km — não dividir por 1000.
- **Velocidade em km/hr**: a Apple exporta `RunningSpeed` com `unit=km/hr` — converter para pace com `pace_sec = 3600 / avg_speed`. Nunca assumir m/s; checar o campo `unit`.
- **Calorias/FC ausentes**: alguns treinos não têm esses dados — deixar o campo vazio no frontmatter, nunca usar 0.
- **ZIP padrão**: se o usuário não informar o caminho, assumir `~/Downloads/export.zip`.
