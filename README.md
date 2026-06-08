# Obsidian Second Brain — estrutura de um vault sem pastas

Este é o **esqueleto público** do meu segundo cérebro pessoal em
[Obsidian](https://obsidian.md). Ele acompanha um post da minha newsletter e
existe para responder a uma pergunta: *dá para organizar centenas de notas sem
afundar numa hierarquia de pastas?*

Aqui está **a estrutura**, não o conteúdo. Todas as minhas notas reais
(tarefas, projetos, pessoas, saúde, sessões de terapia, exames, decisões de
trabalho) foram removidas. O que sobra é o que importa para você copiar: os
templates, as Bases, as categorias e as automações.

> ⚠️ Este repositório é um **template / referência**, não um vault para uso
> direto. Pegue as ideias, não os dados.

## A ideia central

Três regras sustentam tudo:

1. **As notas vivem na raiz do vault.** Não há pastas por assunto. Uma nota de
   tarefa, um filme e uma pessoa ficam lado a lado no mesmo diretório.
2. **A organização é por propriedades, não por lugar.** Cada nota carrega um
   frontmatter (YAML) com propriedades como `categorias`, `status`, `prazo`,
   `projetos`, `frentes`, `origem`. *Onde* a nota está não importa; o que
   importa é *o que ela declara sobre si*.
3. **As [Obsidian Bases](https://help.obsidian.md/bases) são as "visões".**
   Em vez de navegar por pastas, você consulta. Uma Base filtra e agrupa notas
   pelas suas propriedades — como uma query de banco de dados sobre o vault.

O fluxo é sempre o mesmo:

```
Template  →  define as propriedades  →  Base consulta as propriedades  →  visão
```

Mudar a organização nunca significa mover arquivos. Significa ajustar um
template, uma propriedade ou um filtro de Base.

## O que tem neste repositório

| Caminho | O que é |
| --- | --- |
| `Templates/` | O **schema**. 25 templates, um por tipo de nota (Tarefas, Projetos, Decisões, Filmes, Livros, Treinos, Pessoas…). Cada um define as propriedades que alimentam as Bases. |
| `Bases/` | As **visões**. Arquivos `.base` com filtros, agrupamentos e ordenações sobre as propriedades. |
| `Categorias/` | Notas-âncora de cada categoria. Servem de alvo para os links `[[Categoria]]` no frontmatter. |
| `.claude/skills/` | **Automações** (ver abaixo). |
| `.obsidian/` | Configuração do Obsidian: stack de plugins e tipos de propriedade. Sem dados locais (`workspace`, `graph`, `hotkeys` ficam de fora). |
| `*.md` na raiz | Notas de **exemplo fictícias** (`Projeto Exemplo`, `Tarefa Exemplo`, `Pessoa Exemplo`, `Filme Exemplo`) e as notas de **status** do workflow, só para as Bases renderizarem algo. |

## Automações (skills)

O vault é alimentado por skills do [Claude Code](https://claude.com/claude-code)
que cuidam da ingestão de dados. Elas estão aqui sanitizadas e servem de
referência de como conectar fontes externas a um vault baseado em propriedades:

| Skill | O que faz |
| --- | --- |
| `add-movies` | Cria notas de filmes via OMDB API a partir de uma lista de títulos. |
| `apple-health-import` | Importa treinos do `export.zip` do Apple Health. |
| `spotify-podcasts` | Importa episódios de podcast ouvidos no Spotify. |
| `tecnofit-wods` | Baixa WODs de CrossFit dos dias de check-in e funde com as notas de treino. |
| `torrent-download` | Busca torrents por IMDB ID via Jackett e adiciona no Transmission. |
| `yt-history` / `yt-import` | Lista e importa vídeos do YouTube com sumário e transcrição. |
| `triagem-conteudo-email` | Tria newsletters do Gmail e gera resumo + veredito. |
| `extrator-ata` | Extrai atas estruturadas de transcrições de reuniões. |
| `autocommit-vault` | Backup automático do vault, separando dados de estrutura. |
| `obsidian-cli` | Interage com o vault pelo terminal. |

As skills usam caminhos como `/path/to/your-vault` e usuário `your-username` —
ajuste para o seu ambiente. Segredos (API keys) vivem num `.env` local que
**nunca** é versionado; veja `.env-example`.

## Como usar como ponto de partida

1. Crie um vault novo no Obsidian.
2. Copie `Templates/`, `Bases/` e `Categorias/` para ele.
3. Ative os plugins de **Templates** e **Bases** (core do Obsidian).
4. Crie suas notas a partir dos templates e deixe as Bases organizarem.
5. (Opcional) Adapte as skills em `.claude/skills/` ao seu setup.

## O que NÃO está aqui (de propósito)

Todo o conteúdo pessoal foi deixado de fora: notas reais, anexos, exames,
histórico de saúde, dados de pessoas, decisões de trabalho, o `.env` com
credenciais e o histórico de commits do vault original. Este repo nasceu limpo,
do zero.

## Licença

[MIT](LICENSE) — use, adapte e compartilhe à vontade.
