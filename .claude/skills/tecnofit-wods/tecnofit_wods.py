#!/usr/bin/env python3
"""
Skill tecnofit-wods — baixa os WODs de CrossFit dos dias em que o usuário fez
check-in na Tecnofit Box e funde com as notas de treino do vault.

Uso:
  python3 tecnofit_wods.py            # incremental (usa .tecnofit-last-import)
  python3 tecnofit_wods.py 2026-05    # força um mês específico
  python3 tecnofit_wods.py 2024-04-01 2026-06-05   # intervalo explícito
  python3 tecnofit_wods.py --full     # ignora o marcador, varre desde 2024-04-01

Sem deps obrigatórias (stdlib + certifi opcional para SSL no Python do python.org).
"""
import os, sys, re, json, base64, ssl, glob, urllib.request, urllib.error
from datetime import date, datetime, timedelta

VAULT = "/path/to/your-vault"
ENV_PATH = os.path.join(VAULT, ".env")
MARKER = os.path.join(VAULT, ".tecnofit-last-import")
FLOOR = date(2024, 4, 1)           # data-piso da 1ª varredura
LOOKBACK_DAYS = 3                   # folga retroativa no modo incremental
WOD_HEADING = "## WOD — CROSSFIT"
CROSSFIT_PROGRAM_FALLBACK = 24369

BASE = "https://rest.tecnofit.com.br"
UA = "Tecnofit Box/43.6.0 (Android 14; sdk_gphone64_arm64; emu64a; arm64-v8a)"

try:
    import certifi
    _SSL = ssl.create_default_context(cafile=certifi.where())
except Exception:
    _SSL = ssl.create_default_context()


# ---------- HTTP / auth ----------

