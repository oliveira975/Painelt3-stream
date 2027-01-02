# -*- coding: utf-8 -*-
"""Endereço desta máquina na rede, para mostrar no terminal ao iniciar."""
import socket


def ip_da_rede():
    """IP desta máquina na rede, ou None sem rede. O connect UDP só escolhe a placa: nada é enviado."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(('10.255.255.255', 1))
            ip = s.getsockname()[0]
        except OSError:
            return None
    return None if ip.startswith(('127.', '0.')) else ip
