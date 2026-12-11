"""Teste no navegador de verdade (opcional) + geração dos prints.

O pytest testa o servidor, mas não roda o JavaScript. Este script abre o sistema no Chromium, usa o
sistema como uma pessoa usaria, confere a busca de CEP e salva os prints em docs/prints_etapa3/.

Como rodar (precisa do Playwright):
    pip install playwright
    playwright install chromium
    python tests/navegador.py                       -> testa o sistema rodando no seu PC
    python tests/navegador.py https://SEU-SITE      -> testa o sistema hospedado (usa o ViaCEP de verdade)

Rodando no PC, a resposta do ViaCEP é simulada para o teste não depender da internet.
Atenção: no site hospedado o teste cria um produto, uma avaliação e um pedido de verdade.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRINTS = os.path.join(RAIZ, "docs", "prints_etapa3")
SITE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:5000"
LOCAL = len(sys.argv) <= 1

VIACEP_FALSO = {"cep": "01310-100", "logradouro": "Avenida Paulista", "complemento": "de 612 a 1510 - lado par",
                "bairro": "Bela Vista", "localidade": "São Paulo", "uf": "SP"}
problemas = []


def conferir(condicao, mensagem):
    print(("  ok  " if condicao else "  ERRO ") + mensagem)
    if not condicao:
        problemas.append(mensagem)


def subir_servidor():
    ambiente = dict(os.environ, CONFIA_DB=os.path.join(tempfile.mkdtemp(), "prints.db"))
    servidor = subprocess.Popen([sys.executable, "app.py"], cwd=RAIZ, env=ambiente,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try:
            urllib.request.urlopen(SITE + "/", timeout=1)
            return servidor
        except Exception:
            time.sleep(0.2)
    servidor.kill()
    raise SystemExit("o servidor não subiu")


def nova_pagina(navegador, erros):
    contexto = navegador.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="pt-BR")
    pagina = contexto.new_page()
    pagina.set_default_timeout(15000)
    if LOCAL:
        pagina.route("**/fonts.googleapis.com/**", lambda r: r.abort())  # fontes externas não importam no PC
    pagina.on("pageerror", lambda e: erros.append(str(e)))

    def console(mensagem):
        endereco = mensagem.location.get("url") or ""
        # 404/403 de propósito (página inexistente, acesso negado) e a fonte Heavitas (fora do repositório
        # por causa da licença) são esperados
        propositais = "/pagina-inexistente" in endereco or "Heavitas.ttf" in endereco or "status of 403" in mensagem.text
        if mensagem.type == "error" and "ERR_FAILED" not in mensagem.text and not propositais:
            erros.append(mensagem.text + " [" + endereco + "]")

    pagina.on("console", console)
    return pagina


def print_da_tela(pagina, nome):
    os.makedirs(PRINTS, exist_ok=True)
    pagina.wait_for_load_state("load")
    for tentativa in range(3):  # o Chromium às vezes falha se a página acabou de trocar de tela
        try:
            pagina.screenshot(path=os.path.join(PRINTS, nome + ".png"))
            return
        except Exception:
            if tentativa == 2:
                raise
            time.sleep(0.5)


def entrar(pagina, email, senha):
    pagina.goto(SITE + "/login")
    pagina.fill("#email", email)
    pagina.fill("#senha", senha)
    pagina.click("form button.botao")


def rolar_ate(pagina, seletor):
    pagina.evaluate("s => document.querySelector(s).scrollIntoView({block: 'start'})", seletor)


def main():
    servidor = subir_servidor() if LOCAL else None
    erros_js = []
    try:
        with sync_playwright() as p:
            navegador = p.chromium.launch()

            # ---------- cliente ----------
            pagina = nova_pagina(navegador, erros_js)
            pagina.goto(SITE + "/")
            print("Tela inicial")
            conferir(pagina.locator(".banner").count() == 1, "banner da oferta aparece")
            print_da_tela(pagina, "01-inicio")

            pagina.goto(SITE + "/produtos?ordem=menor")
            conferir(pagina.locator(".card-lista").count() >= 5, "lista de produtos aparece")
            print_da_tela(pagina, "02-listagem")

            pagina.goto(SITE + "/produto/1")
            print("Galeria do produto")
            conferir(pagina.locator(".miniaturas button").count() == 2, "duas miniaturas na MSI RTX 2080")
            primeira = pagina.get_attribute("#foto-principal", "src")
            pagina.click(".miniaturas button:nth-child(2)")
            conferir(pagina.get_attribute("#foto-principal", "src") != primeira, "tocar na miniatura troca a foto grande")
            print_da_tela(pagina, "03-produto-galeria")

            print("Favoritar sem estar logado")
            pagina.click("text=Salvar nos favoritos")
            conferir("/login" in pagina.url, "manda para o login")
            print_da_tela(pagina, "04-login")

            entrar(pagina, "professor@confia.com", "professor123")
            conferir(pagina.url.endswith("/conta"), "login de avaliação funciona")

            pagina.goto(SITE + "/produto/1")
            if pagina.locator("button:has-text('Nos favoritos (tirar)')").count() == 0:
                pagina.click("text=Salvar nos favoritos")
            conferir(pagina.locator("button:has-text('Nos favoritos (tirar)')").count() == 1, "produto fica favoritado")
            pagina.goto(SITE + "/favoritos")
            conferir(pagina.locator(".card-lista").count() >= 1, "tela de favoritos lista o produto")
            print_da_tela(pagina, "05-favoritos")

            print("Avaliação")
            pagina.goto(SITE + "/produto/1")
            pagina.select_option("#nota", "5")
            pagina.fill("#comentario", "Chegou rápido e roda tudo no ultra.")
            pagina.click("text=Salvar avaliação")
            conferir(pagina.locator(".avaliacao").count() >= 1, "avaliação aparece na página")
            rolar_ate(pagina, "#avaliacoes")
            print_da_tela(pagina, "06-avaliacao")

            print("Carrinho, CEP e pedido")
            pagina.goto(SITE + "/produto/1")
            pagina.click("text=Comprar")
            conferir(pagina.url.endswith("/carrinho"), "Comprar leva ao carrinho")

            if LOCAL:
                pagina.route("https://viacep.com.br/**", lambda r: r.fulfill(
                    status=200, content_type="application/json", body=json.dumps(VIACEP_FALSO)))
            pagina.fill("#cep", "01310100")
            pagina.wait_for_function("document.getElementById('logradouro').value !== ''")
            conferir("Paulista" in pagina.input_value("#logradouro"), "CEP preenche a rua")
            conferir(pagina.input_value("#cidade") == "São Paulo" and pagina.input_value("#uf") == "SP", "CEP preenche cidade e UF")
            pagina.fill("#numero", "1000")
            print_da_tela(pagina, "07-carrinho-cep")

            if LOCAL:
                print("Falhas do ViaCEP")
                pagina.unroute("https://viacep.com.br/**")
                pagina.route("https://viacep.com.br/**", lambda r: r.fulfill(
                    status=200, content_type="application/json", body='{"erro": true}'))
                pagina.fill("#cep", "99999999")
                pagina.wait_for_selector("#aviso-cep:has-text('não encontrado')")
                conferir(True, "CEP que não existe mostra aviso")
                pagina.unroute("https://viacep.com.br/**")
                pagina.route("https://viacep.com.br/**", lambda r: r.abort())
                pagina.fill("#cep", "12345678")
                pagina.wait_for_selector("#aviso-cep:has-text('Preencha à mão')")
                conferir(True, "ViaCEP fora do ar mostra aviso e deixa preencher à mão")
                pagina.fill("#cep", "01310100")  # volta ao CEP certo; os campos já estavam preenchidos

            pagina.click("text=Finalizar compra")
            pagina.wait_for_url("**/pedido/**")
            conferir(pagina.locator("text=Pedido confirmado!").count() == 1, "pedido confirmado")
            conferir(pagina.locator("text=, 1000").count() >= 1, "endereço aparece no pedido")
            print_da_tela(pagina, "08-pedido")

            pagina.goto(SITE + "/conta")
            print_da_tela(pagina, "09-conta")
            pagina.goto(SITE + "/produto/1")
            rolar_ate(pagina, "#avaliacoes")
            conferir(pagina.locator("text=Compra verificada").count() >= 1, "selo de compra verificada depois da compra")
            print_da_tela(pagina, "10-compra-verificada")
            pagina.goto(SITE + "/pagina-inexistente")
            print_da_tela(pagina, "11-erro-404")

            # ---------- administrador ----------
            print("Administrador")
            admin = nova_pagina(navegador, erros_js)
            entrar(admin, "admin@confia.com", "admin123")
            admin.goto(SITE + "/produtos/novo")
            admin.fill("#nome", "Mouse Gamer Logitech G203 8000 DPI")
            admin.fill("#marca", "Logitech")
            admin.select_option("#categoria", "Mouses")
            admin.fill("#preco", "129,90")
            admin.fill("#preco_antigo", "159,90")
            admin.fill("#descricao", "Mouse com 6 botões e iluminação RGB.")
            admin.set_input_files("#imagens", os.path.join(RAIZ, "static", "img", "keyboard.jpg"))
            print_da_tela(admin, "12-admin-novo-produto")
            admin.click("text=Salvar produto")
            conferir(admin.locator("text=Produto cadastrado!").count() == 1, "admin cadastra produto com foto")
            conferir(admin.locator("text=Editar produto").count() == 1, "botões de administrador aparecem")
            print_da_tela(admin, "13-admin-produto")
            admin.goto(SITE + "/produtos?categoria=Mouses")
            conferir(admin.locator(".card-lista").count() >= 1, "produto novo aparece na consulta")

            cliente = nova_pagina(navegador, erros_js)
            entrar(cliente, "professor@confia.com", "professor123")
            resposta = cliente.goto(SITE + "/produtos/novo")
            conferir(resposta.status == 403, "cliente comum não acessa o cadastro de produto")
            navegador.close()
    finally:
        if servidor:
            servidor.kill()

    conferir(not erros_js, "nenhum erro de JavaScript no console" + ("" if not erros_js else ": " + "; ".join(erros_js[:3])))
    print("\n" + ("TUDO CERTO" if not problemas else str(len(problemas)) + " problema(s)"))
    sys.exit(1 if problemas else 0)


main()
