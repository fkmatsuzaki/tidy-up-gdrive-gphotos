"""Limpeza opcional do Google Drive: manda para a Lixeira o que já está, idêntico, no Google Fotos.

Regras que o código garante:
- a chave do Google é criada pela própria pessoa; o programa não traz nenhuma;
- só entra na lista o arquivo com o mesmo SHA-256 no Google Takeout e em uma cópia feita por este programa;
- antes de cada item, confere de novo o arquivo no Drive e relê a cópia no computador;
- nada é apagado de vez: só existe "mandar para a Lixeira" e "restaurar";
- fala apenas com os endereços do Google listados abaixo.
"""
import base64
import collections
import csv
import ctypes
import hashlib
import http.client
import http.server
import json
import os
import re
import secrets
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor

import nucleo as n

AUTORIZAR = 'https://accounts.google.com/o/oauth2/v2/auth'
TROCAR = 'https://oauth2.googleapis.com/token'
REVOGAR = 'https://oauth2.googleapis.com/revoke'
API = 'https://www.googleapis.com/drive/v3/files'
# Para listar, bastam os dados dos arquivos (nome, tamanho, SHA-256). O acesso completo só é pedido na hora da limpeza:
# o Google não oferece uma permissão menor que mande para a Lixeira arquivos que o programa não criou.
LER, ESCREVER = 'https://www.googleapis.com/auth/drive.metadata.readonly', 'https://www.googleapis.com/auth/drive'
COFRE = n.DADOS / 'google.bin'
LIXEIRAS = {'lixeira', 'trash', 'bin', 'papelera', 'corbeille', 'papierkorb', 'cestino'}
TESTE, LOTE, MAX_JSON = 10, 40, 2_000_000


# ---------------------------------------------------------------- cofre: chave e acesso, cifrados pelo Windows

class _Bloco(ctypes.Structure):
    _fields_ = [('tam', ctypes.c_uint32), ('dados', ctypes.POINTER(ctypes.c_char))]


def _dpapi(funcao, dados):
    """Cifra ou decifra com a conta do Windows: outro usuário ou outro computador não consegue ler."""
    entrada, saida = _Bloco(len(dados), ctypes.cast(ctypes.create_string_buffer(dados, len(dados)), ctypes.POINTER(ctypes.c_char))), _Bloco()
    if not getattr(ctypes.windll.crypt32, funcao)(ctypes.byref(entrada), None, None, None, None, 1, ctypes.byref(saida)):
        raise OSError('o Windows recusou a operação')
    try:
        return ctypes.string_at(saida.dados, saida.tam)
    finally:
        livre = ctypes.windll.kernel32.LocalFree
        livre.argtypes = [ctypes.c_void_p]
        livre(saida.dados)


def ler_cofre():
    try:
        return json.loads(_dpapi('CryptUnprotectData', COFRE.read_bytes()))
    except (OSError, ValueError):
        return {}


def gravar_cofre(x):
    if not x:
        return COFRE.unlink(missing_ok=True)
    n.DADOS.mkdir(parents=True, exist_ok=True)
    tmp = COFRE.with_suffix('.tmp')
    tmp.write_bytes(_dpapi('CryptProtectData', json.dumps(x).encode()))
    os.replace(tmp, COFRE)


def guardar_chave(arquivo):
    """Lê o .json baixado do Google. Os endereços que vierem nele são ignorados: valem os deste programa."""
    try:
        if os.path.getsize(arquivo) > 20_000:
            raise ValueError
        with open(arquivo, encoding='utf-8-sig') as f:
            j = json.load(f)
        if 'web' in j:
            raise n.Aviso('Esta chave é do tipo "Aplicativo da Web". Crie outra, do tipo "App para computador" (Desktop app).')
        x = j['installed']
        ident, segredo = x['client_id'], x.get('client_secret', '')
        if not re.fullmatch(r'[\w-]+\.apps\.googleusercontent\.com', ident) or not isinstance(segredo, str):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        raise n.Aviso('Este arquivo não é uma chave do Google. Escolha o .json baixado na página do Google.') from None
    if ler_cofre().get('acessos'):
        raise n.Aviso('Encerre o acesso atual antes de trocar a chave.')
    gravar_cofre({'id': ident, 'segredo': segredo})


