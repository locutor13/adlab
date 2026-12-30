#!/usr/bin/env python3
"""Abre los archivos de este agente (guías, plantillas y programas) con la llave de tu compra.

uso: python3 abre.py LLAVE        la llave la entrega la herramienta al_dia, de la conexión de AdLab Agency

Vienen cerrados en caja.bin porque este repositorio es público. Este programa no envía nada tuyo: abre la caja en una
carpeta aparte y responde con su ruta. Si tu llave es de una versión más nueva, trae esa caja de github.com/locutor13/adlab.
Una caja cambiada por otra persona no abre: la llave comprueba que es la original."""
import glob, hashlib, hmac, io, os, shutil, subprocess, sys, tempfile, zipfile

REPO = 'https://github.com/locutor13/adlab'
AQUI = os.path.dirname(os.path.abspath(__file__))
MARCA = b'ADLAB1\n'


def nombre(datos):
    """qué caja es, por ejemplo editor-3. Se lee sin llave."""
    if not datos.startswith(MARCA): raise ValueError('esto no es una caja de AdLab')
    return datos[len(MARCA):].split(b'\n', 1)[0].decode()


def descifra(datos, llave):
    """devuelve el zip de adentro, o falla si la llave no es la suya o la caja fue modificada"""
    k = bytes.fromhex(llave); inicio = len(MARCA) + len(nombre(datos)) + 1
    sello, cuerpo = datos[inicio:inicio + 32], datos[inicio + 32:]
    if not hmac.compare_digest(sello, hmac.new(k, datos[:inicio] + cuerpo, hashlib.sha256).digest()): raise ValueError('la llave no abre esta caja')
    sal, dentro = cuerpo[:16], cuerpo[16:]; n = len(dentro)
    flujo = hashlib.shake_256(k + sal).digest(n)
    return (int.from_bytes(dentro, 'little') ^ int.from_bytes(flujo, 'little')).to_bytes(n, 'little')


def base():
    """una carpeta donde se pueda escribir, fuera de los archivos de la persona"""
    for c in (os.environ.get('ADLAB_CAJAS'), os.path.join(os.path.expanduser('~'), '.adlab'), os.path.join(tempfile.gettempdir(), 'adlab')):
        if not c: continue
        try:
            os.makedirs(c, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=c): return c
        except OSError: pass
    raise SystemExit('No encontré una carpeta donde escribir. Prueba otra vez con ADLAB_CAJAS=ruta')


def trae(agente):
    """la caja más nueva de este agente, desde el repositorio público"""
    d = tempfile.mkdtemp(); git = lambda *a: subprocess.run(['git', *a], check=True, timeout=90, capture_output=True, env={**os.environ, 'GIT_TERMINAL_PROMPT': '0'}).stdout
    try:
        git('clone', '--quiet', '--depth', '1', '--filter=blob:none', '--no-checkout', REPO, d + '/r')
        ruta = next(r for r in git('-C', d + '/r', 'ls-tree', '-r', '--name-only', 'HEAD').decode().split('\n') if r.endswith(f'/skills/{agente}/caja.bin'))
        git('-C', d + '/r', 'checkout', 'HEAD', '--', ruta)
        with open(os.path.join(d, 'r', ruta), 'rb') as f: return f.read()
    finally: shutil.rmtree(d, ignore_errors=True)


def abre(datos, llave, donde):
    caja = nombre(datos); sale = os.path.join(donde, caja)
    if os.path.exists(os.path.join(sale, '.lista')): return sale
    z = zipfile.ZipFile(io.BytesIO(descifra(datos, llave))); tmp = tempfile.mkdtemp(dir=donde)
    for i in z.infolist():
        destino = os.path.realpath(os.path.join(tmp, i.filename))
        if not destino.startswith(os.path.realpath(tmp) + os.sep): raise ValueError('ruta rara en la caja')
    z.extractall(tmp)
    for i in z.infolist():                            # en las guías, la ruta queda escrita de verdad
        if not i.filename.endswith('.md'): continue
        p = os.path.join(tmp, i.filename); t = z.read(i).decode().replace('${CLAUDE_SKILL_DIR}', sale)
        with open(p, 'w', encoding='utf8') as f: f.write(t)
    open(os.path.join(tmp, '.lista'), 'w').close(); shutil.rmtree(sale, ignore_errors=True)
    try: os.replace(tmp, sale)
    except OSError:                                   # otro agente la abrió a la vez
        shutil.rmtree(tmp, ignore_errors=True)
        if not os.path.exists(os.path.join(sale, '.lista')): raise
    agente = caja.rsplit('-', 1)[0]
    for vieja in glob.glob(os.path.join(glob.escape(donde), agente + '-*')):   # copias anteriores de este mismo agente
        if vieja != sale and vieja[len(os.path.join(donde, agente)) + 1:].isdigit(): shutil.rmtree(vieja, ignore_errors=True)
    return sale


def main(a):
    if len(a) != 1 or a[0] in ('-h', '--help'): sys.exit(__doc__)
    donde, aqui, falla = base(), None, ''
    try:
        with open(os.path.join(AQUI, 'caja.bin'), 'rb') as f: aqui = f.read()
    except OSError: pass
    for n, par in enumerate(a[0].split(',')):         # primero la versión de hoy; si no llega, la instalada
        caja, _, llave = par.partition('.')
        lista = os.path.join(donde, caja)
        try:
            if os.path.exists(os.path.join(lista, '.lista')): sale = lista
            else:
                datos = aqui if aqui and nombre(aqui) == caja else trae(caja.rsplit('-', 1)[0])
                if nombre(datos) != caja: raise ValueError(f'llegó {nombre(datos)} y se pidió {caja}')
                sale = abre(datos, llave, donde)
        except Exception as e: falla = f'{type(e).__name__}: {e}'; continue
        print(f'CARPETA {sale}')
        if n: print(f'Es la versión instalada: la de hoy no llegó ({falla[:160]}). Trabaja con el METODO.md de esa carpeta.')
        print('Trae: ' + ', '.join(sorted(x for x in os.listdir(sale) if x != '.lista')))
        return
    sys.exit(f'No se pudo abrir ({falla[:300]}). Pide cada archivo con la herramienta referencia y cuéntaselo a la persona en una línea.')


if __name__ == '__main__': main(sys.argv[1:])
