"""Assistente do Organizador de Fotos: página local em http://127.0.0.1:8770. Só este computador tem acesso."""
import argparse
import hashlib
import http.cookies
import http.server
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import drive
import nucleo as n

AQUI = Path(__file__).resolve().parent
# Arquivos da identidade visual. A lista é fechada ao abrir: nenhum outro caminho é servido.
TIPOS_MARCA = {'.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.ttf': 'font/ttf'}
MARCA = {'/' + p.relative_to(AQUI).as_posix(): p for p in (AQUI / 'marca').rglob('*') if p.suffix in TIPOS_MARCA}
JANELA = 120  # segundos usados para medir o ritmo
ESCOLHER = '''import sys,tkinter as t
from tkinter import filedialog as f
r=t.Tk();r.withdraw();r.attributes('-topmost',True)
sys.stdout.buffer.write((f.askdirectory(parent=r,title='Escolha a pasta',mustexist=False) or '').encode('utf8'))'''
ESCOLHER_CHAVE = ESCOLHER.replace("askdirectory(parent=r,title='Escolha a pasta',mustexist=False)", "askopenfilename(parent=r,title='Escolha a chave baixada do Google',filetypes=[('Chave do Google','*.json')])")


def janela(codigo):
    r = subprocess.run([sys.executable, '-I', '-c', codigo], capture_output=True, creationflags=n.SEM_JANELA)
    return os.path.normpath(p) if (p := r.stdout.decode('utf8').strip()) else ''