# ---------------------------------------------------------------- conversa com o Google

class SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


ABRIR = urllib.request.build_opener(SemRedirecionar).open
TEMPORARIO = {'rateLimitExceeded', 'userRateLimitExceeded', 'backendError', 'internalError'}


def pedir_token(**x):
    c = ler_cofre()
    if not c.get('id'):
        raise n.Aviso('Falta a sua chave do Google.')
    corpo = {'client_id': c['id'], **({'client_secret': c['segredo']} if c.get('segredo') else {}), **x}
    try:
        with ABRIR(urllib.request.Request(TROCAR, data=urllib.parse.urlencode(corpo).encode()), timeout=40) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            motivo = json.loads(e.read(20_000)).get('error', '')
        except (ValueError, AttributeError):
            motivo = ''
        if motivo == 'invalid_grant':
            raise n.Aviso('A autorização do Google venceu ou foi retirada. Conecte de novo.') from None
        if motivo in ('invalid_client', 'unauthorized_client'):
            raise n.Aviso('O Google não reconheceu a sua chave. Ela pode ter sido apagada; crie outra.') from None
        raise n.Aviso(f'O Google recusou o pedido ({motivo or e.code}).') from None
    except OSError:
        raise n.Aviso('Sem conexão com o Google. Confira a internet e tente de novo.') from None


def conectar(escopo, prog):
    """Abre a página de autorização do Google e espera a resposta neste computador."""
    if not ler_cofre().get('id'):
        raise n.Aviso('Falta a sua chave do Google.')
    estado, prova, veio = secrets.token_urlsafe(32), secrets.token_urlsafe(64), {}
    desafio = base64.urlsafe_b64encode(hashlib.sha256(prova.encode()).digest()).rstrip(b'=').decode()

    class Volta(http.server.BaseHTTPRequestHandler):
        timeout = 5

        def log_message(self, *a):
            pass

        def do_GET(self):
            u = urllib.parse.urlsplit(self.path)
            q = dict(urllib.parse.parse_qsl(u.query))
            certo = u.path == '/volta' and secrets.compare_digest(q.get('state', '').encode(), estado.encode())
            if certo:
                veio.update(q)
            corpo = ('Pronto. Feche esta aba e volte ao Organizador de Fotos.' if certo and 'code' in q else 'Acesso não autorizado. Volte ao Organizador de Fotos.').encode()
            self.send_response(200 if certo else 404)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Content-Length', str(len(corpo)))
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(corpo)
    s = http.server.HTTPServer(('127.0.0.1', 0), Volta)
    s.timeout = 1
    volta, fim = f'http://127.0.0.1:{s.server_port}/volta', time.monotonic() + 600
    try:
        webbrowser.open(AUTORIZAR + '?' + urllib.parse.urlencode({
            'client_id': ler_cofre()['id'], 'redirect_uri': volta, 'response_type': 'code', 'scope': escopo, 'access_type': 'offline',
            'prompt': 'consent', 'state': estado, 'code_challenge': desafio, 'code_challenge_method': 'S256'}))
        while not veio:
            prog('Esperando a sua autorização na página do Google', 0, 0)
            if time.monotonic() > fim:
                raise n.Aviso('A autorização não chegou em 10 minutos. Tente de novo.')
            s.handle_request()
    finally:
        s.server_close()
    if 'code' not in veio:
        raise n.Aviso('O acesso não foi autorizado. Nada mudou no seu Drive.')
    j = pedir_token(code=veio['code'], code_verifier=prova, grant_type='authorization_code', redirect_uri=volta)
    if escopo not in j.get('scope', '').split() or not j.get('refresh_token'):
        raise n.Aviso('A permissão não foi concedida. Ao conectar de novo, marque a caixa de acesso ao Google Drive.')
    c = ler_cofre()
    gravar_cofre({**c, 'acessos': {**c.get('acessos', {}), escopo: j['refresh_token']}})


