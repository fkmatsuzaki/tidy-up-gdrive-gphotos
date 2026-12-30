"""Assistente do Organizador de Fotos: página local em http://127.0.0.1:8770. Só este computador tem acesso."""
import argparse
import http.cookies
import http.server
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import nucleo as n

AQUI = Path(__file__).resolve().parent
ESCOLHER = '''import sys,tkinter as t
from tkinter import filedialog as f
r=t.Tk();r.withdraw();r.attributes('-topmost',True)
sys.stdout.buffer.write((f.askdirectory(parent=r,title='Escolha a pasta',mustexist=False) or '').encode('utf8'))'''


class Assistente:
    def __init__(self):
        self.db, self.trava = n.banco(), threading.RLock()
        self.config = n.ler_config()
        # Valem só até o programa fechar.
        self.token, self.chave, self.nonce = (secrets.token_urlsafe(24) for _ in range(3))
        self.itens, self.ruins, self.resumo, self.avisos = [], [], None, {}
        self.tarefa, self.thread, self.parar = {'nome': '', 'texto': '', 'feito': 0, 'total': 0, 'erro': '', 'resultado': None}, None, threading.Event()
        self.miniaturas = threading.Semaphore(4)
        if self.db.execute('SELECT 1 FROM arquivos LIMIT 1').fetchone() and self.config['destino']:
            self.planejar()

    def ocupado(self):
        return bool(self.thread and self.thread.is_alive())

    def progresso(self, texto, feito, total):
        self.tarefa.update(texto=texto, feito=feito, total=total)
        if self.parar.is_set():
            raise n.Parar

    def iniciar(self, nome, funcao):
        with self.trava:
            if self.ocupado():
                raise n.Aviso('Já há uma etapa em andamento.')
            self.parar.clear()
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

    def analisar(self):
        self.avisos = n.inventariar(self.db, self.config, self.progresso)
        n.repetidos(self.db, self.progresso)
        n.datar(self.db, self.progresso)
        if self.config['ia']:
            n.classificar(self.db, self.config, self.progresso)
        return {'ok': True}

    def copiar(self):
        r = n.copiar(self.db, self.itens, self.config, self.progresso)
        return {'copia': r, 'lista': str(n.exportar(self.itens, self.ruins))}

    def estado(self):
        return {'config': self.config, 'tarefa': {**self.tarefa, 'ativa': self.ocupado()}, 'resumo': self.resumo, 'avisos': self.avisos,
                'dados': str(n.DADOS)}

    def filtrar(self, q):
        tema, busca, ano = q.get('tema', ''), n.normal(q.get('busca', '')), q.get('ano', '')
        return [(k, i) for k, i in enumerate(self.itens)
                if (not tema or i['tema'] == tema) and (not ano or (i['data'][:4] or 'Sem data') == ano) and (not busca or busca in n.normal(i['origem']))]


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
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
            self.send_header('Content-Security-Policy', "default-src 'none'; img-src 'self'; connect-src 'self'; "
                             f"script-src 'nonce-{A.nonce}'; style-src 'nonce-{A.nonce}'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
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
            if u.path == '/estado':
                return self.enviar(A.estado())
            if u.path == '/programas':
                m = n.modelos_instalados()
                return self.enviar({'ffmpeg': bool(n.FFMPEG and n.FFPROBE), 'ollama': m is not None, 'modelos': m or [],
                                    'temas': {k: v[0] for k, v in n.TEMAS.items()}})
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
                         'copias': len(i['copias']), 'fora': i['fora'], 'feito': i['feito']} for k, i in R[pg * 60:pg * 60 + 60]]})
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
                r = subprocess.run([sys.executable, '-I', '-c', ESCOLHER], capture_output=True, creationflags=n.SEM_JANELA)
                return {'pasta': os.path.normpath(p) if (p := r.stdout.decode('utf8').strip()) else ''}
            if A.ocupado():
                raise n.Aviso('Espere a etapa atual terminar, ou clique em Parar.')
            with A.trava:
                if rota == '/config':
                    A.config = n.validar(x)
                    n.gravar_config(A.config)
                    if A.resumo:
                        A.planejar()
                    return A.estado()
                if rota == '/analisar':
                    n.validar(A.config)
                    return A.iniciar('analise', A.analisar)
                if rota == '/tema':
                    ok = {'acervo', 'fora', ''} | set(n.TEMAS) | {'meu:' + t['nome'] for t in A.config['personalizados']}
                    if x['tema'] not in ok:
                        raise n.Aviso('Tema desconhecido.')
                    L = [A.itens[A.por_id[p]] for p in x['origens']]
                    with A.db:  # '' volta para a sugestão automática
                        for i in L:
                            A.db.executemany('DELETE FROM decisoes WHERE caminho=?', [(p,) for p in i['copias']])
                            if x['tema']:
                                A.db.execute("INSERT INTO decisoes VALUES(?,?,datetime('now','localtime'))", (i['origem'], x['tema']))
                    A.planejar()
                    return A.estado()
                if rota == '/exportar':
                    return {'arquivo': str(n.exportar(A.itens, A.ruins))}
                if rota == '/copiar':
                    if x.get('confirmo') is not True:
                        raise n.Aviso('Marque a confirmação antes de copiar.')
                    if x.get('quantidade') != A.resumo['copiar']:
                        raise n.Aviso('O plano mudou. Confira os números de novo.')
                    return A.iniciar('copia', A.copiar)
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
