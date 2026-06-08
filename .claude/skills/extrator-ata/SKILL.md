---
name: extrator-ata
description: Extrai uma ata estruturada (resumo executivo, decisões, tarefas com responsável e prazo, direções, pontos em aberto, riscos, insights e discordâncias) a partir de transcrições de reuniões do Google Meet com "Anotações do Gemini". Use sempre que o usuário pedir para "gerar ata", "extrair ata", "processar transcrição de reunião", "extrair decisões e tarefas de uma reunião", ou mencionar um arquivo de "Anotações do Gemini" em ~/Downloads. Lê o arquivo de transcrição de ~/Downloads e salva a ata em Markdown no mesmo diretório com nomenclatura "YYYY-MM-DD-ata-<slug-do-nome-da-reuniao>.md".
---

# Extrator de Ata

Skill para transformar transcrições brutas de reuniões do Google Meet (com Anotações do Gemini) em atas estruturadas em Markdown, prontas para serem coladas no Notion.

## Quando usar

Use quando o usuário pedir para:

- Gerar uma ata de reunião
- Processar uma transcrição do Google Meet
- Extrair decisões, tarefas, próximos passos de uma reunião
- Sintetizar o que rolou em uma reunião a partir das Anotações do Gemini
- Transformar um arquivo "Anotações do Gemini" em registro estruturado

## Inputs

**Arquivo de transcrição** em `~/Downloads/`, com a seguinte nomenclatura padrão gerada pelo Google Meet/Gemini:

```
<Nome da Reunião> - YYYY_MM_DD HH_MM GMT-XX_XX - Anotações do Gemini.<ext>
```

Exemplo real:
```
Follow-up PoC  Visão Unificada de Performance - 2026_05_11 11_30 GMT-03_00 - Anotações do Gemini.docx
```

Extensões possíveis: `.docx`, `.txt`, `.md`, `.pdf`. Use a ferramenta apropriada para ler o conteúdo conforme o formato.

**Pauta prévia** (opcional): se o usuário fornecer pauta prévia explicitamente — seja colando no chat ou apontando para outro arquivo —, repassar essa informação ao prompt de extração.

## Processo

### 1. Localizar o(s) arquivo(s)

Liste arquivos em `~/Downloads/` que terminam com `Anotações do Gemini.<ext>`, onde `<ext>` pode ser `.md`, `.txt`, `.docx` ou `.pdf`. Use o comando:

```bash
ls ~/Downloads/*"Anotações do Gemini"* 2>/dev/null
```

Comportamento conforme o resultado:

- **Um único arquivo**: prossiga com o fluxo normal (passos 2 a 7) para esse arquivo.
- **Múltiplos arquivos**: processe **todos**, em paralelo, usando um subagente por arquivo. Cada subagente executa os passos 2 a 7 para o seu arquivo, independentemente dos outros. Veja "Orquestração com subagentes" abaixo.
- **Nenhum arquivo**: avise o usuário e peça o caminho exato.

Se o usuário fornecer um caminho específico, use diretamente sem buscar — processe só aquele arquivo.

### 2. Parsear o nome do arquivo

Da nomenclatura padrão, extraia:

- **Título da reunião**: tudo que vem antes do primeiro ` - YYYY_MM_DD`. Normalize colapsando espaços múltiplos em um único espaço, mas preserve case e acentos.
- **Data da reunião**: a parte `YYYY_MM_DD`, convertida para o formato `YYYY-MM-DD`.

Exemplo:
- Input: `Follow-up PoC  Visão Unificada de Performance - 2026_05_11 11_30 GMT-03_00 - Anotações do Gemini.docx`
- Título normalizado: `Follow-up PoC Visão Unificada de Performance`
- Data: `2026-05-11`

**Caso especial — arquivo sem título (ex: "Reunião iniciada às YYYY_MM_DD ...")**:
Se o nome do arquivo não contiver um título antes da data (ex: começa com "Reunião iniciada às"), **não interrompa o fluxo**. Leia o conteúdo da transcrição (passo 3) e infira o título a partir dos temas centrais discutidos. Use a forma: `Reunião — <tema inferido>` (ex: `Reunião — Alinhamento de produto e processos`). Sinalize no relatório final que o título foi inferido e qual foi usado.

Se o nome do arquivo **não** seguir nenhum padrão reconhecível (não é o padrão com título nem o padrão "Reunião iniciada às"), avise o usuário e peça confirmação do título e da data antes de prosseguir.

### 3. Ler o conteúdo da transcrição

Conforme a extensão:

- `.txt`, `.md`: ler diretamente.
- `.docx`: usar `python-docx` (`pip install python-docx --break-system-packages` se necessário) ou `pandoc` via bash para converter para texto.
- `.pdf`: usar `pdftotext` (via `poppler-utils`) ou `pypdf`.