def encerrar(esquecer_chave=False):
    """Cancela a autorização no Google e apaga o acesso deste computador."""
    c = ler_cofre()
    for escopo, t in list(c.get('acessos', {}).items()):
        try:
            ABRIR(urllib.request.Request(REVOGAR, data=urllib.parse.urlencode({'token': t}).encode()), timeout=40).close()
        except urllib.error.HTTPError as e:
            if e.code != 400:  # 400: já não valia
                raise n.Aviso('O Google não confirmou o fim do acesso. Tente de novo.') from None
        except OSError:
            raise n.Aviso('Sem conexão com o Google. O acesso continua ativo; tente de novo.') from None
        del c['acessos'][escopo]
        gravar_cofre(c)
    gravar_cofre({} if esquecer_chave else {k: c[k] for k in ('id', 'segredo') if k in c})


class Drive:
    def __init__(self, escopo):
        a = ler_cofre().get('acessos', {})
        self.renovar = a.get(ESCREVER) or (a.get(LER) if escopo == LER else None)
        if not self.renovar:
            raise n.Aviso('Conecte a sua conta do Google primeiro.')
        self.token, self.vence = '', 0
        self.acesso()  # já na abertura, para uma autorização vencida aparecer antes de começar

    def acesso(self):
        if time.monotonic() > self.vence:
            j = pedir_token(refresh_token=self.renovar, grant_type='refresh_token')
            self.token, self.vence = j['access_token'], time.monotonic() + j.get('expires_in', 3600) - 300
        return self.token

    def chamar(self, metodo, caminho='', corpo=None, **q):
        url = API + caminho + '?' + urllib.parse.urlencode(q)
        for vez in range(6):
            try:
                p = urllib.request.Request(url, method=metodo, data=json.dumps(corpo).encode() if corpo is not None else None,
                                           headers={'Authorization': 'Bearer ' + self.acesso(), 'Content-Type': 'application/json'})
                with ABRIR(p, timeout=60) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                try:
                    motivo = json.loads(e.read(50_000))['error']['errors'][0]['reason']
                except (ValueError, KeyError, IndexError, TypeError):
                    motivo = ''
                if motivo == 'accessNotConfigured':
                    raise n.Aviso('Falta ativar a API do Google Drive no seu projeto do Google (passo 2). Depois de ativar, espere alguns minutos.') from None
                if not (e.code in (429, 500, 502, 503, 504) or e.code == 403 and motivo in TEMPORARIO) or vez == 5:
                    raise ValueError(f'o Google respondeu {e.code} {motivo}'.strip()) from None
            except (OSError, http.client.HTTPException):
                if vez == 5:
                    raise ValueError('sem conexão') from None
            time.sleep(2 ** vez)

    def listar(self, q, campos):
        pg = None
        while True:
            r = self.chamar('GET', q=q, pageSize=1000, spaces='drive', fields=f'nextPageToken,incompleteSearch,files({campos})', **({'pageToken': pg} if pg else {}))
            yield r.get('files', [])
            if not (pg := r.get('nextPageToken')):
                return


# ---------------------------------------------------------------- comparação

def tabelas(db):
    db.executescript('''
      CREATE TABLE IF NOT EXISTS drive_hash(fonte TEXT, membro TEXT, bytes INT, mtime REAL, sha TEXT, PRIMARY KEY(fonte, membro));
      CREATE TABLE IF NOT EXISTS drive_itens(id TEXT PRIMARY KEY, nome TEXT, pasta TEXT, grupo TEXT, bytes INT, sha TEXT,
        estado TEXT, copia TEXT, link TEXT, ano TEXT);
      CREATE TABLE IF NOT EXISTS drive_feitos(id TEXT PRIMARY KEY, nome TEXT, pasta TEXT, bytes INT, sha TEXT, copia TEXT, link TEXT,
        teste INT, resultado TEXT, quando TEXT);''')


