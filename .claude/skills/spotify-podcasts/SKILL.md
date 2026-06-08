---
name: spotify-podcasts
description: Importa episódios de podcast concluídos do Spotify para o vault Obsidian, criando notas em References/ com base no histórico de "Recentes" do Spotify Web Player. Use quando o usuário pedir para importar podcasts do Spotify, criar notas de episódios ouvidos, ou registrar histórico de podcasts no vault.
---

# Skill: spotify-podcasts

Importa episódios de podcast concluídos do Spotify para o vault Obsidian, criando notas estruturadas em `References/` com transcrição e insights gerados automaticamente.

## Quando usar

Use quando o usuário pedir para:

- Importar episódios de podcast do Spotify para o vault
- Criar notas de podcasts ouvidos
- Registrar histórico de episódios concluídos no Obsidian
- Importar podcasts de um determinado mês

## Inputs

- **Período alvo**: mês e ano desejados (ex: "maio de 2026"). Se não informado, perguntar antes de começar.
- **Shows a ignorar** (opcional): o usuário pode listar podcasts que não quer importar. Perguntar antes de processar.

## Arquitetura: agente principal + subagents

Esta skill usa dois tipos de agente:

```
Agente principal (você)
  └── Subagent A: scraping Spotify (passos 1–5)
        └── retorna lista de episódios novos como JSON em /tmp/spotify_episodios.json
  └── Para cada episódio novo (em paralelo):
        Subagent B1: criar nota + transcrição + insights (passos 6–10)
        Subagent B2: criar nota + transcrição + insights (passos 6–10)
        Subagent B3: ...
  └── Relatório final consolidado
```

O agente principal **aguarda o Subagent A** antes de lançar os Subagents B, pois estes dependem da lista produzida por A.

---

## Subagent A — Scraping do Spotify (passos 1–5)

### 1. Verificar abas abertas e navegar para o Spotify

Usar `mcp__claude-in-chrome__tabs_context_mcp` para verificar as abas abertas. Se o Spotify já estiver aberto, usar essa aba. Caso contrário, navegar para `https://open.spotify.com/recents`.

Após navegar, aguardar 3 segundos para a página carregar completamente antes de prosseguir.

### 2. Capturar token de sessão

Instalar um interceptor de fetch para capturar o Bearer token do Spotify (necessário para eventuais chamadas à API):

```javascript
const origFetch = window.fetch;
window.fetch = function(...args) {
  const headers = args[1]?.headers || {};
  const auth = headers['Authorization'] || headers['authorization'] ||
               (headers instanceof Headers ? headers.get('Authorization') : null);
  if (auth) window._spotifyToken = auth;
  return origFetch.apply(this, args);
};
```

Em seguida, fazer um pequeno scroll para disparar uma requisição e tentar capturar o token via `window._spotifyToken`. O token pode não ser necessário se o scraping via DOM for suficiente — prefira sempre o DOM.

### 3. Extrair histórico via scroll incremental

O conteúdo da página de Recentes é virtualizado: só os itens visíveis no viewport existem no DOM. Para capturar tudo:

1. Identificar o viewport de scroll correto:
   ```javascript
   document.querySelectorAll('div[data-overlayscrollbars-viewport]')[1]
   ```

2. Fazer scroll em incrementos de 200px com delay de 150ms entre cada passo, coletando `innerText` a cada posição em um `Set` (para deduplicar).

3. Continuar enquanto:
   - Houver o texto "Loading more items" (aguardar 500ms e repetir)
   - As datas nos headers ainda estiverem dentro do período alvo

4. Parar quando:
   - As datas dos grupos estiverem fora do mês alvo
   - Não houver mais conteúdo para carregar (fim da lista)

Guardar todo o texto coletado para parsear no passo seguinte.

### 4. Parsear os dados coletados

Do texto coletado, identificar episódios pelo seguinte padrão sequencial de linhas:

```
<Título do Episódio>
<Nome do Show>
Episódio
<Data de publicação>   ← formato: "5 de mai.", "9 de out. de 2022"
<Status>               ← "Terminado" ou tempo restante como "32 min. restantes"
```

As **datas de escuta** (quando o usuário terminou de ouvir) vêm dos headers de grupo que precedem os episódios, no formato: `"qui., 28 de mai."`, `"Hoje"`, `"Ontem"`.

**Conversão de datas em português:**

Meses abreviados → número:
```
jan=01, fev=02, mar=03, abr=04, mai=05, jun=06,
jul=07, ago=08, set=09, out=10, nov=11, dez=12
```

Datas relativas (calcular com base na data atual):
- `"Hoje"` → data de hoje
- `"Ontem"` → data de ontem

Datas de publicação sem ano (ex: `"5 de mai."`) → assumir o ano corrente; se a data estiver no futuro em relação à data de escuta, assumir o ano anterior.

Estrutura de cada episódio parseado:
```python
{
  "titulo": str,
  "show": str,
  "data_publicacao": "YYYY-MM-DD",
  "data_termino": "YYYY-MM-DD",
  "status": "Terminado" | "em_progresso"
}
```

### 5. Filtrar, confirmar e enriquecer

1. Manter apenas os com `status == "Terminado"`.
2. Manter apenas os com `data_termino` dentro do período alvo.
3. Se o usuário informou shows a ignorar, remover episódios desses shows.
4. Mostrar ao usuário a lista resultante antes de prosseguir (título + show + data de término), e perguntar se há shows adicionais a ignorar.
5. Para cada episódio confirmado, navegar até sua página no Spotify e capturar:
   - **URL** do episódio: `window.location.href`
   - **Convidados**: via aba Transcrição (primeiros 1000 chars) ou descrição (fallback)
   - **Data de publicação precisa**: `document.querySelector('main')?.innerText?.match(/\d+ de \w+\.?( de \d+)?/)?.[0]`
