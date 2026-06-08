---
name: yt-import
description: Importa vídeos do YouTube para o vault Obsidian a partir de URLs, criando notas em References/ com sumário estruturado e transcrição completa. Use quando o usuário fornecer uma URL do YouTube e pedir para importar, documentar ou salvar o vídeo no vault.
---

# Skill: yt-import

Importa vídeos do YouTube para o vault Obsidian a partir de URLs, baixando a transcrição via `yt-dlp`, gerando um sumário estruturado e criando notas em `References/`.

## Quando usar

Use quando o usuário:

- Fornecer uma ou mais URLs do YouTube para importar ao vault
- Pedir para documentar, salvar ou criar nota de um vídeo do YouTube

Esta skill é independente da `yt-history` — não depende de `/tmp/yt_history.tsv`.

## Inputs

- **Uma ou mais URLs** do YouTube (ex: `https://www.youtube.com/watch?v=XXXXX`)

## Processo

### 1. Obter metadados do vídeo

Para cada URL, extrair título e canal via `yt-dlp`:

```bash
yt-dlp --print "%(title)s|||%(channel)s|||%(id)s" --skip-download "URL"
```

### 2. Verificar existência no vault

```python
import re, os

def sanitize(title):
    return re.sub(r'[<>:"/\\|?*#\[\]]', '', title)[:100]

vault = '/path/to/your-vault/References/'
existing = os.listdir(vault)

# Para cada vídeo: checar se filename já existe
```

### 3. Baixar transcrição via yt-dlp

```bash
mkdir -p /tmp/yt_transcripts
yt-dlp --write-auto-sub --sub-lang pt,pt-BR,en --skip-download --sub-format json3 \
  "URL" -o "/tmp/yt_transcripts/%(id)s.%(ext)s"
```

Se não houver legenda, criar a nota sem transcrição e informar o usuário.

### 4. Converter transcrição para texto

```python
import json, re, os

def extract_transcript(vid_id):
    for lang in ['pt', 'pt-BR', 'en']:
        path = f'/tmp/yt_transcripts/{vid_id}.{lang}.json3'
        if not os.path.exists(path):
            continue
        with open(path) as f:
            data = json.load(f)
        segments = []
        for event in data.get('events', []):
            if 'segs' not in event:
                continue
            text = ''.join(s.get('utf8', '') for s in event['segs'])
            text = text.replace('\n', ' ').strip()
            if text:
                segments.append(text)
        return re.sub(r' +', ' ', ' '.join(segments)).strip()
    return None
```

### 5. Criar nota inicial no vault

Criar `References/<título sanitizado>.md` com frontmatter + transcrição:

```python
from datetime import date

today = date.today().isoformat()

body = f"""---
categorias:
  - "[[Conteúdos]]"
tipo: "[[Vídeos]]"
canal: "{channel}"
url: "https://youtube.com/watch?v={vid_id}"
data de término: {today}
nota:
---

# {title}

## Transcrição

{transcript}
"""

with open(filepath, 'w') as f:
    f.write(body)
```

### 6. Gerar sumário estruturado

Com a nota criada, ler a transcrição e gerar diretamente (sem subprocesso — você já é o Claude rodando a skill):

- **Sumário executivo**: 2-3 frases descrevendo o conteúdo do vídeo
- **Conceitos-chave**: lista de conceitos/tópicos com nome em negrito + explicação de 1-2 linhas cada
- **Insights / Takeaways**: bullets com o que é acionável ou surpreendente

Inserir o bloco gerado **antes** de `## Transcrição` usando a ferramenta Edit.

### 7. Relatório final

```
✓ X notas criadas
⏭ X já existiam (puladas)
⚠ X sem transcrição disponível

Notas criadas:
- Título — Canal
```

## Observações importantes

- **Criar arquivos diretamente via Python**, não via `obsidian create` — o CLI não aceita `/` no parâmetro `name`.
- **Não sobrescrever**: sempre checar existência antes de criar.
- **Sumário gerado inline**: não usar `claude -p` nem subprocesso — o próprio agente lê a transcrição e gera o sumário após criar o arquivo.
- **Fallback sem transcrição**: se não houver legenda, criar a nota sem transcrição e sem sumário.