def pastas_sincronizadas():
    """Pastas deste computador que o Google Drive para computador espelha ou copia."""
    p = os.path.expandvars(r'%LOCALAPPDATA%\Google\DriveFS\root_preference_sqlite.db')
    if not os.path.isfile(p):
        return []
    try:
        d = sqlite3.connect('file:' + urllib.parse.quote(p.replace('\\', '/')) + '?mode=ro', uri=True, timeout=5)
        try:
            return [x.removeprefix('\\\\?\\') for x, in d.execute('SELECT last_seen_absolute_path FROM roots') if x]
        finally:
            d.close()
    except sqlite3.Error:
        return []


def no_drive(p, sincronizadas=None):
    """Uma cópia dentro da pasta do Drive sumiria junto com o arquivo do Drive: não serve como cópia de segurança."""
    if any(n.dentro(p, x) for x in (pastas_sincronizadas() if sincronizadas is None else sincronizadas)):
        return True
    return any(x.casefold() in ('meu drive', 'my drive', 'google drive', 'googledrive', 'drives compartilhados', 'shared drives', '.shortcut-targets-by-id') for x in os.path.abspath(p).split(os.sep))


def copias_locais(db, hashes):
    """Cópias feitas e conferidas por este programa, fora das pastas do Drive, por SHA-256."""
    S, C = pastas_sincronizadas(), {}
    for destino, sha in db.execute("SELECT destino,sha FROM copias WHERE resultado IN('copiado','ja_estava') AND sha<>''"):
        if sha in hashes and sha not in C and os.path.isfile(n.longo(destino)) and not no_drive(destino, S):
            C[sha] = destino
    return C


def ler_drive(d, prog):
    """Fotos e vídeos da própria pessoa em Meu Drive, com o caminho das pastas."""
    raiz = d.chamar('GET', '/root', fields='id')['id']
    pais, F = {}, []
    for lote in d.listar("mimeType='application/vnd.google-apps.folder' and trashed=false", 'id,name,parents'):
        pais.update({x['id']: (x['name'], (x.get('parents') or [''])[0]) for x in lote})
        prog('Lendo a lista do Google Drive', len(pais), 0)
    vistos = {}
    for lote in d.listar("(mimeType contains 'image/' or mimeType contains 'video/') and trashed=false and 'me' in owners",
                         'id,name,size,sha256Checksum,parents,ownedByMe,capabilities/canTrash'):
        F += lote
        prog('Lendo a lista do Google Drive', len(F), 0)

    def caminho(p):
        if p not in vistos:
            partes, x, voltas = [], p, 0
            while x != raiz and x in pais and voltas < 100:
                partes.append(pais[x][0])
                x, voltas = pais[x][1], voltas + 1
            # Backups de computadores não ficam em Meu Drive: apagar lá poderia apagar o original no computador.
            vistos[p] = partes[::-1] if x == raiz else None
        return vistos[p]
    return [{'id': x['id'], 'nome': x['name'], 'partes': caminho((x.get('parents') or [''])[0]), 'bytes': int(x.get('size') or 0), 'sha': x.get('sha256Checksum', ''),
             'pode': bool(x.get('ownedByMe') and x.get('capabilities', {}).get('canTrash'))} for x in F]


def chave_pasta(partes):
    """Pasta dentro do Takeout, igual para todas as partes do pedido, extraídas ou não."""
    P = [x.casefold() for x in partes]
    return '/'.join(P[len(P) - P[::-1].index('takeout'):] if 'takeout' in P else P)