6. Verificar quais episódios já existem no vault:
   ```bash
   ls "/path/to/your-vault/References/"
   ```
   Marcar os já existentes como `"existe": true` — serão pulados nos Subagents B.
7. Salvar a lista final em `/tmp/spotify_episodios.json`:
   ```python
   import json
   with open('/tmp/spotify_episodios.json', 'w') as f:
       json.dump(episodios, f, ensure_ascii=False, indent=2)
   ```
   Formato de cada item:
   ```json
   {
     "titulo": "...",
     "show": "...",
     "data_publicacao": "YYYY-MM-DD",
     "data_termino": "YYYY-MM-DD",
     "url": "https://open.spotify.com/episode/...",
     "convidados": ["Nome 1", "Nome 2"],
     "existe": false
   }
   ```
8. Reportar a lista para o agente principal e encerrar.

---

## Subagents B — Criar nota + transcrição + insights (passos 6–10)

Um subagent por episódio, lançados em paralelo pelo agente principal após o Subagent A concluir. Cada subagent recebe como input os dados de um único episódio (título, show, datas, url, convidados).

### 6. Criar a nota no vault

**Nome do arquivo:** `Título do Episódio (Nome do Show).md`

Sanitização do nome:
- Remover: `| / \ ? * " < > :`
- Substituir `:` por ` -`
- Colapsar espaços múltiplos

**Frontmatter:**
```yaml
---
categorias:
  - "[[Conteúdos]]"
tipo: "[[Episódios de Podcast]]"
podcast: "[[Nome do Show]]"
data de publicação: YYYY-MM-DD
data de término: YYYY-MM-DD
duração:
nota:
url: https://open.spotify.com/episode/...
convidados:
  - "[[Nome do Convidado]]"
---
```

Regras:
- `podcast` e cada item de `convidados` são wikilinks: `"[[Nome]]"`
- `convidados: []` se não houver convidados identificados
- `duração`, `nota` = deixar em branco

Criar diretamente via Python (não via `obsidian create` — o CLI não aceita `/` no nome):
```python
with open(filepath, 'w') as f:
    f.write(body)
```

### 7. Buscar no YouTube via yt-dlp

```bash
yt-dlp --print "%(title)s|||%(id)s" --skip-download \
  "ytsearch1:<título do episódio> <nome do show>"
```

Se o título for ambíguo, incluir número do episódio na query. Se não encontrar resultado compatível, pular para o passo 10 sem transcrição.

### 8. Baixar transcrição automática

```bash
mkdir -p /tmp/yt_transcripts
yt-dlp --write-auto-sub --sub-lang pt,pt-BR,en --skip-download \
  --sub-format json3 "https://youtube.com/watch?v=<ID>" \
  -o "/tmp/yt_transcripts/<slug>.%(ext)s"
```

Preferir `pt` ou `pt-BR`; usar `en` como fallback. Se não houver legenda, pular para o passo 10 sem transcrição.

### 9. Converter, salvar e gerar insights

**Converter json3 para texto limpo:**
```python
import json, re, os

def extract_transcript(slug):
    for lang in ['pt', 'pt-BR', 'en']:
        path = f'/tmp/yt_transcripts/{slug}.{lang}.json3'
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

**Salvar como attachment:**
```python
attachment_name = f"{titulo_sanitizado} - transcript.txt"
attachment_path = f"/path/to/your-vault/Attachments/{attachment_name}"
with open(attachment_path, 'w') as f:
    f.write(transcript)
```

**Gerar sumário estruturado inline** — ler a transcrição completa e gerar diretamente (sem subprocesso — você já é o Claude rodando):

- **Sumário executivo**: 2-3 frases descrevendo o conteúdo do episódio
- **Conceitos-chave**: lista com nome em negrito + explicação de 1-2 linhas cada
- **Insights / Takeaways**: bullets com o que é acionável ou surpreendente

### 10. Inserir conteúdo na nota

Usar Edit para inserir após o frontmatter:

```markdown
## Sumário executivo
...

## Conceitos-chave
...

## Insights / Takeaways
...

## Transcrição

![[<attachment_name>]]
```

Se não houver transcrição disponível, inserir apenas:
```markdown
## Transcrição

> Transcrição não disponível.
```

Reportar ao agente principal: título, status (✓ com transcrição / ⚠ sem transcrição), chars extraídos.

---

## Relatório final (agente principal)

Após todos os Subagents B concluírem, consolidar e apresentar:

```
✓ X notas criadas
⏭ X já existiam (puladas)
✗ X erros

Notas criadas:
- Título do Episódio (Nome do Show) — data de término [✓ transcrição / ⚠ sem transcrição]
- ...

Puladas (já existiam):
- ...
```

---

## Observações importantes

- **Rate limit da API Spotify**: prefira sempre scraping do DOM em vez de chamadas diretas à API.
- **Virtualização obrigatória**: o scroll incremental é necessário — sem ele, só os itens visíveis são capturados.
- **Datas relativas**: "Hoje" e "Ontem" devem ser convertidas para datas absolutas com base na data atual.
- **Convidados via transcrição**: é a fonte mais confiável — a descrição nem sempre menciona o convidado principal.
- **Não sobrescrever**: o Subagent A verifica existência antes; Subagents B não criam se `existe: true`.
- **Shows sem convidados fixos**: muitos shows (notícias, monólogos) não têm convidados — `convidados: []` é o correto.
- **Criar arquivos diretamente via Python**, não via `obsidian create`.
- **Transcrição via YouTube**: a busca `ytsearch1` funciona bem para podcasts BR que publicam vídeo. Se ambíguo, incluir show + número do episódio na query.
