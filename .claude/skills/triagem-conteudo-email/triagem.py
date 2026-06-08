#!/usr/bin/env python3
"""Auxiliar da skill triagem-conteudo.

Usa o `gws` (Google Workspace CLI) apontado para a conta pessoal via
GOOGLE_WORKSPACE_CLI_CONFIG_DIR=~/.config/gws-personal.

Subcomandos:
  labels                 lista os labels que contêm "conteúdo"
  fetch <LABEL_ID> [N]   puxa N (default 10) mensagens NÃO-LIDAS do label,
                         decodifica o corpo e imprime JSON pronto para resumo
  mark-read <ID,ID,...>  marca as mensagens como lidas (remove o label UNREAD)
"""
import base64
import json
import os
import re
import subprocess
import sys

CONFIG_DIR = os.path.expanduser("~/.config/gws-personal")
BODY_LIMIT = 8000  # caracteres de corpo enviados para resumo
TRIADO_LABEL = "Label_47"  # label "triado-conteudo": marca os "guardar" já triados
TRIADO_NAME = "triado-conteudo"


def gws(args):
    env = dict(os.environ, GOOGLE_WORKSPACE_CLI_CONFIG_DIR=CONFIG_DIR)
    out = subprocess.run(
        ["gws", *args, "--format", "json"],
        capture_output=True, text=True, env=env,
    )
    if out.returncode != 0:
        sys.stderr.write(out.stderr)
        sys.exit(out.returncode)
    # a primeira linha pode ser "Using keyring backend: keyring"
    lines = [l for l in out.stdout.splitlines() if not l.startswith("Using keyring")]
    text = "\n".join(lines).strip()
    if not text:
        return {}
    return json.loads(text)


def clean(text):
    return re.sub(r"\s+", " ", text).strip()


def extract_body(payload):
    plain, html = [], []

    def walk(p):
        mime = p.get("mimeType", "")
        data = p.get("body", {}).get("data")
        if data:
            try:
                txt = base64.urlsafe_b64decode(data).decode("utf-8", "replace")
            except Exception:
                txt = ""
            if mime == "text/plain":
                plain.append(txt)
            elif mime == "text/html":
                html.append(txt)
        for sub in p.get("parts", []):
            walk(sub)

    walk(payload)
    if plain:
        body = plain[0]
    elif html:
        body = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html[0], flags=re.S | re.I)
        body = re.sub(r"<[^>]+>", " ", body)
    else:
        body = ""
    return clean(body)[:BODY_LIMIT]


def cmd_labels():
    d = gws(["gmail", "users", "labels", "list", "--params", '{"userId":"me"}'])
    for l in d.get("labels", []):
        if "onte" in l["name"].lower():
            print(l["id"], "|", l["name"])


def cmd_fetch(label_id, n):
    listing = gws([
        "gmail", "users", "messages", "list", "--params",
        json.dumps({
            "userId": "me",
            "labelIds": [label_id, "UNREAD"],
            "q": f"-label:{TRIADO_NAME}",  # exclui os que já foram triados como "guardar"
            "maxResults": n,
        }),
    ])
    estimate = listing.get("resultSizeEstimate")
    items = []
    for m in listing.get("messages", []):
        d = gws([
            "gmail", "users", "messages", "get", "--params",
            json.dumps({"userId": "me", "id": m["id"], "format": "full"}),
        ])
        headers = {h["name"]: h["value"] for h in d["payload"].get("headers", [])}
        items.append({
            "id": m["id"],
            "from": headers.get("From", "?"),
            "subject": headers.get("Subject", "?"),
            "date": headers.get("Date", "?"),
            "body": extract_body(d["payload"]),
        })
    print(json.dumps({"unread_total": estimate, "items": items}, ensure_ascii=False))


def cmd_mark_read(ids):
    id_list = [i for i in ids.split(",") if i]
    gws([
        "gmail", "users", "messages", "batchModify",
        "--params", json.dumps({"userId": "me"}),
        "--json", json.dumps({"ids": id_list, "removeLabelIds": ["UNREAD"]}),
    ])
    print(f"marcadas como lidas: {len(id_list)}")


def cmd_keep(ids):
    """Aplica o label triado-conteudo nos "guardar" (continuam não-lidos,
    mas saem da fila de triagem)."""
    id_list = [i for i in ids.split(",") if i]
    gws([
        "gmail", "users", "messages", "batchModify",
        "--params", json.dumps({"userId": "me"}),
        "--json", json.dumps({"ids": id_list, "addLabelIds": [TRIADO_LABEL]}),
    ])
    print(f"guardadas (triadas): {len(id_list)}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "labels":
        cmd_labels()
    elif cmd == "fetch":
        cmd_fetch(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 10)
    elif cmd == "mark-read":
        cmd_mark_read(sys.argv[2])
    elif cmd == "keep":
        cmd_keep(sys.argv[2])
    else:
        sys.stderr.write(__doc__)
        sys.exit(1)