def ler_takeout(pasta, prog):
    """(mídias, .json por pasta, problemas) do Takeout, em .zip ou extraído. Só lista; não lê o conteúdo."""
    M, J, ruins, k = [], collections.defaultdict(dict), [], 0

    def anotar(fonte, membro, partes, b, m):
        nome, onde = partes[-1], chave_pasta(partes[:-1])
        ext = os.path.splitext(nome)[1].lower()
        if ext == '.json':
            J[onde][nome.casefold()] = (fonte, membro)
        elif ext in n.FOTO | n.VIDEO and not LIXEIRAS & set(onde.split('/')):
            M.append({'fonte': fonte, 'membro': membro, 'pasta': onde, 'nome': nome, 'bytes': b, 'mtime': m})
    for raiz, pastas, nomes in os.walk(n.longo(pasta)):
        pastas[:] = [x for x in pastas if not os.path.islink(os.path.join(raiz, x)) and not os.path.isjunction(os.path.join(raiz, x))]
        for nome in nomes:
            k += 1
            if k % 500 == 0:
                prog('Procurando o Takeout', k, 0)
            p = os.path.join(raiz, nome)
            try:
                s = os.stat(p)
                if n.nuvem_ausente(s):
                    continue
                if nome.lower().endswith('.zip'):
                    with zipfile.ZipFile(p) as z:
                        for i in z.infolist():
                            if not i.is_dir():
                                anotar(p, i.filename, i.filename.split('/'), i.file_size, s.st_mtime)
                else:
                    anotar(p, '', p.split(os.sep), s.st_size, s.st_mtime)
            except (OSError, zipfile.BadZipFile, NotImplementedError):
                if nome.lower().endswith('.zip'):
                    ruins.append(nome)
    return M, J, ruins


def abrir(fonte, membro):
    if not membro:
        return open(fonte, 'rb')
    z = zipfile.ZipFile(fonte)
    try:
        f = z.open(membro)
    except BaseException:
        z.close()
        raise
    fechar = f.close
    f.close = lambda: (fechar(), z.close())
    return f


def resumo_de(fonte, membro, prog=lambda: None):
    f, h = abrir(fonte, membro), hashlib.sha256()
    try:
        while bloco := f.read(4 << 20):
            h.update(bloco)
            prog()
    finally:
        f.close()
    return h.hexdigest()


def hash_takeout(db, M, prog):
    tem = {(f, m): (b, t, s) for f, m, b, t, s in db.execute('SELECT * FROM drive_hash')}
    falta = []
    for x in M:
        b, t, s = tem.get((x['fonte'], x['membro']), (None, None, ''))
        if (b, t) == (x['bytes'], x['mtime']):
            x['sha'] = s
        else:
            falta.append(x)
    total, feito, ruins = sum(x['bytes'] for x in falta), 0, set()
    for x in falta:
        passo = lambda: prog('Comparando com o Google Fotos', feito, total)
        passo()
        try:
            x['sha'] = resumo_de(x['fonte'], x['membro'], passo)
            with db:
                db.execute('INSERT OR REPLACE INTO drive_hash VALUES(?,?,?,?,?)', (x['fonte'], x['membro'], x['bytes'], x['mtime'], x['sha']))
        except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, ValueError, zlib.error):
            ruins.add(os.path.basename(x['fonte']))
        feito += x['bytes']
    return sorted(ruins)


def ficha(x, J):
    """O .json da foto no Takeout. Sem ele não há prova de que o arquivo veio do Google Fotos."""
    base, ext = os.path.splitext(x['nome'].casefold())
    m = re.fullmatch(r'(.*)(\(\d+\))', base)
    opcoes = [(base + ext, '')] + ([(m[1] + ext, m[2])] if m else [])
    L = J.get(x['pasta'], {})
    for nome, num in opcoes:
        inteiro = nome + '.supplemental-metadata'
        # O Google corta nomes longos perto de 46 letras, às vezes no meio do nome da foto.
        for tam in range(len(inteiro), min(len(nome), 45) - 1, -1):
            if achou := L.get(inteiro[:tam] + num + '.json'):
                return achou
    return None


def prova(x, J):
    """Link e data do item no Google Fotos, ou None se ele não servir como prova."""
    if not (onde := ficha(x, J)):
        return None
    try:
        f = abrir(*onde)
        try:
            texto = f.read(MAX_JSON + 1)
        finally:
            f.close()
        j = json.loads(texto) if len(texto) <= MAX_JSON else {}
        link, origem = j['url'], j.get('googlePhotosOrigin') or {}
        if not re.fullmatch(r'https://photos\.google\.com/[\w/?=&.-]+', link) or j.get('trashed') or j.get('inLockedFolder'):
            return None
        if 'fromSharedAlbum' in origem or 'fromPartnerSharing' in origem:  # é de outra pessoa, que pode apagar quando quiser
            return None
        d = n.do_timestamp(j['photoTakenTime']['timestamp'])
        return {'link': link, 'ano': str(d.year) if d else ''}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError, RuntimeError, zipfile.BadZipFile):
        return None