class Assistente:
    def __init__(self):
        self.db, self.trava = n.banco(), threading.RLock()
        self.config = n.ler_config()
        # Valem só até o programa fechar.
        self.token, self.chave, self.nonce = (secrets.token_urlsafe(24) for _ in range(3))
        self.itens, self.ruins, self.resumo, self.avisos = [], [], None, {}
        self.tarefa, self.thread, self.parar = {'nome': '', 'texto': '', 'feito': 0, 'total': 0, 'erro': '', 'resultado': None}, None, threading.Event()
        self.fase, self.amostras = '', []
        self.miniaturas, self.desfazer = threading.Semaphore(4), []
        if self.db.execute('SELECT 1 FROM arquivos LIMIT 1').fetchone() and self.config['destino']:
            self.planejar()

    def ocupado(self):
        return bool(self.thread and self.thread.is_alive())

    def progresso(self, texto, feito, total):
        self.tarefa.update(texto=texto, feito=feito, total=total)
        agora, fase = time.monotonic(), texto.split(':')[0]
        if fase != self.fase:
            self.fase, self.amostras = fase, [(agora, feito)]
        elif feito != self.amostras[-1][1] and agora - self.amostras[-1][0] >= 0.5:
            L = self.amostras + [(agora, feito)]
            while len(L) > 2 and L[1][0] < agora - JANELA:
                L.pop(0)
            self.amostras = L  # troca a lista inteira: a página pode estar lendo a anterior
        if self.parar.is_set():
            raise n.Parar

    def medida(self):
        """Ritmo recente (por segundo) e segundos que faltam na fase atual. Vazio enquanto não há medida confiável."""
        L, t = self.amostras, self.tarefa
        if not self.ocupado() or not L or not t['total']:
            return {'ritmo': None, 'restante': None}
        tempo, andou = time.monotonic() - L[0][0], t['feito'] - L[0][1]
        if tempo < 5 or andou <= 0:
            return {'ritmo': None, 'restante': None}
        return {'ritmo': andou / tempo, 'restante': (t['total'] - t['feito']) * tempo / andou}

    def iniciar(self, nome, funcao):
        with self.trava:
            if self.ocupado():
                raise n.Aviso('Já há uma etapa em andamento.')
            self.parar.clear()
            self.fase, self.amostras = '', []
            self.tarefa = {'nome': nome, 'texto': 'Começando', 'feito': 0, 'total': 0, 'erro': '', 'resultado': None}

            def rodar():
                try:
                    self.tarefa['resultado'] = funcao()
                except n.Parar:
                    self.tarefa['erro'] = 'Interrompido. O que já foi feito está salvo; é só começar de novo para continuar.'
                except n.Aviso as e:
                    self.tarefa['erro'] = str(e)
                except Exception as e:
                    self.tarefa['erro'] = f'Erro inesperado: {type(e).__name__}: {e}'
                finally:
                    try:
                        self.planejar()
                    except n.Aviso as e:
                        self.tarefa['erro'] = self.tarefa['erro'] or str(e)
            self.thread = threading.Thread(target=rodar, daemon=True)
            self.thread.start()

    def planejar(self):
        with self.trava:
            self.itens, self.ruins = n.planejar(self.db, self.config)
            self.resumo = n.resumo(self.itens, self.ruins, self.config)
            self.por_id = {i['origem']: k for k, i in enumerate(self.itens)}

    def mudar(self, origens, tabela, coluna, valor):
        """Grava a escolha da pessoa para cada foto e guarda o valor anterior, para o Desfazer. Valor vazio volta ao automático."""
        P = [p for o in origens for p in self.itens[self.por_id[o]]['copias']]
        antes = [r for p in P for r in self.db.execute(f'SELECT * FROM {tabela} WHERE caminho=?', (p,))]
        with self.db:
            self.db.executemany(f'DELETE FROM {tabela} WHERE caminho=?', [(p,) for p in P])
            if valor:
                self.db.executemany(f"INSERT INTO {tabela}(caminho,{coluna},quando) VALUES(?,?,datetime('now','localtime'))", [(o, valor) for o in origens])
        self.desfazer = self.desfazer[-49:] + [(tabela, P, antes)]
        self.planejar()

    def voltar(self):
        if not self.desfazer:
            raise n.Aviso('Não há o que desfazer.')
        tabela, P, antes = self.desfazer.pop()
        with self.db:
            self.db.executemany(f'DELETE FROM {tabela} WHERE caminho=?', [(p,) for p in P])
            self.db.executemany(f'INSERT INTO {tabela} VALUES(?,?,?)', antes)
        self.planejar()

    def assinatura(self):
        """O que, se mudar, exige nova análise."""
        return json.dumps([self.config[k] for k in ('origens', 'ignorar', 'ia', 'modelo')])

    def analisar(self):
        self.avisos = n.inventariar(self.db, self.config, self.progresso)
        n.repetidos(self.db, self.progresso)
        n.datar(self.db, self.progresso)
        if self.config['ia']:
            n.classificar(self.db, self.config, self.progresso)
        self.config['analisado'] = self.assinatura()
        n.gravar_config(self.config)
        return {'ok': True}

    def copiar(self):
        r = n.copiar(self.db, self.itens, self.config, self.progresso)
        return {'copia': r, 'lista': str(n.exportar(self.itens, self.ruins))}

    def estado(self):
        return {'config': self.config, 'tarefa': {**self.tarefa, **self.medida(), 'ativa': self.ocupado()}, 'resumo': self.resumo, 'avisos': self.avisos,
                'dados': str(n.DADOS), 'desfazer': len(self.desfazer),
                'atual': self.config.get('analisado') == self.assinatura()}

    def estado_drive(self):
        return drive.situacao(self.db, self.config)

    def filtrar(self, q):
        tema, busca, ano, estado = q.get('tema', ''), n.normal(q.get('busca', '')), q.get('ano', ''), q.get('estado', '')
        return [(k, i) for k, i in enumerate(self.itens)
                if (not tema or i['tema'] == tema) and (not estado or i['estado'] == estado) and (not ano or (i['data'][:4] or 'Sem data') == ano) and (not busca or busca in n.normal(i['origem']))]


def igual(a, b):
    return secrets.compare_digest(a.encode(), b.encode())


