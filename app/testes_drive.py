"""Testes da limpeza do Google Drive com um Google de mentira, neste computador: python app/testes_drive.py"""
import hashlib
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

T = Path(tempfile.mkdtemp(prefix='organizador_drive_'))
os.environ['ORGANIZADOR_DADOS'] = str(T / 'dados')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import drive as g  # noqa: E402
import nucleo as n  # noqa: E402
import organizador as o  # noqa: E402

F, PASTAS, PEDIDOS, REVOGADOS, CONTROLE = {}, {}, [], [], {'escopo': True, 'falhar': set(), 'cair_depois': set()}


class Google(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def responder(self, x, codigo=200):
        b = json.dumps(x).encode()
        self.send_response(codigo)
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def tratar(self):
        u = urllib.parse.urlsplit(self.path)
        q, corpo = dict(urllib.parse.parse_qsl(u.query)), self.rfile.read(int(self.headers.get('Content-Length') or 0))
        PEDIDOS.append((self.command, u.path))
        if u.path == '/token':
            x = dict(urllib.parse.parse_qsl(corpo.decode()))
            assert x['client_id'] == ID and x['client_secret'] == 'segredo'
            if x['grant_type'] == 'refresh_token':
                return self.responder({'access_token': 'a:' + x['refresh_token'], 'expires_in': 3600})
            desafio = g.base64.urlsafe_b64encode(hashlib.sha256(x['code_verifier'].encode()).digest()).rstrip(b'=').decode()
            assert desafio == CONTROLE['desafio']
            return self.responder({'refresh_token': 'r:' + x['code'], 'scope': x['code'] if CONTROLE['escopo'] else 'openid'})
        if u.path == '/revoke':
            REVOGADOS.append(corpo)
            return self.responder({})
        escreve = self.headers['Authorization'] == 'Bearer a:r:' + g.ESCREVER
        assert escreve or self.headers['Authorization'] == 'Bearer a:r:' + g.LER
        if u.path == '/files/root':
            return self.responder({'id': 'raiz'})
        if u.path == '/files':
            L = [{'id': k, 'name': v[0], 'parents': [v[1]]} for k, v in PASTAS.items()] if 'folder' in q['q'] else [x for x in F.values() if not x['trashed']]
            i = int(q.get('pageToken', 0))  # de dois em dois, para testar as páginas
            return self.responder({'files': L[i:i + 2], **({'nextPageToken': str(i + 2)} if i + 2 < len(L) else {})})
        x = F.get(u.path.rsplit('/', 1)[1])
        if not x or x['id'] in CONTROLE['falhar']:
            return self.responder({'error': {'errors': [{'reason': 'notFound'}]}}, 404)
        if self.command == 'PATCH':
            assert escreve and set(json.loads(corpo)) == {'trashed'}  # o programa só pode mexer na Lixeira
            x.update(json.loads(corpo))
            if x['id'] in CONTROLE['cair_depois']:
                return self.responder({'error': {'errors': [{'reason': 'x'}]}}, 400)
        self.responder(x)
    do_GET = do_POST = do_PATCH = tratar


ID = '123-abc.apps.googleusercontent.com'


def navegador(url):
    """Faz o papel da pessoa que clica em Permitir."""
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    assert q['client_id'] == ID and q['code_challenge_method'] == 'S256' and q['redirect_uri'].startswith('http://127.0.0.1:')
    CONTROLE['desafio'] = q['code_challenge']

    def voltar():
        try:
            urllib.request.urlopen(q['redirect_uri'] + '?state=errado&code=x', timeout=10)
            raise SystemExit('uma resposta com state errado foi aceita')
        except urllib.error.HTTPError as e:
            assert e.code == 404
        urllib.request.urlopen(q['redirect_uri'] + '?' + urllib.parse.urlencode({'state': q['state'], 'code': q['scope']}), timeout=10).close()
    threading.Thread(target=voltar, daemon=True).start()


def falha(f, *a, **k):
    try:
        f(*a, **k)
    except n.Aviso as e:
        return str(e)
    raise SystemExit('deveria ter recusado')


def main():
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Google)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{s.server_port}'
    g.API, g.TROCAR, g.REVOGAR, g.webbrowser.open, g.time.sleep = base + '/files', base + '/token', base + '/revoke', navegador, lambda x: None
    g.pastas_sincronizadas = lambda: []
    sem = lambda *a: None

    # Chave: só a do tipo certo, e guardada cifrada
    chave = T / 'chave.json'
    for ruim in ('{}', 'nada', '{"installed":{"client_id":"http://exemplo.com"}}', '{"web":{"client_id":"1-a.apps.googleusercontent.com"}}'):
        chave.write_text(ruim)
        falha(g.guardar_chave, chave)
    assert 'chave' in falha(g.conectar, g.LER, sem)
    chave.write_text(json.dumps({'installed': {'client_id': ID, 'client_secret': 'segredo', 'token_uri': 'http://exemplo.com/roubo'}}))
    g.guardar_chave(chave)
    assert g.ler_cofre() == {'id': ID, 'segredo': 'segredo'} and b'segredo' not in g.COFRE.read_bytes()

    # Cópias já feitas pelo programa
    D, db = T / 'Fotos', n.banco()
    D.mkdir()
    dados = {k: (k * 50).encode() for k in ('igual', 'zipada', 'longa', 'sem_copia', 'so_drive', 'lixeira', 'album', 'sem_ficha', 'computador', 'alheia', 'mudou', 'numero')}
    sha = {k: hashlib.sha256(v).hexdigest() for k, v in dados.items()}
    for k, v in dados.items():
        if k != 'sem_copia':
            (D / f'{k}.jpg').write_bytes(v)
            with db:
                db.execute('INSERT INTO copias VALUES(?,?,?,?,?)', (f'o/{k}', str(D / f'{k}.jpg'), sha[k], 'copiado', ''))

    # Takeout: parte extraída e parte em .zip, com a ficha de uma foto em outro .zip
    K = T / 'baixados'
    ficha = lambda ts=1400000000, **x: json.dumps({'url': 'https://photos.google.com/photo/abc', 'photoTakenTime': {'timestamp': str(ts)}, **x})
    onde = K / 'takeout-001' / 'Takeout' / 'Google Fotos'
    longa = 'uma_foto_com_nome_muito_comprido_do_celular.jpg'
    for pasta, nome, k, f in (('Fotos de 2014', 'a.jpg', 'igual', ('a.jpg.supplemental-metadata.json', ficha())),
                              ('Fotos de 2014', longa, 'longa', ((longa + '.supplemental-metadata')[:46] + '.json', ficha(1500000000))),
                              ('Fotos de 2014', 'n(1).jpg', 'numero', ('n.jpg.supplemental-metadata(1).json', ficha())),
                              ('Fotos de 2014', 'sc.jpg', 'sem_copia', ('sc.jpg.json', ficha())), ('Fotos de 2014', 'c.jpg', 'computador', ('c.jpg.json', ficha())),
                              ('Fotos de 2014', 'al.jpg', 'alheia', ('al.jpg.json', ficha())), ('Fotos de 2014', 'm.jpg', 'mudou', ('m.jpg.json', ficha())),
                              ('Lixeira', 'l.jpg', 'lixeira', ('l.jpg.json', ficha())), ('Festa', 'f.jpg', 'album', ('f.jpg.json', ficha(googlePhotosOrigin={'fromSharedAlbum': {}}))),
                              ('Fotos de 2014', 'x.jpg', 'sem_ficha', ('y.jpg.json', ficha()))):
        (onde / pasta).mkdir(parents=True, exist_ok=True)
        (onde / pasta / nome).write_bytes(dados[k])
        (onde / pasta / f[0]).write_text(f[1])
    with zipfile.ZipFile(K / 'takeout-002.zip', 'w') as z:
        z.writestr('Takeout/Google Fotos/Fotos de 2015/z.jpg', dados['zipada'])
        z.writestr('Takeout/Drive/so_drive.jpg', dados['so_drive'])  # backup do próprio Drive: não prova nada
    with zipfile.ZipFile(K / 'takeout-003.zip', 'w') as z:
        z.writestr('Takeout/Google Fotos/Fotos de 2015/z.jpg.supplemental-metadata.json', ficha(1430000000))
    (K / 'takeout-004.zip').write_bytes(b'quebrado')

    # Drive
    PASTAS.update({'p1': ('Backup', 'raiz'), 'p2': ('2014', 'p1'), 'p3': ('Notebook', 'maquina'), 'p4': ('Projeto', 'raiz')})
    for k in dados:
        F[k] = {'id': k, 'name': k + '.jpg', 'size': str(len(dados[k])), 'sha256Checksum': sha[k], 'parents': ['p3' if k == 'computador' else 'p4' if k == 'longa' else 'p2'],
                'trashed': False, 'ownedByMe': True, 'capabilities': {'canTrash': k != 'alheia'}}

    # Permissão: recusada, só leitura e, depois, limpeza
    CONTROLE['escopo'] = False
    falha(g.conectar, g.LER, sem)
    CONTROLE['escopo'] = True
    g.conectar(g.LER, sem)
    assert list(g.ler_cofre()['acessos']) == [g.LER]
    falha(g.guardar_chave, chave)  # com acesso ativo, não troca a chave
    falha(g.comparar, db, str(D), sem)  # uma pasta comum de fotos não vale como Takeout
    r = g.comparar(db, str(K), sem)
    assert r['zips_ruins'] == ['takeout-004.zip'], r
    E = dict(db.execute('SELECT id,estado FROM drive_itens'))
    assert E == {'igual': 'sai', 'zipada': 'sai', 'longa': 'sai', 'numero': 'sai', 'mudou': 'sai', 'sem_copia': 'sem_copia', 'so_drive': 'sem_prova', 'lixeira': 'fora',
                 'album': 'sem_prova', 'sem_ficha': 'sem_prova', 'computador': 'protegido', 'alheia': 'protegido'}, E
    assert all(m == 'GET' or c in ('/token', '/revoke') for m, c in PEDIDOS)  # comparar não muda nada

    # A tela passa pelas mesmas barreiras do resto do programa
    srv, A = o.criar(0)
    conf = {**n.config_padrao(), 'origens': [str(onde)], 'destino': str(D), 'drive_takeout': str(K)}
    A.config = conf
    porta = srv.server_port
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    cab = {'X-Token': A.token, 'Origin': f'http://127.0.0.1:{porta}', 'Cookie': f'organizador_{porta}={A.chave}'}

    def post(rota, x=None, cab=cab):
        p = urllib.request.Request(f'http://127.0.0.1:{porta}/drive/{rota}', data=json.dumps(x or {}).encode(), headers=cab)
        try:
            with urllib.request.urlopen(p, timeout=30) as r:
                z = r.status, json.load(r)
        except urllib.error.HTTPError as e:
            z = e.code, json.load(e)
        while A.ocupado():
            threading.Event().wait(.02)
        return z
    assert post('testar', {'confirmo': True}, {k: v for k, v in cab.items() if k != 'X-Token'})[0] == 403
    sit = post('pastas', {'pastas': []})[1]
    assert {p['nome']: p['itens'] for p in sit['pastas']} == {'Backup / 2014': 4, 'Projeto': 1} and sit['itens'] == 0 and not sit['escrever'], sit
    assert 'segredo' not in json.dumps(sit) and 'r:' not in json.dumps(sit)
    post('testar', {'confirmo': True})
    assert A.tarefa['erro'] and not any(x['trashed'] for x in F.values())  # nenhuma pasta ligada
    assert post('pastas', {'pastas': ['Backup / 2014']})[1]['itens'] == 4
    post('testar', {'confirmo': True})
    assert 'Conecte' in A.tarefa['erro'] and not any(x['trashed'] for x in F.values())  # só leitura não limpa
    post('conectar', {'escrever': True})
    assert not A.tarefa['erro'] and g.ESCREVER in g.ler_cofre()['acessos'], A.tarefa
    assert post('testar')[0] == 400 and post('restante', {'confirmo': True, 'vi_no_google_fotos': True, 'quantidade': 4})[0] == 200
    assert 'teste antes' in A.tarefa['erro'] and not any(x['trashed'] for x in F.values())

    # Teste com dois itens: o que mudou no Drive depois da comparação fica
    g.TESTE = 2
    assert [x['id'] for x in g.escolher_teste(g.pendentes(db, ['Backup / 2014']))].count('zipada') == 1  # anos variados
    F['mudou']['sha256Checksum'] = '0' * 64
    (D / 'numero.jpg').write_bytes(b'x' * len(dados['numero']))  # mesma quantidade de bytes, outro conteúdo
    escolha = g.escolher_teste
    g.escolher_teste = lambda P: [x for x in P if x['id'] in ('igual', 'zipada')]
    post('testar', {'confirmo': True})
    assert A.tarefa['resultado'] == {'na_lixeira': 2} and {k for k, x in F.items() if x['trashed']} == {'igual', 'zipada'}, A.tarefa
    g.escolher_teste = escolha

    # Restante: exige a conferência da pessoa, a quantidade certa e as cópias do teste no lugar
    certo = {'confirmo': True, 'vi_no_google_fotos': True, 'quantidade': 3}
    assert post('pastas', {'pastas': ['Backup / 2014', 'Projeto']})[1]['itens'] == 3
    for falta in certo:
        assert post('restante', {k: v for k, v in certo.items() if k != falta})[0] == 400, falta
    os.rename(D / 'igual.jpg', D / 'sumiu')
    post('restante', certo)
    assert 'sumiu' in A.tarefa['erro'] and not F['longa']['trashed']
    os.rename(D / 'sumiu', D / 'igual.jpg')
    post('restante', certo)  # dois dos três foram barrados: conclui o lote, avisa e para
    assert F['longa']['trashed'] and not F['mudou']['trashed'] and not F['numero']['trashed'] and 'segurança' in A.tarefa['erro'], A.tarefa
    R = dict(db.execute('SELECT id,resultado FROM drive_feitos'))
    assert R['longa'] == 'na_lixeira' and 'mudou' in R['mudou'] and 'cópia' in R['numero'], R

    # Resposta perdida depois de o Google obedecer: o Desfazer precisa alcançar esse item
    F['mudou']['sha256Checksum'] = sha['mudou']
    CONTROLE['cair_depois'] = {'mudou'}
    g.limpar(db, [x for x in g.pendentes(db, ['Backup / 2014']) if x['id'] == 'mudou'], False, sem)
    assert F['mudou']['trashed'] and db.execute("SELECT resultado FROM drive_feitos WHERE id='mudou'").fetchone()[0] == g.INCERTOS[1]
    CONTROLE['cair_depois'] = set()
    F['numero']['trashed'] = True  # apagado pela própria pessoa: o Desfazer não mexe
    assert post('desfazer')[0] == 400
    CONTROLE['falhar'] = {'zipada'}
    post('desfazer', {'confirmo': True})
    assert {k for k, x in F.items() if x['trashed']} == {'zipada', 'numero'}, A.tarefa
    CONTROLE['falhar'] = set()
    post('desfazer', {'confirmo': True})
    assert {k for k, x in F.items() if x['trashed']} == {'numero'}
    assert all(p[0] in ('GET', 'PATCH') or p[1] in ('/token', '/revoke') for p in PEDIDOS)  # nenhum pedido de exclusão
    assert Path(post('exportar')[1]['arquivo']).read_text(encoding='utf-8-sig').count('\n') == len(dados) + 1

    # Cópia dentro da pasta do Drive não vale
    g.pastas_sincronizadas = lambda: [str(D)]
    assert not g.copias_locais(db, set(sha.values())) and g.no_drive('G:\\Meu Drive\\Fotos\\a.jpg', []) and not g.no_drive('D:\\Fotos\\a.jpg', [])

    # Fim do acesso
    assert post('encerrar')[1] and len(REVOGADOS) == 2 and g.ler_cofre() == {'id': ID, 'segredo': 'segredo'}
    post('encerrar', {'esquecer': True})
    assert not g.COFRE.exists()
    for x in (srv, s):
        x.shutdown()
        x.server_close()
    A.db.close()
    db.close()
    print('Todos os testes do Google Drive passaram.')


if __name__ == '__main__':
    try:
        main()
    finally:
        shutil.rmtree(T, ignore_errors=True)