def comparar(db, pasta, prog):
    tabelas(db)
    if not os.path.isdir(pasta):
        raise n.Aviso('Não encontrei a pasta do Takeout.')
    d = Drive(LER)
    try:
        D = ler_drive(d, prog)
    except ValueError as e:
        raise n.Aviso(f'Não consegui ler a lista do Google Drive: {e}.') from None
    if D and not any(x['sha'] for x in D):
        raise n.Aviso('O Google não informou o SHA-256 dos arquivos, então não dá para comparar com segurança.')
    M, J, ruins = ler_takeout(pasta, prog)
    if not M or not J:
        raise n.Aviso('Não achei fotos do Google Takeout nessa pasta. Escolha a pasta com os arquivos .zip ou com o Takeout extraído, incluindo os .json.')
    tamanhos, hashes = {x['bytes'] for x in D}, {x['sha'] for x in D if x['sha']}
    M = [x for x in M if x['bytes'] in tamanhos]  # tamanhos diferentes nunca são iguais
    ruins = sorted(set(ruins) | set(hash_takeout(db, M, prog)))
    nas_fotos, provas = set(), {}
    M = [x for x in M if x.get('sha') in hashes]
    for k, x in enumerate(M):
        if k % 100 == 0:
            prog('Conferindo os dados do Google Fotos', k, len(M))
        nas_fotos.add(x['sha'])
        if x['sha'] not in provas and (p := prova(x, J)):
            provas[x['sha']] = p
    C, novas = copias_locais(db, hashes), []
    for x in D:
        s, p = x['sha'], provas.get(x['sha'], {})
        estado = ('protegido' if x['partes'] is None or not x['pode'] else 'fora' if not s or s not in nas_fotos else 'sem_prova' if not p else 'sem_copia' if s not in C else 'sai')
        partes = x['partes'] or []
        novas.append((x['id'], x['nome'], ' / '.join(partes), ' / '.join(partes[:2]) or 'Soltos em Meu Drive', x['bytes'], s, estado, C.get(s, ''), p.get('link', ''), p.get('ano', '')))
    with db:
        db.execute('DELETE FROM drive_itens')
        db.executemany('INSERT OR REPLACE INTO drive_itens VALUES(?,?,?,?,?,?,?,?,?,?)', novas)
    return {'zips_ruins': ruins}


# ---------------------------------------------------------------- limpeza

NA_LIXEIRA = "resultado IN('na_lixeira','ja_na_lixeira')"
INCERTOS = ('enviando', 'o Google não confirmou')  # o pedido pode ter chegado ao Google: o Desfazer também passa por eles


def linhas(db, sql):
    cur = db.cursor()
    cur.row_factory = sqlite3.Row
    return [dict(r) for r in cur.execute(sql)]


def pendentes(db, grupos):
    G = set(grupos)
    return [r for r in linhas(db, f'''SELECT i.*,coalesce(f.resultado,'') AS antes FROM drive_itens i LEFT JOIN drive_feitos f ON f.id=i.id
            WHERE i.estado='sai' AND coalesce(f.resultado,'') NOT IN('na_lixeira','ja_na_lixeira') ORDER BY i.pasta,i.nome,i.id''') if r['grupo'] in G]


