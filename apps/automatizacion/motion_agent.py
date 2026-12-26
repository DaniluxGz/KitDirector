"""Kit Motion 1.0 — local checks by default, explicit generation only."""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from agy_executor import MOTION_DIR, execute_agy
from motion_validator import validate_motion
from motion_export import export_motion, verify, digest

HOME = Path(__file__).resolve().parent
LOGS = HOME / 'logs'
STATE = HOME / 'estado' / 'motion'
RESOURCES = MOTION_DIR.parent / 'autoedit' / 'recursos'
TESTS = ('test_motion.py', 'test_continue.py', 'test_render.py')


def stamp():
    return datetime.now().strftime('%Y%m%d_%H%M%S_%f')


def save(path, data):
    # Replace only our own checkpoint after flushing the new version.
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent,
                                     delete=False) as stream:
        tmp = Path(stream.name)
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(path)


@contextmanager
def locked():
    # Let the operating system release the lock on interruption.
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / 'motion.lock').open('a+b') as stream:
        stream.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError('No se pudo bloquear Motion. Comprueba si ya está activo.') from exc
        yield


def history(slug):
    # Only trust an unambiguous legacy render log for this exact scene.
    ids = set()
    for path in LOGS.glob(f'render_{slug}_*.json'):
        try:
            if not re.fullmatch(r'render_' + re.escape(slug) + r'_\d{8}_\d{6}\.json', path.name):
                continue
            log = json.loads(path.read_text(encoding='utf-8-sig'))
            if log['status'] == 'SUCCESS':
                ids.add(str(UUID(log['conversation_id'])))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return ids.pop() if len(ids) == 1 else None


def archive():
    # Move only the three legacy launchers, preserving original names.
    files = [HOME / name for name in TESTS if (HOME / name).is_file()]
    if not files:
        return []
    folder = HOME / 'archivo' / ('pruebas_' + stamp())
    folder.mkdir(parents=True)
    for path in files:
        path.rename(folder / path.name)
    return [str(folder / p.name) for p in files]


def run(args):
    name = args.file
    if not re.fullmatch(r'[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*\.mp4', name) or Path(name).is_reserved():
        raise ValueError('Usa un nombre simple como S05_ketchup.mp4.')
    slug = name[:-4].replace('_', '-').lower()
    if not re.fullmatch(r'\d{1,5}(?:[.,]\d{1,6})?', args.seconds):
        raise ValueError('Duración inválida.')
    seconds = Decimal(args.seconds.replace(',', '.'))
    frames = round(seconds * 30)
    if frames < 1:
        raise ValueError('Duración insuficiente.')
    if not RESOURCES.is_dir() or not shutil.which('ffprobe'):
        raise RuntimeError('Revisa la carpeta recursos y la disponibilidad de ffprobe.')
    source = MOTION_DIR / 'renders' / name
    dest = RESOURCES / name
    folder = MOTION_DIR / 'componentes' / slug
    checkpoint = STATE / (slug + '.json')
    state = dict(scene=slug, file=name, frames=frames, conversation_id=history(slug))
    if checkpoint.exists():
        state = json.loads(checkpoint.read_text(encoding='utf-8'))
        if state['file'] != name or state['frames'] != frames:
            raise ValueError('Nombre o duración distintos del registro. Usa un ID nuevo para otra versión.')

    def mark(status, **fields):
        state.update(status=status, updated=stamp(), **fields)
        save(checkpoint, state)

    # An existing artifact always takes precedence over a new request.
    if args.crear and (source.exists() or dest.exists()):
        raise ValueError('Ya existe el MP4. Quita --crear para comprobarlo sin consumir cuota.')
    if not source.exists() and not dest.exists():
        if not args.crear:
            raise RuntimeError('No hay MP4. No se llamó a agy. Estado: ' + state.get('status', 'sin registro'))
        if state.get('status') not in (None, 'quota_paused'):
            raise RuntimeError('Intento previo registrado. Revisa el estado antes de repetir una generación.')
        if folder.exists():
            raise RuntimeError('Composición existente. No se regeneró. Revisa la sesión y el render pendiente.')
        brief = args.crear.read_text(encoding='utf-8-sig').strip()
        if not brief or len(brief) > 16000 or re.search(r'sin renderizar|no renderices', brief, re.I):
            raise ValueError('Revisa el prompt de Motion y autoriza el renderizado en el texto.')
        prompt = (f'Usa Motion. Crea {slug}, {seconds} s.\n{brief}\n'
                  f'Usa el ID {slug}. Si faltan logos usa nombres tipográficos. '
                  f'Renderiza mediante HyperFrames a renders/{name}, H.264 sin audio, '
                  f'1920x1080, 30 fps, {frames} fotogramas, un worker. '
                  'No sobrescribas recursos ni modifiques otras escenas. Confirma la ruta.')
        mark('submitted', prompt=prompt)
        result = execute_agy(prompt, dry_run=False)
        log = LOGS / f'motion_{slug}_{stamp()}.json'
        save(log, result)
        status = result.get('status')
        mark('quota_paused' if status == 'paused' else 'review',
             conversation_id=result.get('conversation_id'), log=str(log))
        if status != 'SUCCESS' or not source.is_file():
            raise RuntimeError(f'Sin exportación confirmada. Consulta {log} y {checkpoint}.')
    validation = validate_motion(slug)
    if validation.get('status') != 'valid':
        raise ValueError(f'Composición pendiente de revisión: {validation}')
    # Verify the existing destination directly on subsequent runs.
    if dest.exists():
        verify(dest, frames)
        sha = digest(dest)
        if source.exists() and digest(source) != sha:
            raise ValueError('Los MP4 difieren. Ambos quedan intactos.')
        action = 'already_present'
    else:
        sha = digest(source)
        action = 'copied'
    if state.get('sha256', sha) != sha:
        raise ValueError('El archivo cambió desde la última validación. Revisa la versión.')
    if action == 'copied':
        report = export_motion(name, frames)
        action, sha = report['status'], report['sha256']
    mark('ready', sha256=sha, destination=str(dest))
    output = dict(status=action, scene=slug, frames=frames, sha256=sha,
                  conversation_id=state.get('conversation_id'), state=str(checkpoint))
    if args.archivar:
        output['archived'] = archive()
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Comprueba y entrega un MP4 de Motion a AutoEdit.')
    parser.add_argument('file', help='Nombre del MP4, por ejemplo S05_ketchup.mp4')
    parser.add_argument('seconds', help='Duración en segundos a 30 fps')
    options = parser.add_mutually_exclusive_group()
    options.add_argument('--crear', type=Path, metavar='PROMPT.txt',
                         help='Autoriza una nueva generación con agy y consume cuota.')
    options.add_argument('--archivar', action='store_true',
                         help='Archiva las tres pruebas antiguas solo tras validar el recurso.')
    try:
        with locked():
            print(json.dumps(run(parser.parse_args()), indent=2, ensure_ascii=False))
    except KeyboardInterrupt:
        sys.exit('Interrumpido. Revisa el estado antes de reintentar.')
    except Exception as exc:
        sys.exit(f'Motion: {exc}')