Se a leitura falhar, avise o usuário e sugira que ele exporte o documento como `.txt` ou `.md` e tente novamente.

### 4. Aplicar o prompt de extração

Leia o arquivo `prompt.md` desta skill e use suas instruções para gerar o conteúdo da ata. Passe ao prompt:

- O conteúdo bruto da transcrição
- O título normalizado da reunião (a ser usado no `# H1` do output)
- A data no formato `YYYY-MM-DD` (a ser usada no campo "Data" do output)
- A pauta prévia, se fornecida pelo usuário

Siga rigorosamente os princípios e a estrutura definidos em `prompt.md`. Não invente, não silencie ausências, não atribua responsáveis por inferência fraca.

### 5. Gerar o nome do arquivo de saída

Aplique estas regras ao título da reunião para gerar o slug:

1. Converter para minúsculas.
2. Remover acentos (ex: `ã` → `a`, `ç` → `c`, `é` → `e`).
3. Substituir qualquer caractere que não seja `[a-z0-9-]` por hífen.
4. Colapsar múltiplos hífens consecutivos em um único hífen.
5. Remover hífens no início e no fim.

Combine com a data para formar o nome final:

```
YYYY-MM-DD-ata-<slug>.md
```

Exemplo:
- Título: `Follow-up PoC Visão Unificada de Performance`
- Data: `2026-05-11`
- Output: `2026-05-11-ata-follow-up-poc-visao-unificada-de-performance.md`

### 6. Salvar o output

Escreva o arquivo gerado em `~/Downloads/<nome-do-arquivo>.md`. Se já existir arquivo com o mesmo nome, **não sobrescreva sem confirmar**: avise o usuário e pergunte se deve substituir ou salvar com sufixo numérico (`-2`, `-3`, etc.).

### 7. Confirmar ao usuário

Ao final, informe:

- O caminho completo do arquivo gerado
- Um resumo curto de uma frase do que foi extraído (ex: "Ata gerada com 3 decisões, 7 tarefas e 2 pontos em aberto.")

Não cole o conteúdo da ata no chat — ela já está no arquivo. O usuário vai abrir, revisar e colar no Notion manualmente.

## Orquestração com subagentes

Quando houver múltiplos arquivos de transcrição a processar, dispare um subagente **em paralelo** para cada arquivo. Cada subagente deve:

- Receber o caminho absoluto do arquivo de transcrição que vai processar.
- Ter acesso a este `SKILL.md` e ao `prompt.md` da skill.
- Executar os passos 2 a 7 completos para o arquivo dele, de forma independente.
- Retornar: o caminho do arquivo de ata gerado, o resumo curto descrito no passo 7, e qualquer erro ou aviso (ex: nome fora do padrão, conflito de output já existente).

Os subagentes são independentes entre si — não dependa de resultado de um para começar outro.

Após todos terminarem, o agente principal apresenta ao usuário **um único relatório consolidado**:

- **Atas geradas com sucesso**: lista com caminho completo + resumo curto de cada.
- **Arquivos que precisam de intervenção**: agrupados ao final (nome fora do padrão, conflito de nome de output, falha de leitura). O usuário responde de uma vez só.

Não interrompa o processamento no meio para perguntar sobre um arquivo individual — agrupe todas as perguntas no relatório final.

## Implementação sugerida

Use Python para os passos mecânicos (parsing, slug, IO). Implementação de referência para a geração do slug:

```python
import unicodedata
import re

def slugify(text: str) -> str:
    # Remove acentos
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    # Lowercase e substituição de não-alfanuméricos
    text = text.lower()
    text = re.sub(r"[^a-z0-9-]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text
```

Para o parsing do nome do arquivo:

```python
import re
from pathlib import Path

def parse_filename(filename: str) -> tuple[str, str]:
    """Retorna (titulo_normalizado, data_iso)."""
    stem = Path(filename).stem  # remove a extensão
    match = re.match(
        r"^(.+?) - (\d{4})_(\d{2})_(\d{2}) \d{2}_\d{2} GMT[-+]\d{2}_\d{2} - Anotações do Gemini$",
        stem,
    )
    if not match:
        raise ValueError(f"Nome do arquivo não segue o padrão esperado: {filename}")
    titulo_raw, ano, mes, dia = match.groups()
    titulo = re.sub(r"\s+", " ", titulo_raw).strip()
    data = f"{ano}-{mes}-{dia}"
    return titulo, data
```

## Notas

- O output é sempre salvo em `~/Downloads/` — não em outros diretórios, a menos que o usuário peça explicitamente.
- O conteúdo da ata deve seguir exatamente a estrutura definida em `prompt.md`. Não improvise seções extras.
- Se a transcrição estiver vazia ou claramente truncada, avise o usuário antes de gerar a ata.