def situacao(db, c):
    """O que a tela mostra. Não fala com o Google."""
    tabelas(db)
    cofre = ler_cofre()
    a = cofre.get('acessos', {})
    escolhidas = c.get('drive_pastas') or []
    pastas = collections.defaultdict(lambda: [0, 0])
    for x in pendentes(db, [g for g, in db.execute('SELECT DISTINCT grupo FROM drive_itens')]):
        pastas[x['grupo']][0] += 1
        pastas[x['grupo']][1] += x['bytes']
    P = [v for g, v in pastas.items() if g in escolhidas]
    return {'chave': bool(cofre.get('id')), 'ler': bool(a), 'escrever': ESCREVER in a, 'takeout': c.get('drive_takeout', ''),
            'estados': {e: [q, b] for e, q, b in db.execute('SELECT estado,count(*),sum(bytes) FROM drive_itens GROUP BY 1')},
            'pastas': [{'nome': g, 'itens': q, 'bytes': b, 'ligada': g in escolhidas} for g, (q, b) in sorted(pastas.items(), key=lambda x: (-x[1][0], x[0]))],
            'itens': sum(v[0] for v in P), 'bytes': sum(v[1] for v in P),
            'teste': [{'nome': nome, 'link': link} for nome, link in db.execute(f'SELECT nome,link FROM drive_feitos WHERE teste=1 AND {NA_LIXEIRA}')],
            'feitos': dict(db.execute('SELECT resultado,count(*) FROM drive_feitos GROUP BY 1')),
            'na_lixeira': db.execute(f'SELECT count(*) FROM drive_feitos WHERE {NA_LIXEIRA}').fetchone()[0],
            'sincroniza': any(no_drive(p) for p in c['origens']), 'destino_no_drive': bool(c['destino']) and no_drive(c['destino'])}


def escolher_teste(P):
    """Até 10 itens de anos variados, fotos antes de vídeos."""
    por = collections.defaultdict(list)
    for x in sorted(P, key=lambda x: (os.path.splitext(x['nome'])[1].lower() in n.VIDEO, x['sha'])):
        por[x['ano']].append(x)
    T = []
    while len(T) < TESTE and por:
        for ano in sorted(por):
            if len(T) < TESTE:
                T.append(por[ano].pop(0))
        por = {a: L for a, L in por.items() if L}
    return T


def copia_confere(x):
    p = n.longo(x['copia'])
    try:
        s = os.stat(p)
        return s.st_size == x['bytes'] and not n.nuvem_ausente(s) and n.sha256(p) == x['sha']
    except OSError:
        return False


CAMPOS = 'id,size,sha256Checksum,trashed,ownedByMe,capabilities/canTrash'


def mandar(d, x):
    """Um item para a Lixeira, só se o Drive e a cópia local ainda forem iguais ao que foi comparado."""
    try:
        if not copia_confere(x):
            return 'a cópia no computador não confere'
        rota = '/' + urllib.parse.quote(x['id'], safe='')
        m = d.chamar('GET', rota, fields=CAMPOS)
        if m.get('trashed'):
            return 'na_lixeira' if x['antes'] in INCERTOS else 'ja_na_lixeira'
        if m.get('id') != x['id'] or int(m.get('size') or -1) != x['bytes'] or m.get('sha256Checksum') != x['sha']:
            return 'o arquivo mudou no Drive'
        if not m.get('ownedByMe') or not m.get('capabilities', {}).get('canTrash'):
            return 'sem permissão no Drive'
    except (ValueError, n.Aviso) as e:
        return str(e)
    try:
        return 'na_lixeira' if d.chamar('PATCH', rota, {'trashed': True}, fields='id,trashed').get('trashed') is True else INCERTOS[1]
    except (ValueError, n.Aviso):
        return INCERTOS[1]


def limpar(db, P, teste, prog):
    d, C, feito = Drive(ESCREVER), collections.Counter(), 0
    with ThreadPoolExecutor(4) as ex:
        for i in range(0, len(P), LOTE):
            prog('Mandando para a Lixeira do Google Drive', feito, len(P))
            lote = P[i:i + LOTE]
            # Registrado antes do pedido: se o programa fechar no meio, o Desfazer ainda sabe o que pode ter ido.
            for R in (['enviando'] * len(lote), None):
                R = R or list(ex.map(lambda x: mandar(d, x), lote))
                with db:
                    db.executemany('INSERT OR REPLACE INTO drive_feitos VALUES(?,?,?,?,?,?,?,?,?,?)', [
                        (x['id'], x['nome'], x['pasta'], x['bytes'], x['sha'], x['copia'], x['link'], int(teste), r, time.strftime('%Y-%m-%d %H:%M:%S')) for x, r in zip(lote, R)])
            C.update(R)
            feito += len(lote)
            ruins = sum(r not in ('na_lixeira', 'ja_na_lixeira') for r in R)
            if ruins > len(lote) / 2 and len(lote) > 1:
                raise n.Aviso(f'Muitos itens falharam de uma vez ({C.most_common(1)[0][0] if ruins == len(lote) else "veja a lista"}). Parei por segurança; o que já foi feito está registrado.')
    prog('Mandando para a Lixeira do Google Drive', len(P), len(P))
    return dict(C)