def _req(method, path, token=None, body=None):
    url = BASE + path
    headers = {"User-Agent": UA, "Accept-Encoding": "identity",
               "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30, context=_SSL) as r:
            return r.status, json.loads(r.read().decode() or "null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode() or "null")
        except Exception:
            return e.code, None


def login(email, password):
    st, body = _req("POST", "/auth", body={"email": email, "password": password})
    if st != 200 or not body or "token" not in body:
        raise SystemExit(f"Login falhou (HTTP {st}): {body}")
    return body["token"]


def jwt_claims(token):
    p = token.split(".")[1]
    p += "=" * (-len(p) % 4)
    return json.loads(base64.urlsafe_b64decode(p))


def load_env():
    creds = {}
    try:
        with open(ENV_PATH) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                creds[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    email = os.environ.get("TECNOFIT_EMAIL") or creds.get("TECNOFIT_EMAIL")
    password = os.environ.get("TECNOFIT_PASS") or creds.get("TECNOFIT_PASS")
    if not email or not password:
        raise SystemExit(f"Defina TECNOFIT_EMAIL e TECNOFIT_PASS em {ENV_PATH}")
    return email, password


# ---------- WOD API ----------

def discover_crossfit_program(token, gym, today):
    st, body = _req("GET", f"/v2/{gym}/crossfit/wod/{today}/programs", token=token)
    if st == 200 and body:
        for p in body.get("programs", []):
            if (p.get("name") or "").strip().upper() == "CROSSFIT":
                return p["programId"]
    return CROSSFIT_PROGRAM_FALLBACK


def get_program_detail(token, gym, d, program_id):
    st, body = _req("GET", f"/v2/{gym}/crossfit/wod/{d}/programs/{program_id}",
                    token=token)
    if st == 200 and body and body.get("programs"):
        return body["programs"][0]
    return None


# ---------- markdown ----------

def build_wod_section(detail, checkin_id):
    lines = [WOD_HEADING, f"<!-- tecnofit-checkin: {checkin_id} -->", ""]
    for w in detail.get("wods", []):
        title = (w.get("name") or w.get("workoutStepType") or "").strip()
        text = (w.get("workoutDayText") or "").strip()
        if not title and not text:
            continue
        lines.append(f"### {title or 'WOD'}")
        if text:
            lines.append(text)
        result = w.get("result")
        if isinstance(result, str) and result.strip():
            lines.append(f"\n**Resultado:** {result.strip()}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def find_treino_note(ds):
    for path in sorted(glob.glob(os.path.join(VAULT, f"{ds} *.md"))):
        try:
            with open(path) as f:
                head = f.read(600)
        except OSError:
            continue
        if "[[Treinos]]" in head:
            return path
    return None


def write_wod(ds, detail, checkin_id):
    """Funde com a nota de treino do dia ou cria CrossFit.md. Retorna ('created'|'merged'|'skipped', filename)."""
    section = build_wod_section(detail, checkin_id)
    existing = find_treino_note(ds)
    if existing:
        with open(existing) as f:
            content = f.read()
        if WOD_HEADING in content:
            return ("skipped", os.path.basename(existing))
        sep = "" if content.endswith("\n\n") else ("\n" if content.endswith("\n") else "\n\n")
        with open(existing, "w") as f:
            f.write(content + sep + section)
        return ("merged", os.path.basename(existing))

    filename = f"{ds} CrossFit.md"
    filepath = os.path.join(VAULT, filename)
    content = (
        "---\n"
        "categorias:\n"
        '  - "[[Treinos]]"\n'
        'tipo: "[[CrossFit]]"\n'
        f"data: {ds}\n"
        "duração: \n"
        "calorias: \n"
        "frequência média: \n"
        "frequência máxima: \n"
        "---\n\n"
        "## Sessão\n\n"
        f"{section}"
    )
    with open(filepath, "w") as f:
        f.write(content)
    return ("created", filename)


# ---------- janela de datas ----------

def daterange(start, end):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


def resolve_window(argv):
    today = date.today()
    args = [a for a in argv if a != "--full"]
    full = "--full" in argv

    if len(args) == 2:                       # intervalo explícito YYYY-MM-DD YYYY-MM-DD
        return date.fromisoformat(args[0]), date.fromisoformat(args[1])
    if len(args) == 1:                        # um mês YYYY-MM
        y, m = map(int, args[0].split("-"))
        start = date(y, m, 1)
        end = (date(y + (m == 12), (m % 12) + 1, 1) - timedelta(days=1))
        return start, min(end, today)

    if not full and os.path.exists(MARKER):
        with open(MARKER) as f:
            last = datetime.fromisoformat(f.read().strip()).date()
        start = max(FLOOR, last - timedelta(days=LOOKBACK_DAYS))
    else:
        start = FLOOR
    return start, today


# ---------- main ----------

def main():
    start, end = resolve_window(sys.argv[1:])
    email, password = load_env()

    token = login(email, password)
    claims = jwt_claims(token)
    gym, user = claims["empresa_id"], claims["user_id"]
    program_id = discover_crossfit_program(token, gym, date.today().isoformat())
    print(f"# user_id={user} empresa_id={gym} programId={program_id}")
    print(f"# janela: {start} → {end}\n")

    created, merged, skipped = [], [], []
    checkin_days = 0
    for d in daterange(start, end):
        ds = d.isoformat()
        detail = get_program_detail(token, gym, ds, program_id)
        if not detail:
            continue
        checkin_id = detail.get("checkinId") or 0
        if checkin_id <= 0 or not detail.get("wods"):
            continue
        checkin_days += 1
        status, fname = write_wod(ds, detail, checkin_id)
        {"created": created, "merged": merged, "skipped": skipped}[status].append(fname)
        print(f"{ds}  {status:8}  {fname}")

    with open(MARKER, "w") as f:
        f.write(datetime.now().strftime("%Y-%m-%dT%H:%M:%S"))

    print(f"\n# {checkin_days} dias com check-in")
    print(f"# {len(created)} criadas, {len(merged)} fundidas, {len(skipped)} puladas")


if __name__ == "__main__":
    main()