class Servidor(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def server_bind(self):
        # No Windows, sem isto outro programa poderia abrir a mesma porta e se passar pelo organizador.
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def criar(porta):
    """Três barreiras: só aceita o endereço local (Host), só quem abriu pelo programa (cookie) e, para agir, só a própria página (Origin e X-Token)."""

    class Pagina(http.server.BaseHTTPRequestHandler):
        timeout = 60

        def log_message(self, *a):
            pass

        def enviar(self, corpo, tipo='application/json; charset=utf-8', codigo=200):
            if not isinstance(corpo, bytes):
                corpo = json.dumps(corpo, ensure_ascii=False).encode()
            self.send_response(codigo)
            self.send_header('Content-Type', tipo)
            self.send_header('Content-Length', str(len(corpo)))
            # A miniatura traz no endereço uma marca do arquivo (v): se ele mudar, o endereço muda.
            self.send_header('Cache-Control', 'private, max-age=3600' if tipo in ('image/jpeg', 'font/ttf') else 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
            self.send_header('Content-Security-Policy', "default-src 'none'; img-src 'self'; connect-src 'self'; font-src 'self'; "
                             f"script-src 'nonce-{A.nonce}'; style-src 'self' 'nonce-{A.nonce}'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(corpo)

        def local(self):
            return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

        def conhecido(self):
            try:
                c = http.cookies.SimpleCookie(self.headers.get('Cookie', '')).get(f'organizador_{self.server.server_port}')
            except http.cookies.CookieError:
                return False
            return bool(c) and igual(c.value, A.chave)

        def do_GET(self):
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if not self.local():
                return self.enviar({'erro': 'Acesso negado.'}, codigo=403)
            if u.path == '/' and igual(q.get('chave', ''), A.chave):  # troca o endereço de abertura por um cookie e tira a chave da barra
                self.send_response(303)
                self.send_header('Set-Cookie', f'organizador_{self.server.server_port}={A.chave}; HttpOnly; SameSite=Strict; Path=/')
                self.send_header('Location', '/')
                self.send_header('Referrer-Policy', 'no-referrer')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            if not self.conhecido():
                return self.enviar('Acesso negado. Abra o organizador pelo arquivo 2_Organizar.'.encode(), 'text/plain; charset=utf-8', 403)
            if u.path == '/':
                return self.enviar((AQUI / 'pagina.html').read_text(encoding='utf8').replace('__TOKEN__', A.token).replace('__NONCE__', A.nonce).encode(), 'text/html; charset=utf-8')
            if u.path in MARCA:
                return self.enviar(MARCA[u.path].read_bytes(), TIPOS_MARCA[MARCA[u.path].suffix])
            if u.path == '/estado':
                return self.enviar(A.estado())
            if u.path == '/programas':
                m = n.modelos_instalados()
                return self.enviar({'ffmpeg': bool(n.FFMPEG and n.FFPROBE), 'ollama': m is not None, 'modelos': m or [],
                                    'temas': {k: v[0] for k, v in n.TEMAS.items()}})
            if u.path == '/drive':
                with A.trava:
                    return self.enviar(A.estado_drive())
            if u.path == '/albuns':
                with A.trava:
                    return self.enviar(n.pastas_album(n.grupos(A.db)[0], A.config)[:500])
            if u.path == '/itens':
                try:
                    pg = max(0, int(q.get('pg', 0)))
                except ValueError:
                    pg = 0
                with A.trava:
                    R = A.filtrar(q)
                    raiz = A.config['destino']
                    return self.enviar({'total': len(R), 'itens': [
                        {'id': k, 'origem': i['origem'], 'destino': os.path.relpath(i['destino'], raiz) if i['destino'] and n.dentro(i['destino'], raiz) else i['destino'],
                         'tema': i['tema'], 'por': i['por'], 'data': i['data'], 'precisao': i['precisao'], 'fonte': i['fonte'], 'tipo': i['tipo'],
                         'copias': len(i['copias']), 'estado': i['estado'], 'marcado': i['marcado'], 'feito': i['feito'],
                         'v': hashlib.sha256(f"{i['origem']}|{i['mtime']}".encode()).hexdigest()[:12]} for k, i in R[pg * 60:pg * 60 + 60]]})
            if u.path == '/imagem':
                try:
                    i = A.itens[int(q['id'])]
                    lado = 1600 if q.get('grande') else 320
                    with A.miniaturas:
                        return self.enviar(n.quadro(i['origem'], lado) if i['tipo'] == 'video' else n.imagem(i['origem'], lado), 'image/jpeg')
                except Exception:
                    return self.enviar({'erro': 'Sem miniatura.'}, codigo=404)
            self.enviar({'erro': 'Não encontrado.'}, codigo=404)

        def do_POST(self):
            if not self.local() or not self.conhecido() or self.headers.get('Origin') != f'http://127.0.0.1:{self.server.server_port}' \
                    or not igual(self.headers.get('X-Token', ''), A.token):
                return self.enviar({'erro': 'Acesso negado. Recarregue a página.'}, codigo=403)
            try:
                tam = int(self.headers.get('Content-Length') or 0)
                if not 0 <= tam <= 5_000_000:
                    raise n.Aviso('Pedido grande demais.')
                x = json.loads(self.rfile.read(tam) or b'{}')
                self.enviar(self.acao(urlparse(self.path).path, x) or {})
            except n.Aviso as e:
                self.enviar({'erro': str(e)}, codigo=400)
            except (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError):
                self.enviar({'erro': 'Pedido inválido.'}, codigo=400)

        def acao(self, rota, x):
            if rota == '/parar':
                A.parar.set()
                return
            if rota == '/escolher':
                return {'pasta': janela(ESCOLHER)}
            if A.ocupado():
                raise n.Aviso('Espere a etapa atual terminar, ou clique em Parar.')
            chave = janela(ESCOLHER_CHAVE) if rota == '/drive/chave' else ''
            with A.trava:
                if chave:
                    drive.guardar_chave(chave)
                if rota == '/config':
                    A.config = {**n.validar(x), **{k: A.config.get(k) for k in ('analisado', 'drive_takeout', 'drive_pastas')}}
                    n.gravar_config(A.config)
                    if A.resumo:
                        A.planejar()
                    return A.estado()
                if rota == '/analisar':
                    n.validar(A.config)
                    return A.iniciar('analise', A.analisar)
                if rota == '/marcar':
                    if x['marca'] not in ('copiar', 'pular', 'descartar', ''):
                        raise n.Aviso('Marca desconhecida.')
                    A.mudar(x['origens'], 'marcas', 'marca', x['marca'])
                    return A.estado()
                if rota == '/tema':
                    if x['tema'] not in {'acervo', ''} | set(n.TEMAS) | {'meu:' + t['nome'] for t in A.config['personalizados']}:
                        raise n.Aviso('Tema desconhecido.')
                    A.mudar(x['origens'], 'decisoes', 'tema', x['tema'])
                    return A.estado()
                if rota == '/desfazer':
                    A.voltar()
                    return A.estado()
                if rota == '/exportar':
                    return {'arquivo': str(n.exportar(A.itens, A.ruins, x.get('descarte') is True))}
                if rota == '/copiar':
                    if A.config.get('analisado') != A.assinatura():
                        raise n.Aviso('As pastas ou opções mudaram. Faça a análise de novo antes de copiar.')
                    if x.get('confirmo') is not True:
                        raise n.Aviso('Marque a confirmação antes de copiar.')
                    if x.get('quantidade') != A.resumo['copiar']:
                        raise n.Aviso('O plano mudou. Confira os números de novo.')
                    return A.iniciar('copia', A.copiar)
                if rota.startswith('/drive/'):
                    return self.drive(rota[7:], x)
                if rota == '/abrir':
                    p = str(n.DADOS) if x['qual'] == 'dados' else A.config['destino']
                    if not os.path.isdir(p):
                        raise n.Aviso('Essa pasta ainda não existe.')
                    os.startfile(p)
                    return
                if rota == '/encerrar':
                    threading.Timer(0.5, self.server.shutdown).start()
                    return
            raise n.Aviso('Ação desconhecida.')

        def drive(self, acao, x):
            """Limpeza do Google Drive. Conectar, comparar, testar e limpar são pedidos separados, cada um com o seu clique."""
            if acao == 'chave':
                return A.estado_drive()  # a chave já foi guardada, antes da trava
            if acao == 'conectar':
                escopo = drive.ESCREVER if x.get('escrever') is True else drive.LER
                return A.iniciar('drive_conectar', lambda: drive.conectar(escopo, A.progresso))
            if acao == 'takeout':
                A.config['drive_takeout'] = str(x['pasta'])
                n.gravar_config(A.config)
                return A.estado_drive()
            if acao == 'comparar':
                return A.iniciar('drive_comparar', lambda: drive.comparar(A.db, A.config.get('drive_takeout') or '', A.progresso))
            if acao == 'pastas':
                A.config['drive_pastas'] = [str(p) for p in x['pastas']]
                n.gravar_config(A.config)
                return A.estado_drive()
            pastas = list(A.config.get('drive_pastas') or [])
            if acao in ('testar', 'restante'):
                if x.get('confirmo') is not True:
                    raise n.Aviso('Falta a sua confirmação.')
                if acao == 'testar':
                    return A.iniciar('drive_testar', lambda: drive.testar(A.db, pastas, A.progresso))
                if x.get('vi_no_google_fotos') is not True:
                    raise n.Aviso('Confira antes se as fotos do teste continuam no Google Fotos.')
                if not x.get('quantidade') or x['quantidade'] != len(drive.pendentes(A.db, pastas)):
                    raise n.Aviso('A lista mudou. Confira os números de novo.')
                return A.iniciar('drive_restante', lambda: drive.restante(A.db, pastas, A.progresso))
            if acao == 'desfazer':
                if x.get('confirmo') is not True:
                    raise n.Aviso('Falta a sua confirmação.')
                return A.iniciar('drive_desfazer', lambda: drive.desfazer(A.db, A.progresso))
            if acao == 'encerrar':
                drive.encerrar(x.get('esquecer') is True)
                return A.estado_drive()
            if acao == 'exportar':
                return {'arquivo': str(drive.exportar(A.db))}
            raise n.Aviso('Ação desconhecida.')
    s = Servidor(('127.0.0.1', porta), Pagina)  # antes de abrir os dados: se a porta estiver ocupada, para aqui
    A = Assistente()
    return s, A


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--porta', type=int, default=8770)
    ap.add_argument('--sem-navegador', action='store_true')
    a = ap.parse_args()
    sessao = n.DADOS / 'sessao.txt'  # endereço de abertura, para o caso de abrir o programa duas vezes
    try:
        s, A = criar(a.porta)
    except OSError:
        print(f'O organizador já está aberto, ou outro programa usa a porta {a.porta}.')
        if not a.sem_navegador and sessao.is_file():
            webbrowser.open(sessao.read_text(encoding='utf8'))
        return
    url = f'http://127.0.0.1:{a.porta}/?chave={A.chave}'
    sessao.write_text(url, encoding='utf8')
    print(f'Organizador de Fotos aberto no navegador. Se a página não aparecer, copie este endereço:\n{url}\n'
          'Ele vale só para você e só até fechar. Deixe esta janela aberta enquanto usa.', flush=True)
    if not a.sem_navegador:
        webbrowser.open(url)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        sessao.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