def testar(db, grupos, prog):
    tabelas(db)
    P = escolher_teste(pendentes(db, grupos))
    if not P:
        raise n.Aviso('Escolha ao menos uma pasta com itens para limpar.')
    return limpar(db, P, True, prog)


def restante(db, grupos, prog):
    """Só depois do teste, e só se as cópias locais do teste continuam no lugar."""
    T = linhas(db, f'SELECT * FROM drive_feitos WHERE teste=1 AND {NA_LIXEIRA}')
    if not T:
        raise n.Aviso('Faça o teste antes.')
    if not all(copia_confere(x) for x in T):
        raise n.Aviso('Uma cópia do teste sumiu ou mudou neste computador. A pasta nova pode estar ligada ao Google Drive. Parei aqui: restaure os itens antes de continuar.')
    return limpar(db, pendentes(db, grupos), False, prog)


def desfazer(db, prog):
    tabelas(db)
    P = [i for i, in db.execute('SELECT id FROM drive_feitos WHERE resultado IN(?,?,?)', ('na_lixeira', *INCERTOS))]
    if not P:
        raise n.Aviso('Não há itens para restaurar.')
    d, C, feito = Drive(ESCREVER), collections.Counter(), 0

    def um(i):
        try:
            return 'restaurado' if d.chamar('PATCH', '/' + urllib.parse.quote(i, safe=''), {'trashed': False}, fields='id,trashed').get('trashed') is False else 'o Google não confirmou'
        except (ValueError, n.Aviso) as e:
            return str(e)
    with ThreadPoolExecutor(4) as ex:
        for k in range(0, len(P), LOTE):
            prog('Restaurando no Google Drive', feito, len(P))
            lote = P[k:k + LOTE]
            R = list(ex.map(um, lote))
            with db:  # quem não voltou continua registrado como na Lixeira, para tentar de novo
                db.executemany("UPDATE drive_feitos SET resultado='restaurado',quando=? WHERE id=?", [(time.strftime('%Y-%m-%d %H:%M:%S'), i) for i, r in zip(lote, R) if r == 'restaurado'])
            C.update(R)
            feito += len(lote)
    prog('Restaurando no Google Drive', len(P), len(P))
    return dict(C)


def exportar(db):
    """Lista completa em CSV, com o motivo de cada item."""
    tabelas(db)
    textos = {'sai': 'pode ir para a Lixeira', 'sem_copia': 'sem copia conferida neste computador', 'sem_prova': 'sem prova suficiente no Takeout',
              'fora': 'nao esta identico no Google Fotos', 'protegido': 'fora de Meu Drive ou sem permissao'}
    base, k = f'google_drive_{time.strftime("%Y-%m-%d_%H%M%S")}', 1
    while (alvo := n.DADOS / f'{base}{f"_{k}" if k > 1 else ""}.csv').exists():
        k += 1
    with open(alvo, 'x', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter=';')
        w.writerow(['Situacao', 'Resultado', 'Pasta_no_Drive', 'Nome', 'Bytes', 'Copia_no_computador', 'Link_no_Google_Fotos'])
        for e, r, *resto in db.execute('''SELECT i.estado,coalesce(f.resultado,''),i.pasta,i.nome,i.bytes,i.copia,i.link FROM drive_itens i LEFT JOIN drive_feitos f ON f.id=i.id
                UNION ALL SELECT 'sai',resultado,pasta,nome,bytes,copia,link FROM drive_feitos WHERE id NOT IN (SELECT id FROM drive_itens) ORDER BY 3,4'''):
            w.writerow([n.seguro(v) for v in (textos.get(e, e), r, *resto)])
    return alvo
