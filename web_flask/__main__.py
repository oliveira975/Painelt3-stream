# -*- coding: utf-8 -*-
"""Inicia o painel em Flask e mostra os endereços de acesso.

    python -m web_flask      (porta 3016, ou PAINEL_PORTA)
"""
import os
import socket

from painel.rede import ip_da_rede

from .app import criar_app


def _reservar(porta):
    """Abre a porta só para este processo. No Windows, o waitress sozinho deixaria dois painéis na mesma porta, sem avisar."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        s.bind(('0.0.0.0', porta))
    except OSError:
        s.close()
        raise
    return s


def main():
    from waitress import create_server   # servidor WSGI que roda no Windows
    porta = int(os.environ.get('PAINEL_PORTA') or 3016)
    tomada = _reservar(porta)   # porta ocupada: para aqui, com o erro, antes de ligar o coletor
    servidor = create_server(criar_app(), sockets=[tomada], threads=8)
    ip = ip_da_rede()
    print('\n  Painel T3 (Flask) no ar. Abra no navegador:\n')
    print(f'  Local URL:   http://localhost:{porta}')
    if ip:
        print(f'  Network URL: http://{ip}:{porta}')
    print('  Só a Produtividade: /prod em qualquer um desses endereços')
    print('\n  Ctrl+C para parar\n', flush=True)
    try:
        servidor.run()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
