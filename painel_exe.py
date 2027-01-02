# -*- coding: utf-8 -*-
"""Entrada do PainelT3.exe (gerado pelo gerar_exe.bat): o painel em Flask, abrindo o navegador sozinho.

    PainelT3.exe         banco do Manhattan (.env na mesma pasta do .exe)
    PainelT3.exe demo    dados de exemplo, sem banco"""
import os
import sys
import threading
import time
import urllib.request
import webbrowser


def _abrir_navegador(porta):
    """Espera o painel responder e abre o navegador. PAINEL_SEM_NAVEGADOR=1 não abre."""
    for _ in range(240):
        try:
            urllib.request.urlopen(f'http://127.0.0.1:{porta}/static/icone.svg', timeout=2).close()
            webbrowser.open(f'http://localhost:{porta}')
            return
        except OSError:
            time.sleep(0.5)


def main():
    demo = 'demo' in [a.lower() for a in sys.argv[1:]]
    pasta = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__))
    if demo:
        os.environ['PAINEL_DEMO'] = '1'
        os.environ.setdefault('PAINEL_DADOS', os.path.join(pasta, 'dados_demo'))
    elif not os.path.exists(os.path.join(pasta, '.env')):
        raise RuntimeError(f'Falta o arquivo .env em {pasta}\n  Copie o .env.example para .env e preencha os dados do banco, '
                           'ou abra com dados de exemplo: PainelT3.exe demo')
    print('\n  Abrindo o Painel T3...', flush=True)
    from painel import config  # noqa: F401  (lê o .env, que pode ter a PAINEL_PORTA)
    os.environ.setdefault('PAINEL_PORTA', '3017' if demo else '3016')
    if os.environ.get('PAINEL_SEM_NAVEGADOR') != '1':
        threading.Thread(target=_abrir_navegador, args=(os.environ['PAINEL_PORTA'],), daemon=True).start()
    from web_flask.__main__ import main as iniciar
    iniciar()


if __name__ == '__main__':
    for saida in (sys.stdout, sys.stderr):
        saida.reconfigure(errors='replace')
    try:
        main()
    except Exception as e:  # noqa: BLE001
        porta = os.environ.get('PAINEL_PORTA', '')
        print(f'\n  O painel não abriu: {e}')
        if isinstance(e, OSError) and getattr(e, 'winerror', None) in (10013, 10048):
            print(f'  A porta {porta} está ocupada: o painel já está aberto? Para usar outra, ponha PAINEL_PORTA=3020 no .env.')
        try:
            input('\n  Enter para fechar ')   # aberto com dois cliques, a janela não some com o erro
        except EOFError:
            pass
        sys.exit(1)
