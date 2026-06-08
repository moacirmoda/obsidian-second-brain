#!/usr/bin/env python3
"""Importa treinos do Apple Health para o vault, de forma incremental e idempotente.

Nunca apaga notas. Para cada treino:
- Se a nota do dia/tipo não existe -> cria pelo template de Treinos.
- Se já existe -> preenche apenas as propriedades de frontmatter que estão
  VAZIAS (nunca sobrescreve valores existentes) e insere a tabela de métricas
  no corpo, sob "## Sessão", caso ainda não esteja lá. Outras seções (ex.:
  "## WOD — CROSSFIT" da skill tecnofit-wods) são preservadas intactas.

Uso:
    python3 apple_health_import.py [caminho_export.zip] [--full]

- Sem argumentos: usa ~/Downloads/export.zip e o marcador .health-last-import.
- --full: ignora o marcador e varre todo o histórico (ainda assim só mescla,
  não apaga).
"""

import os
import sys
import zipfile
import xml.sax
import xml.sax.handler
from datetime import datetime

VAULT = '/path/to/your-vault'
MARKER = os.path.join(VAULT, '.health-last-import')

# Propriedades de frontmatter gerenciadas por esta skill. Só são preenchidas
# quando estão vazias na nota existente; nunca sobrescritas.
MANAGED_KEYS = ('duração', 'calorias', 'frequência média', 'frequência máxima')

WORKOUT_TYPE_MAP = {
    'HKWorkoutActivityTypeRunning': 'Corrida',
    'HKWorkoutActivityTypeWalking': 'Caminhada',
    'HKWorkoutActivityTypeTraditionalStrengthTraining': 'Musculação',
    'HKWorkoutActivityTypeCrossTraining': 'Cross Training',
    'HKWorkoutActivityTypeOther': 'Outros',
}


