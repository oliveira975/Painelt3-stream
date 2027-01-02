# -*- coding: utf-8 -*-
"""Inicia o painel em Flask e mostra os endereços de acesso.

    python -m web_flask      (porta 3016, ou PAINEL_PORTA)
"""
import os

from painel.rede import ip_da_rede

from .app import criar_app


def main():
    from waitress import create_server   # servidor WSGI que roda no Windows
    porta = int(os.environ.get('PAINEL_PORTA') or 3016)
    servidor = create_server(criar_app(), host='0.0.0.0', port=porta, threads=8)   # porta ocupada: para aqui, com o erro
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
