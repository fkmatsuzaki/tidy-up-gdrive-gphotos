"""Testes com arquivos inventados, em uma pasta temporária: python app/testes.py"""
import datetime as dt
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

T = Path(tempfile.mkdtemp(prefix='organizador_teste_'))
os.environ['ORGANIZADOR_DADOS'] = str(T / 'dados')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import nucleo as n  # noqa: E402
import organizador as o  # noqa: E402
from PIL import Image  # noqa: E402


def foto(p, cor, data='', modelo=''):
    p.parent.mkdir(parents=True, exist_ok=True)
    e = Image.Exif()
    if modelo:
        e[272] = modelo
    if data:
        e.get_ifd(0x8769)[36867] = data
    Image.new('RGB', (64, 48), cor).save(p, exif=e)


def pedir(porta, metodo, rota, x=None, **cab):
    c = http.client.HTTPConnection('127.0.0.1', porta, timeout=60)
    c.request(metodo, rota, json.dumps(x) if x is not None else None, cab)
    r = c.getresponse()
    return r.status, r.read()


def main():
    O, D = T / 'origem', T / 'destino'
    foto(O / 'DCIM' / 'IMG_0001.JPG', 'red', '2015:07:31 10:00:00', 'Camera X')
    shutil.copy(O / 'DCIM' / 'IMG_0001.JPG', O / 'IMG_0001 (1).JPG')
    foto(O / 'outra' / 'IMG_0001.JPG', 'blue', '2015:07:02 10:00:00', 'Camera X')  # mesmo nome, outra foto
    foto(O / 'WhatsApp Images' / 'IMG-20180102-WA0001.jpg', 'green')
    foto(O / 'Screenshot_20190304-101112.png', 'white')
    foto(O / 'Viagem à praia' / 'a.jpg', 'pink', '2012:12:31 10:00:00', 'Camera X')
    foto(O / 'Viagem à praia' / 'b.jpg', 'cyan', '2013:01:01 10:00:00', 'Camera X')
    foto(O / 'Viagem à praia' / 'c.jpg', 'gold', '2013:01:02 10:00:00', 'Camera X')
    foto(O / 'obra casa' / 'x.jpg', 'gray', '2020:01:02 10:00:00', 'Camera X')
    foto(O / '2009' / '05' / 'sem.jpg', 'brown')
    foto(O / 'sem pista.jpg', 'black')
    foto(O / 'relogio.jpg', 'navy', '1980:01:01 00:00:00', 'Camera X')
    foto(O / 'tk.jpg', 'olive')
    (O / 'tk.jpg.json').write_text(json.dumps({'photoTakenTime': {'timestamp': '1400000000'}}))
    foto(O / 'ignorada' / 'z.jpg', 'purple')
    (O / 'quebrada.jpg').write_bytes(b'nao e imagem')
    (O / 'texto.txt').write_text('fora')
    video = bool(shutil.which('ffmpeg'))
    if video:
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=red:s=64x48:d=1', '-metadata', 'creation_time=2016-06-01T01:00:00Z', str(O / 'v.mp4')], check=True)
    antes = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in O.rglob('*') if p.is_file()}

    # Regras puras
    assert n.do_nome('PXL_20210304_101112123.jpg') == dt.datetime(2021, 3, 4, 10, 11, 12)
    assert n.do_nome('WhatsApp Image 2020-02-03 at 11.22.33.jpeg') == dt.datetime(2020, 2, 3, 11, 22, 33)
    assert n.do_nome('Screenshot_2019-03-04-10-11-12.png') == dt.datetime(2019, 3, 4, 10, 11, 12)
    assert n.do_nome('IMG_1234.jpg') is None and n.do_nome('20211399.jpg') is None
    assert n.da_pasta('C:\\x\\2009\\05\\a.jpg')[1] == 'mes' and n.da_pasta('C:\\x\\Natal 2010\\a.jpg')[1] == 'ano'
    assert n.limpo('a/b:c?. ') == 'a b c' and n.limpo('con') == '_con'
    for ruim in ({'origens': [str(O)], 'destino': str(O)}, {'origens': [str(O)], 'destino': str(T)}, {'origens': [], 'destino': str(D)},
                 {'origens': [str(O)], 'destino': str(D), 'personalizados': [{'nome': 'Capturas de tela', 'palavras': 'x'}]}):
        try:
            n.validar(ruim)
            raise SystemExit('configuração inválida foi aceita')
        except n.Aviso:
            pass

    s, A = o.criar(0)
    porta = s.server_port
    threading.Thread(target=s.serve_forever, daemon=True).start()
    cab = {'X-Token': A.token, 'Origin': f'http://127.0.0.1:{porta}', 'Cookie': f'organizador_{porta}={A.chave}'}
    so_cookie = {'Cookie': cab['Cookie']}
    post = lambda r, x: (lambda q: (q[0], json.loads(q[1])))(pedir(porta, 'POST', r, x, **cab))
    get = lambda r: json.loads(pedir(porta, 'GET', r, **so_cookie)[1])
    # Segurança: sem o cookie, com outro Host, outra Origin, sem token ou com tamanho inválido, nada responde
    for rota in ('/', '/estado', '/itens', '/imagem?id=0', '/albuns', '/programas', '/?chave=errada'):
        assert pedir(porta, 'GET', rota)[0] == 403, rota
    assert pedir(porta, 'GET', '/estado', **so_cookie, Host='exemplo.com')[0] == 403
    for falta in cab:
        assert pedir(porta, 'POST', '/config', {}, **{k: v for k, v in cab.items() if k != falta})[0] == 403, falta
    assert pedir(porta, 'POST', '/config', {}, **{**cab, 'Origin': 'http://exemplo.com'})[0] == 403
    assert pedir(porta, 'POST', '/config', None, **cab, **{'Content-Length': '-1'})[0] == 400
    c = http.client.HTTPConnection('127.0.0.1', porta)
    c.request('GET', f'/?chave={A.chave}')
    r = c.getresponse()
    assert r.status == 303 and all(x in r.getheader('Set-Cookie') for x in (A.chave, 'HttpOnly', 'SameSite=Strict'))
    c = http.client.HTTPConnection('127.0.0.1', porta)
    c.request('GET', '/', headers=so_cookie)
    r = c.getresponse()
    assert r.status == 200 and "default-src 'none'" in r.getheader('Content-Security-Policy') and b'__' not in r.read()
    try:
        o.criar(porta)
        raise SystemExit('a mesma porta foi aberta duas vezes')
    except OSError:
        pass
    (T / 'eps.jpg').write_bytes(b'%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 10 10\n%%EndComments\nshowpage\n')
    assert n.ler_datas((str(T / 'eps.jpg'), 'foto'))[4] == 'imagem: UnidentifiedImageError'
    (T / 'fundo.jpg.json').write_text('[' * 200000)
    assert n.do_takeout(str(T / 'fundo.jpg')) is None
    if video:
        (T / 'lista.mp4').write_text("ffconcat version 1.0\nfile 'v.mp4'\n")
        shutil.copy(O / 'v.mp4', T / 'v.mp4')
        try:
            n.quadro(str(T / 'lista.mp4'), 64)
            raise SystemExit('uma lista disfarçada de vídeo foi aberta')
        except OSError:
            pass

    def rodar(rota, x=None):
        r = post(rota, x or {})
        assert r[0] == 200, r
        while A.ocupado():
            time.sleep(.05)
        assert not A.tarefa['erro'], A.tarefa
    conf = {'origens': [str(O)], 'ignorar': [str(O / 'ignorada')], 'destino': str(D), 'personalizados': [{'nome': 'Trabalho', 'palavras': 'obra, cliente'}]}
    assert post('/config', conf)[0] == 200
    rodar('/analisar')
    assert [a['nome'] for a in get('/albuns')] == ['Viagem à praia']
    assert post('/config', {**A.config, 'albuns': [str(O / 'Viagem à praia')]})[0] == 200
    onde = lambda: {os.path.relpath(i['origem'], O): os.path.relpath(i['destino'], D) if i['destino'] else '' for i in A.itens}
    P = onde()
    j = os.path.join
    assert P[j('DCIM', 'IMG_0001.JPG')] == j('Acervo', '2015', '07', 'IMG_0001.JPG') and A.resumo['repetidos'] == 1, P
    assert P[j('outra', 'IMG_0001.JPG')].startswith(j('Acervo', '2015', '07', 'IMG_0001__'))
    assert P[j('WhatsApp Images', 'IMG-20180102-WA0001.jpg')] == j('Mensagens', '2018', 'IMG-20180102-WA0001.jpg')
    assert P['Screenshot_20190304-101112.png'].startswith(j('Capturas de tela', '2019'))
    assert P[j('Viagem à praia', 'a.jpg')] == j('Acervo', '2013', 'Viagem à praia', 'a.jpg')  # álbum não se divide na virada do ano
    assert P[j('obra casa', 'x.jpg')] == j('Trabalho', '2020', 'x.jpg')
    assert P[j('2009', '05', 'sem.jpg')] == j('Acervo', '2009', '05', 'sem.jpg')
    assert P['sem pista.jpg'] == j('Sem data', 'sem pista.jpg') and P['relogio.jpg'].startswith('Sem data') and P['quebrada.jpg'].startswith('Sem data')
    assert P['tk.jpg'].startswith(j('Acervo', '2014', '05'))
    assert not any('ignorada' in p for p in P) and (not video or P['v.mp4'].startswith(j('Acervo', '2016')))
    assert not D.exists()  # até aqui, nada foi copiado

    # Decisão da pessoa vence a sugestão e pode ser desfeita
    alvo = str(O / 'Screenshot_20190304-101112.png')
    tela = 'Screenshot_20190304-101112.png'
    for marca in ('pular', 'descartar'):
        assert post('/marcar', {'origens': [alvo], 'marca': marca})[1]['resumo']['estados'][marca] == 1
        assert onde()[tela] == '' and Path(alvo).exists()
    lista = Path(post('/exportar', {'descarte': True})[1]['arquivo']).read_text(encoding='utf-8-sig').splitlines()
    assert len(lista) == 2 and tela in lista[1]
    post('/desfazer', {})
    assert A.resumo['estados']['pular'] == 1
    post('/desfazer', {})
    assert onde()[tela] == P[tela] and post('/desfazer', {})[0] == 400
    # Marcar uma foto como Copiar vence o "não copiar" do tema
    assert post('/config', {**A.config, 'temas': {**A.config['temas'], 'capturas': {'acao': 'fora', 'pasta': 'Capturas de tela'}}})[0] == 200
    assert onde()[tela] == '' and A.resumo['estados']['pular'] == 1
    post('/marcar', {'origens': [alvo], 'marca': 'copiar'})
    assert onde()[tela] == P[tela]
    post('/marcar', {'origens': [alvo], 'marca': ''})
    assert post('/config', {**A.config, 'temas': {**A.config['temas'], 'capturas': {'acao': 'separar', 'pasta': 'Capturas de tela'}}})[0] == 200
    # Uma foto repetida: a marca vale para o grupo inteiro
    rep = str(O / 'DCIM' / 'IMG_0001.JPG')
    assert post('/marcar', {'origens': [rep], 'marca': 'descartar'})[1]['resumo']['arquivos_descartar'] == 2
    post('/marcar', {'origens': [rep], 'marca': ''})
    assert post('/marcar', {'origens': [alvo], 'marca': 'apagar'})[0] == 400
    assert post('/tema', {'origens': [alvo], 'tema': 'inventado'})[0] == 400
    assert pedir(porta, 'GET', '/imagem?id=0', **so_cookie)[0] == 200 and len(get('/itens?busca=praia')['itens']) == 3
    assert Path(post('/exportar', {})[1]['arquivo']).stat().st_size > 500

    # IA: "arte" (que fica junto com as fotos) não tira uma imagem de Mensagens; "meme" tira
    zap = str(O / 'WhatsApp Images' / 'IMG-20180102-WA0001.jpg')
    for tipo, tema in (('arte', 'mensagens'), ('meme_mensagem', 'memes')):
        with A.db:
            A.db.execute('INSERT OR REPLACE INTO ia VALUES(?,?,?,?)', (zap, A.config['modelo'], n.VERSAO_IA, tipo))
        itens, _ = n.planejar(A.db, {**A.config, 'ia': True})
        assert next(i for i in itens if i['origem'] == zap)['tema'] == tema

    # Cópia: exige confirmação, não sobrescreve, confere e retoma
    # Identidade visual: só os arquivos da lista fechada são servidos, e só para quem abriu pelo programa.
    assert pedir(porta, 'GET', '/marca/produtos/tokens.css', **so_cookie)[0] == 200 and pedir(porta, 'GET', '/marca/produtos/tokens.css')[0] == 403
    for ruim in ('/marca/../nucleo.py', '/marca/%2e%2e/nucleo.py', '/marca/produtos/guia.md', '/nucleo.py'):
        assert pedir(porta, 'GET', ruim, **so_cookie)[0] == 404, ruim
    # Ritmo e tempo que falta: 30 itens em 60 s, com 70 por fazer.
    guardado, A.ocupado = (A.tarefa, A.amostras), lambda: True
    A.tarefa, A.amostras = {**A.tarefa, 'feito': 30, 'total': 100}, [(time.monotonic() - 60, 0)]
    m = A.medida()
    assert abs(m['ritmo'] - 0.5) < 0.01 and abs(m['restante'] - 140) < 1, m
    A.tarefa['feito'] = 0
    assert A.medida()['restante'] is None  # sem avanço, não inventa previsão
    del A.ocupado
    A.tarefa, A.amostras = guardado
    q = A.resumo['copiar']
    certa = dict(A.config)
    post('/config', {**certa, 'ignorar': []})
    assert not get('/estado')['atual'] and post('/copiar', {'confirmo': True, 'quantidade': A.resumo['copiar']})[0] == 400  # pastas mudaram: exige nova análise
    post('/config', certa)
    assert get('/estado')['atual'] and A.resumo['copiar'] == q
    assert post('/copiar', {'quantidade': q})[0] == 400 and post('/copiar', {'confirmo': True, 'quantidade': q + 1})[0] == 400 and not D.exists()
    intruso = D / P['sem pista.jpg']
    intruso.parent.mkdir(parents=True)
    intruso.write_bytes(b'arquivo que ja existia')
    parcial = D / (P['tk.jpg'] + '.parcial')  # um arquivo da pessoa com o nome que o programa usava
    parcial.parent.mkdir(parents=True)
    parcial.write_bytes(b'da pessoa')
    rodar('/copiar', {'confirmo': True, 'quantidade': q})
    R = A.tarefa['resultado']['copia']
    assert R['copiado'] == q - 1 and intruso.read_bytes() == b'arquivo que ja existia', R
    assert list(D.rglob('*.parcial')) == [parcial] and parcial.read_bytes() == b'da pessoa'
    for i in A.itens:
        if i['feito']:
            a, b = Path(i['origem']), Path(i['destino'])
            assert a.read_bytes() == b.read_bytes() and abs(a.stat().st_mtime - b.stat().st_mtime) < 2
    assert {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in antes} == antes  # originais intactos

    # Nova análise: só o arquivo novo entra; o já copiado fica onde está mesmo se o plano mudar
    foto(O / 'nova.jpg', 'teal', '2022:01:02 10:00:00', 'Camera X')
    assert post('/config', {**A.config, 'estrutura': 'ano'})[0] == 200
    rodar('/analisar')
    novos = [i for i in A.itens if i['destino'] and not i['feito']]
    assert {os.path.basename(i['origem']) for i in novos} == {'nova.jpg', 'sem pista.jpg'}, novos
    # Original alterado depois da análise não é copiado
    (O / 'nova.jpg').write_bytes(b'mudou')
    assert 'mudou' in n.copiar_um(next(i for i in novos if i['origem'].endswith('nova.jpg')))[0]
    s.shutdown()
    A.db.close()
    print('Todos os testes passaram.')


if __name__ == '__main__':
    try:
        main()
    finally:
        shutil.rmtree(T, ignore_errors=True)