class WorkoutHandler(xml.sax.handler.ContentHandler):
    """Parser SAX. NÃO usar iterparse: o DTD interno do Apple Health corrompe
    os atributos dos elementos filhos (WorkoutStatistics) com aquele parser."""

    def __init__(self, cutoff=None):
        self.cutoff = cutoff
        self.in_workout = False
        self.current = {}
        self.stats = []
        self.workouts = []

    def startElement(self, name, attrs):
        if name == 'Workout':
            self.in_workout = True
            self.current = dict(attrs)
            self.stats = []
        elif name == 'WorkoutStatistics' and self.in_workout:
            self.stats.append(dict(attrs))

    def endElement(self, name):
        if name != 'Workout' or not self.in_workout:
            return
        self.in_workout = False

        start_str = self.current.get('startDate', '')
        try:
            start = datetime.strptime(start_str[:19], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            return

        if self.cutoff and start <= self.cutoff:
            return

        activity = self.current.get('workoutActivityType', '')
        tipo = WORKOUT_TYPE_MAP.get(activity, 'Outros')
        duration = float(self.current.get('duration') or 0)
        calories = distance = hr_avg = hr_max = pace = None

        for s in self.stats:
            t = s.get('type', '')
            if t == 'HKQuantityTypeIdentifierActiveEnergyBurned':
                v = float(s.get('sum') or 0)
                if v > 0:
                    calories = round(v)
            elif t == 'HKQuantityTypeIdentifierDistanceWalkingRunning':
                v = float(s.get('sum') or 0)
                if v > 0:
                    distance = round(v, 2)
            elif t == 'HKQuantityTypeIdentifierHeartRate':
                a = float(s.get('average') or 0)
                m = float(s.get('maximum') or 0)
                if a > 0:
                    hr_avg = round(a)
                if m > 0:
                    hr_max = round(m)
            elif t == 'HKQuantityTypeIdentifierRunningSpeed':
                avg_speed = float(s.get('average') or 0)
                unit = s.get('unit', '')
                if avg_speed > 0:
                    # A Apple exporta RunningSpeed em km/hr. Nunca assumir m/s.
                    pace_sec = 3600 / avg_speed if unit == 'km/hr' else 1000 / avg_speed
                    pace = f"{int(pace_sec // 60)}:{int(pace_sec % 60):02d}"

        self.workouts.append({
            'start': start,
            'tipo': tipo,
            'duration_min': round(duration),
            'calories': calories,
            'distance_km': distance,
            'hr_avg': hr_avg,
            'hr_max': hr_max,
            'pace': pace,
        })


def parse_workouts(zip_path, cutoff=None):
    handler = WorkoutHandler(cutoff=cutoff)
    parser = xml.sax.make_parser()
    parser.setContentHandler(handler)
    parser.setFeature(xml.sax.handler.feature_external_ges, False)
    parser.setFeature(xml.sax.handler.feature_validation, False)
    with zipfile.ZipFile(zip_path) as zf:
        with zf.open('apple_health_export/export.xml') as f:
            parser.parse(f)
    return sorted(handler.workouts, key=lambda w: w['start'])


def session_table(w):
    """Tabela de métricas que vão no corpo (## Sessão). FC e calorias ficam no
    frontmatter; aqui só o que é específico de corrida/caminhada."""
    rows = []
    if w['tipo'] in ('Corrida', 'Caminhada') and w.get('distance_km'):
        rows.append(('Distância', f"{w['distance_km']} km"))
    if w['tipo'] == 'Corrida' and w.get('pace'):
        rows.append(('Pace médio', f"{w['pace']} /km"))
    if not rows:
        return ''
    lines = ['| Métrica | Valor |', '|---|---|']
    for label, value in rows:
        lines.append(f'| {label} | {value} |')
    return '\n'.join(lines)


def frontmatter_value(w, key):
    return {
        'duração': w['duration_min'],
        'calorias': w['calories'],
        'frequência média': w['hr_avg'],
        'frequência máxima': w['hr_max'],
    }[key]


def new_note(w):
    table = session_table(w)
    body = f"## Sessão\n\n{table}\n" if table else "## Sessão\n"
    fm = [
        '---',
        'categorias:',
        '  - "[[Treinos]]"',
        f'tipo: "[[{w["tipo"]}]]"',
        f'data: {w["start"].strftime("%Y-%m-%d")}',
    ]
    for key in MANAGED_KEYS:
        val = frontmatter_value(w, key)
        fm.append(f'{key}: {val if val else ""}')
    fm.append('---')
    return '\n'.join(fm) + '\n\n' + body


def merge_into(path, w):
    """Mescla dados na nota existente. Retorna True se algo mudou."""
    with open(path) as f:
        text = f.read()

    changed = False
    lines = text.split('\n')

    # Localizar bloco de frontmatter
    if lines and lines[0].strip() == '---':
        try:
            fm_end = lines.index('---', 1)
        except ValueError:
            fm_end = None
    else:
        fm_end = None

    if fm_end is not None:
        existing_keys = {}
        for i in range(1, fm_end):
            if ':' in lines[i]:
                k = lines[i].split(':', 1)[0].strip()
                existing_keys[k] = i

        for key in MANAGED_KEYS:
            val = frontmatter_value(w, key)
            if not val:
                continue
            if key in existing_keys:
                i = existing_keys[key]
                current = lines[i].split(':', 1)[1].strip()
                if current == '':
                    lines[i] = f'{key}: {val}'
                    changed = True
                # valor já preenchido -> não sobrescreve
            else:
                # propriedade ausente -> inserir antes do fechamento do frontmatter
                lines.insert(fm_end, f'{key}: {val}')
                fm_end += 1
                changed = True

    text = '\n'.join(lines)

    # Inserir a tabela no corpo, sob "## Sessão", se ainda não houver tabela lá.
    table = session_table(w)
    if table and '| Métrica | Valor |' not in text and '## Sessão' in text:
        # Inserir logo após o cabeçalho ## Sessão (que pode estar vazio)
        idx = text.index('## Sessão')
        after = idx + len('## Sessão')
        # pular linhas em branco existentes logo após o heading
        rest = text[after:]
        stripped = rest.lstrip('\n')
        text = text[:after] + '\n\n' + table + '\n' + ('\n' + stripped if stripped else '')
        changed = True

    if changed:
        with open(path, 'w') as f:
            f.write(text)
    return changed


def main():
    args = [a for a in sys.argv[1:]]
    full = '--full' in args
    args = [a for a in args if a != '--full']
    zip_path = os.path.expanduser(args[0]) if args else os.path.expanduser('~/Downloads/export.zip')

    cutoff = None
    if not full and os.path.exists(MARKER):
        with open(MARKER) as f:
            cutoff = datetime.fromisoformat(f.read().strip())

    workouts = parse_workouts(zip_path, cutoff=cutoff)

    seen = {}
    created = merged = skipped = 0
    for w in workouts:
        date_str = w['start'].strftime('%Y-%m-%d')
        base_name = f"{date_str} {w['tipo']}"
        seen[base_name] = seen.get(base_name, 0) + 1
        count = seen[base_name]
        filename = f"{base_name}.md" if count == 1 else f"{base_name} {count}.md"
        path = os.path.join(VAULT, filename)

        if os.path.exists(path):
            if merge_into(path, w):
                merged += 1
            else:
                skipped += 1
        else:
            with open(path, 'w') as f:
                f.write(new_note(w))
            created += 1

    with open(MARKER, 'w') as f:
        f.write(datetime.now().strftime('%Y-%m-%dT%H:%M:%S'))

    print(f"✓ {created} criadas | {merged} mescladas | {skipped} já completas")


if __name__ == '__main__':
    main()
