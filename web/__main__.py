# -*- coding: utf-8 -*-
"""Inicia o painel web e mostra no terminal os endereços de acesso, como o Streamlit.

    python -m web      (porta 3012, ou PAINEL_PORTA)
"""
import os
import socket
import sys

import uvicorn


def ip_da_rede():
    """IP desta máquina na rede, ou None sem rede. O connect UDP só escolhe a placa: nada é enviado."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(('10.255.255.255', 1))
            ip = s.getsockname()[0]
        except OSError:
            return None
    return None if ip.startswith(('127.', '0.')) else ip


class Servidor(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if not self.started:
            return
        porta = self.config.port   # só chega aqui com a porta já aberta
        ip = ip_da_rede()
        print('\n  Painel T3 no ar. Abra no navegador:\n')
        print(f'  Local URL:   http://localhost:{porta}')
        if ip:
            print(f'  Network URL: http://{ip}:{porta}')
        print('\n  Ctrl+C para parar\n', flush=True)


def main():
    porta = int(os.environ.get('PAINEL_PORTA') or 3012)
    servidor = Servidor(uvicorn.Config('web.main:app', host='0.0.0.0', port=porta, log_level='warning'))
    try:
        servidor.run()
    except KeyboardInterrupt:
        return
    if not servidor.started:
        sys.exit(3)


if __name__ == '__main__':
    main()
