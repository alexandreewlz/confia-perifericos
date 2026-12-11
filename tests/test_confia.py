# Testes automáticos do Confia Periféricos. Para rodar: pytest
import io
import os
import sqlite3

import pytest

import banco

# um PNG de 1x1 pixel de verdade, para testar o envio de foto
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f0005"
    "0001ff5aa9b40000000049454e44ae426082")

ENDERECO = {"cep": "01310-100", "logradouro": "Avenida Paulista", "numero": "1000", "complemento": "",
            "bairro": "Bela Vista", "cidade": "São Paulo", "uf": "SP", "frete": "economica", "pagamento": "pix"}


# ---------- funções de apoio ----------

def consulta(sistema, sql, valores=()):
    conexao = sistema.conectar()
    linhas = conexao.execute(sql, valores).fetchall()
    conexao.close()
    return linhas


def entrar(cliente, email="professor@confia.com", senha="professor123"):
    return cliente.post("/login", data={"email": email, "senha": senha})


def entrar_admin(cliente):
    return entrar(cliente, "admin@confia.com", "admin123")


def comprar(cliente, produto_id=7, garantia="0", **mudancas):
    cliente.post("/carrinho/adicionar/" + str(produto_id), data={"garantia": garantia})
    dados = dict(ENDERECO)
    dados.update(mudancas)
    return cliente.post("/finalizar", data=dados)


def pagina(resposta):
    return resposta.get_data(as_text=True)


def so_os_produtos(resposta):
    # o filtro da página lista todas as marcas, então olhamos só depois do "N resultado(s)"
    return pagina(resposta).split("resultado(s)")[1]


# ---------- consulta de produtos ----------

def test_paginas_principais_abrem(cliente):
    for rota in ["/", "/produtos", "/produto/1", "/login", "/cadastro", "/favoritos", "/carrinho"]:
        assert cliente.get(rota).status_code == 200, rota


def test_pagina_inexistente_mostra_erro_amigavel(cliente):
    resposta = cliente.get("/nao-existe")
    assert resposta.status_code == 404
    assert "Erro 404" in pagina(resposta)


def test_produto_inexistente_da_404(cliente):
    assert cliente.get("/produto/999").status_code == 404


def test_busca_por_nome(cliente):
    texto = so_os_produtos(cliente.get("/produtos?busca=Ryzen"))
    assert "Ryzen" in texto and "Sapphire" not in texto


def test_filtro_por_categoria_e_marca(cliente):
    texto = so_os_produtos(cliente.get("/produtos?categoria=Teclados"))
    assert "Teclado Gamer" in texto and "Ryzen" not in texto
    texto = so_os_produtos(cliente.get("/produtos?marca=Sapphire"))
    assert "Sapphire" in texto and "MSI" not in texto


def test_ordenar_por_menor_preco(cliente):
    texto = so_os_produtos(cliente.get("/produtos?ordem=menor"))
    assert texto.index("Sapphire") < texto.index("Ryzen") < texto.index("RTX 2080 Ti")


def test_filtro_compativel_usa_a_fonte_da_conta(cliente):
    cliente.post("/cadastro", data={"nome": "Ana", "email": "ana@teste.com", "senha": "123456", "fonte": "400"})
    texto = so_os_produtos(cliente.get("/produtos?compativel=1"))
    assert "Sapphire" in texto          # pede 400W
    assert "RX 6800 XT" not in texto    # pede 750W


def test_aviso_de_compatibilidade_na_pagina_do_produto(cliente):
    assert "pode não funcionar" in pagina(cliente.get("/produto/3"))   # 750W contra os 650W padrão
    assert "Compatível com seu PC" in pagina(cliente.get("/produto/1"))


def test_galeria_mostra_as_duas_fotos_da_msi(cliente):
    texto = pagina(cliente.get("/produto/1"))
    assert 'class="miniaturas"' in texto and "gpu-msi-3.jpg" in texto and "gpu-msi-1.jpg" in texto
    assert 'class="miniaturas"' not in pagina(cliente.get("/produto/7"))  # só uma foto: sem miniaturas


# ---------- cadastro, login e conta ----------

def test_cadastro_recusa_dados_errados(cliente, sistema):
    base = {"nome": "Ana", "email": "ana@teste.com", "senha": "123456", "fonte": "650"}
    for mudanca, trecho in [({"senha": "123"}, "pelo menos 6"), ({"email": "ana"}, "e-mail válido"),
                            ({"fonte": "5000"}, "entre 200 e 2000"), ({"fonte": "abc"}, "entre 200 e 2000"),
                            ({"nome": ""}, "e-mail válido")]:
        dados = dict(base)
        dados.update(mudanca)
        assert trecho in pagina(cliente.post("/cadastro", data=dados))
    assert consulta(sistema, "SELECT * FROM usuarios WHERE email = 'ana@teste.com'") == []


def test_cadastro_certo_e_email_repetido(cliente, outro_cliente, sistema):
    dados = {"nome": "Ana", "email": "Ana@Teste.com", "senha": "123456", "fonte": "650"}
    resposta = cliente.post("/cadastro", data=dados, follow_redirects=True)
    assert "Cadastro feito" in pagina(resposta)
    linhas = consulta(sistema, "SELECT * FROM usuarios WHERE email = 'ana@teste.com'")
    assert len(linhas) == 1 and linhas[0]["admin"] == 0
    assert linhas[0]["senha"] != "123456"  # a senha fica como hash
    assert "já está cadastrado" in pagina(outro_cliente.post("/cadastro", data=dados))


def test_login_certo_e_errado(cliente):
    assert "errados" in pagina(entrar(cliente, senha="errada"))
    assert entrar(cliente).headers["Location"].endswith("/conta")
    assert "Professor Teste" in pagina(cliente.get("/conta"))


def test_sair_encerra_a_sessao(cliente):
    entrar(cliente)
    cliente.get("/sair")
    assert cliente.get("/conta").status_code == 302


def test_editar_conta(cliente, outro_cliente):
    entrar(cliente)
    resposta = cliente.post("/conta/editar", data={"nome": "Prof Novo", "fonte": "850"}, follow_redirects=True)
    assert "Dados atualizados" in pagina(resposta) and "Prof Novo" in pagina(resposta) and "850W" in pagina(resposta)

    # trocar a senha exige a senha atual
    assert "senha atual está errada" in pagina(cliente.post(
        "/conta/editar", data={"nome": "Prof Novo", "fonte": "850", "senha_atual": "x", "senha_nova": "novasenha"}))
    cliente.post("/conta/editar", data={"nome": "Prof Novo", "fonte": "850",
                                         "senha_atual": "professor123", "senha_nova": "novasenha"})
    assert "errados" in pagina(entrar(outro_cliente, senha="professor123"))
    assert entrar(outro_cliente, senha="novasenha").headers["Location"].endswith("/conta")


def test_editar_conta_valida_fonte(cliente):
    entrar(cliente)
    assert "entre 200 e 2000" in pagina(cliente.post("/conta/editar", data={"nome": "Prof", "fonte": "10"}))


# ---------- carrinho e pedido ----------

def test_carrinho_adicionar_aumentar_diminuir_remover(cliente):
    cliente.post("/carrinho/adicionar/7", data={"garantia": "0"})
    cliente.post("/carrinho/7/mais")
    with cliente.session_transaction() as sessao:
        assert sessao["carrinho"]["7"]["qtd"] == 2
    cliente.post("/carrinho/7/menos")
    cliente.post("/carrinho/7/menos")  # não passa de 1
    with cliente.session_transaction() as sessao:
        assert sessao["carrinho"]["7"]["qtd"] == 1
    cliente.post("/carrinho/7/remover")
    with cliente.session_transaction() as sessao:
        assert sessao["carrinho"] == {}


def test_garantia_invalida_nao_quebra(cliente):
    for valor in ["abc", "99", ""]:
        assert cliente.post("/carrinho/adicionar/7", data={"garantia": valor}).status_code == 302
    with cliente.session_transaction() as sessao:
        assert sessao["carrinho"]["7"]["garantia"] == 0


def test_adicionar_produto_que_nao_existe(cliente):
    assert cliente.post("/carrinho/adicionar/999").status_code == 404


def test_totais_do_carrinho(cliente):
    cliente.post("/carrinho/adicionar/7", data={"garantia": "0"})  # R$ 399,90
    assert "R$ 359,91" in pagina(cliente.get("/carrinho?pagamento=pix&frete=economica"))
    assert "R$ 439,80" in pagina(cliente.get("/carrinho?pagamento=cartao&frete=expressa"))


def test_finalizar_exige_login(cliente, sistema):
    cliente.post("/carrinho/adicionar/7")
    resposta = cliente.post("/finalizar", data=ENDERECO)
    assert resposta.status_code == 302 and "/login" in resposta.headers["Location"]
    assert consulta(sistema, "SELECT * FROM pedidos") == []


def test_finalizar_recusa_cep_e_endereco_incompletos(cliente, sistema):
    entrar(cliente)
    cliente.post("/carrinho/adicionar/7")
    assert "CEP errado" in pagina(cliente.post("/finalizar", data=dict(ENDERECO, cep="123"), follow_redirects=True))
    assert "Falta o endereço" in pagina(cliente.post("/finalizar", data=dict(ENDERECO, numero=""), follow_redirects=True))
    assert "Falta o endereço" in pagina(cliente.post("/finalizar", data=dict(ENDERECO, uf="S"), follow_redirects=True))
    assert consulta(sistema, "SELECT * FROM pedidos") == []


def test_finalizar_mantem_o_que_a_pessoa_digitou(cliente):
    entrar(cliente)
    cliente.post("/carrinho/adicionar/7")
    resposta = cliente.post("/finalizar", data=dict(ENDERECO, numero=""), follow_redirects=True)
    assert 'value="Avenida Paulista"' in pagina(resposta)


def test_pedido_completo(cliente, sistema):
    entrar(cliente)
    resposta = comprar(cliente, 7, garantia="12")
    assert resposta.status_code == 302 and "/pedido/1" in resposta.headers["Location"]

    pedido = consulta(sistema, "SELECT * FROM pedidos")[0]
    assert pedido["total"] == pytest.approx(494.82)  # (399,90 + 149,90 de garantia) - 10% do Pix
    assert pedido["endereco"] == "Avenida Paulista, 1000 - Bela Vista, São Paulo/SP"
    item = consulta(sistema, "SELECT * FROM itens_pedido")[0]
    assert (item["produto_id"], item["quantidade"], item["garantia"]) == (7, 1, 12)
    assert item["preco_unitario"] == pytest.approx(549.80)

    with cliente.session_transaction() as sessao:
        assert sessao["carrinho"] == {}  # carrinho esvaziou
    assert "CP-00001" in pagina(cliente.get("/conta"))
    assert "Avenida Paulista" in pagina(cliente.get("/pedido/1"))


def test_pedido_de_outra_pessoa_da_404(cliente, outro_cliente):
    entrar(cliente)
    comprar(cliente)
    outro_cliente.post("/cadastro", data={"nome": "Bia", "email": "bia@teste.com", "senha": "123456", "fonte": "650"})
    assert outro_cliente.get("/pedido/1").status_code == 404
    assert cliente.get("/pedido/1").status_code == 200


def test_pedido_exige_login(cliente):
    assert cliente.get("/pedido/1").status_code == 302


# ---------- favoritos ----------

def test_favoritar_exige_login(cliente, sistema):
    resposta = cliente.post("/favoritos/1")
    assert "/login" in resposta.headers["Location"]
    assert consulta(sistema, "SELECT * FROM favoritos") == []


def test_favoritar_e_desfavoritar(cliente, sistema):
    entrar(cliente)
    assert "Salvar nos favoritos" in pagina(cliente.get("/produto/2"))
    cliente.post("/favoritos/2", data={"de": "produto"})
    assert len(consulta(sistema, "SELECT * FROM favoritos")) == 1
    assert "Nos favoritos" in pagina(cliente.get("/produto/2"))
    assert "RTX 2080 Ti" in pagina(cliente.get("/favoritos"))

    cliente.post("/favoritos/2", data={"de": "favoritos"})
    assert consulta(sistema, "SELECT * FROM favoritos") == []
    assert "ainda não salvou" in pagina(cliente.get("/favoritos"))


def test_favoritos_sem_login_pede_para_entrar(cliente):
    assert "Entre na sua conta" in pagina(cliente.get("/favoritos"))


def test_favoritos_de_uma_pessoa_nao_aparecem_para_outra(cliente, outro_cliente):
    entrar(cliente)
    cliente.post("/favoritos/2")
    outro_cliente.post("/cadastro", data={"nome": "Bia", "email": "bia@teste.com", "senha": "123456", "fonte": "650"})
    assert "RTX 2080 Ti" not in pagina(outro_cliente.get("/favoritos"))


# ---------- avaliações ----------

def test_avaliar_exige_login(cliente, sistema):
    resposta = cliente.post("/produto/1/avaliar", data={"nota": "5"})
    assert "/login" in resposta.headers["Location"]
    assert consulta(sistema, "SELECT * FROM avaliacoes") == []


def test_avaliar_recusa_nota_e_comentario_invalidos(cliente, sistema):
    entrar(cliente)
    for nota in ["0", "6", "abc", ""]:
        assert "1 a 5" in pagina(cliente.post("/produto/1/avaliar", data={"nota": nota}, follow_redirects=True))
    assert "500 caracteres" in pagina(cliente.post(
        "/produto/1/avaliar", data={"nota": "5", "comentario": "a" * 501}, follow_redirects=True))
    assert consulta(sistema, "SELECT * FROM avaliacoes") == []


def test_avaliacao_atualiza_em_vez_de_duplicar(cliente, sistema):
    entrar(cliente)
    cliente.post("/produto/1/avaliar", data={"nota": "5", "comentario": "ótima"})
    cliente.post("/produto/1/avaliar", data={"nota": "3", "comentario": "mais ou menos"})
    linhas = consulta(sistema, "SELECT * FROM avaliacoes")
    assert len(linhas) == 1 and linhas[0]["nota"] == 3 and linhas[0]["comentario"] == "mais ou menos"


def test_media_aparece_na_lista_e_no_produto(cliente, outro_cliente):
    entrar(cliente)
    cliente.post("/produto/1/avaliar", data={"nota": "5"})
    outro_cliente.post("/cadastro", data={"nome": "Bia", "email": "bia@teste.com", "senha": "123456", "fonte": "650"})
    outro_cliente.post("/produto/1/avaliar", data={"nota": "4"})
    assert "4.5 (2 avaliações)" in " ".join(pagina(cliente.get("/produto/1")).split())
    assert "Nota média 4.5 de 5" in pagina(cliente.get("/produtos"))
    melhores = so_os_produtos(cliente.get("/produtos?ordem=nota"))
    assert melhores.index("RTX 2080 Gaming") < melhores.index("Teclado Gamer")  # quem tem nota vem antes


def test_selo_compra_verificada(cliente):
    entrar(cliente)
    cliente.post("/produto/7/avaliar", data={"nota": "4", "comentario": "bom"})
    assert "Compra verificada" not in pagina(cliente.get("/produto/7"))  # ainda não comprou
    comprar(cliente, 7)
    assert "Compra verificada" in pagina(cliente.get("/produto/7"))


def test_comentario_nao_executa_html(cliente):
    entrar(cliente)
    cliente.post("/produto/1/avaliar", data={"nota": "5", "comentario": "<script>alert(1)</script>"})
    texto = pagina(cliente.get("/produto/1"))
    assert "&lt;script&gt;alert(1)" in texto and "<script>alert(1)" not in texto


def test_apagar_avaliacao(cliente, sistema):
    entrar(cliente)
    cliente.post("/produto/1/avaliar", data={"nota": "5"})
    cliente.post("/produto/1/avaliacao/excluir")
    assert consulta(sistema, "SELECT * FROM avaliacoes") == []


# ---------- administrador ----------

def novo_produto(cliente, **mudancas):
    dados = {"nome": "Mouse Gamer X", "marca": "Logi", "categoria": "Mouses", "preco": "129,90",
             "preco_antigo": "", "fonte": "", "descricao": "Mouse de teste"}
    dados.update(mudancas)
    return cliente.post("/produtos/novo", data=dados, content_type="multipart/form-data")


def test_visitante_vai_para_o_login(cliente):
    assert "/login" in cliente.get("/produtos/novo").headers["Location"]


def test_cliente_comum_nao_mexe_em_produtos(cliente, sistema):
    entrar(cliente)
    assert cliente.get("/produtos/novo").status_code == 403
    assert novo_produto(cliente).status_code == 403
    assert cliente.get("/produto/1/editar").status_code == 403
    assert cliente.post("/produto/1/excluir").status_code == 403
    assert len(consulta(sistema, "SELECT * FROM produtos")) == 7
    assert "Cadastrar produto" not in pagina(cliente.get("/produtos"))
    assert "Excluir produto" not in pagina(cliente.get("/produto/1"))


def test_admin_cadastra_produto_com_foto(cliente, sistema):
    entrar_admin(cliente)
    resposta = novo_produto(cliente, imagens=(io.BytesIO(PNG), "foto.png"))
    assert resposta.status_code == 302
    produto = consulta(sistema, "SELECT * FROM produtos WHERE nome = 'Mouse Gamer X'")[0]
    assert produto["preco"] == pytest.approx(129.90) and produto["imagem"].startswith("uploads/")
    foto = consulta(sistema, "SELECT * FROM imagens_produto WHERE produto_id = ?", (produto["id"],))
    assert len(foto) == 1 and foto[0]["arquivo"] == produto["imagem"]
    assert os.path.exists(os.path.join(sistema.PASTA_UPLOADS, os.path.basename(produto["imagem"])))
    assert "Mouse Gamer X" in pagina(cliente.get("/produtos?categoria=Mouses"))


def test_arquivo_que_nao_e_imagem_e_ignorado(cliente, sistema):
    entrar_admin(cliente)
    resposta = novo_produto(cliente, imagens=(io.BytesIO(b"isto nao e uma imagem"), "virus.png"))
    produto_id = consulta(sistema, "SELECT id FROM produtos WHERE nome = 'Mouse Gamer X'")[0]["id"]
    assert consulta(sistema, "SELECT * FROM imagens_produto WHERE produto_id = ?", (produto_id,)) == []
    assert "não era uma imagem" in pagina(cliente.get(resposta.headers["Location"]))


def test_foto_grande_demais_da_413(cliente):
    entrar_admin(cliente)
    resposta = novo_produto(cliente, imagens=(io.BytesIO(PNG + b"0" * (13 * 1024 * 1024)), "grande.png"))
    assert resposta.status_code == 413 and "12 MB" in pagina(resposta)


def test_cadastro_de_produto_valida_campos(cliente, sistema):
    entrar_admin(cliente)
    for mudanca in [{"preco": "0"}, {"preco": "abc"}, {"nome": ""}, {"categoria": "Cadeiras"},
                    {"preco": "100", "preco_antigo": "90"}, {"fonte": "abc"}, {"preco_antigo": "xx"}]:
        resposta = novo_produto(cliente, **mudanca)
        assert resposta.status_code == 200, mudanca  # volta para o formulário com aviso
    assert len(consulta(sistema, "SELECT * FROM produtos")) == 7


def test_preco_com_virgula_e_milhar(cliente, sistema):
    entrar_admin(cliente)
    novo_produto(cliente, preco="1.299,90", preco_antigo="1.499,90")
    produto = consulta(sistema, "SELECT * FROM produtos WHERE nome = 'Mouse Gamer X'")[0]
    assert (produto["preco"], produto["preco_antigo"]) == (1299.9, 1499.9)


def test_admin_edita_produto(cliente, sistema):
    entrar_admin(cliente)
    assert "Editar produto" in pagina(cliente.get("/produto/7/editar"))
    dados = {"nome": "Teclado Novo", "marca": "Genérico", "categoria": "Teclados", "preco": "350,00",
             "preco_antigo": "", "fonte": "", "descricao": "nova"}
    cliente.post("/produto/7/editar", data=dados, content_type="multipart/form-data")
    produto = consulta(sistema, "SELECT * FROM produtos WHERE id = 7")[0]
    assert (produto["nome"], produto["preco"], produto["preco_antigo"]) == ("Teclado Novo", 350.0, None)
    # dado inválido não altera nada
    cliente.post("/produto/7/editar", data=dict(dados, preco="-1"), content_type="multipart/form-data")
    assert consulta(sistema, "SELECT preco FROM produtos WHERE id = 7")[0]["preco"] == 350.0


def test_admin_adiciona_e_remove_foto_da_galeria(cliente, sistema):
    entrar_admin(cliente)
    dados = {"nome": "Teclado Gamer RGB", "marca": "Genérico", "categoria": "Teclados", "preco": "399,90",
             "preco_antigo": "499,90", "fonte": "", "descricao": "x"}
    cliente.post("/produto/7/editar", data=dict(dados, imagens=(io.BytesIO(PNG), "nova.png")),
                 content_type="multipart/form-data")
    fotos = consulta(sistema, "SELECT * FROM imagens_produto WHERE produto_id = 7 ORDER BY ordem")
    assert [f["arquivo"] for f in fotos][0] == "keyboard.jpg" and fotos[1]["arquivo"].startswith("uploads/")

    arquivo = os.path.join(sistema.PASTA_UPLOADS, os.path.basename(fotos[1]["arquivo"]))
    assert os.path.exists(arquivo)
    cliente.post("/produto/7/editar", data=dict(dados, remover=str(fotos[1]["id"])), content_type="multipart/form-data")
    assert len(consulta(sistema, "SELECT * FROM imagens_produto WHERE produto_id = 7")) == 1
    assert not os.path.exists(arquivo)  # a foto enviada some do disco

    # remover a última foto deixa o produto sem capa
    cliente.post("/produto/7/editar", data=dict(dados, remover=str(fotos[0]["id"])), content_type="multipart/form-data")
    assert consulta(sistema, "SELECT imagem FROM produtos WHERE id = 7")[0]["imagem"] is None
    assert cliente.get("/produto/7").status_code == 200
    assert cliente.get("/").status_code == 200  # a home continua abrindo com produto sem foto


def test_excluir_produto_esconde_da_loja_mas_preserva_o_pedido(cliente, outro_cliente, sistema):
    entrar(cliente)
    comprar(cliente, 7)
    cliente.post("/favoritos/7")
    cliente.post("/carrinho/adicionar/7")

    entrar_admin(outro_cliente)
    assert outro_cliente.post("/produto/7/excluir").status_code == 302

    assert cliente.get("/produto/7").status_code == 404
    assert "Teclado Gamer" not in pagina(cliente.get("/produtos"))
    assert "Teclado Gamer" not in pagina(cliente.get("/favoritos"))
    assert "Seu carrinho está vazio" in pagina(cliente.get("/carrinho"))
    assert "Teclado Gamer" in pagina(cliente.get("/pedido/1"))  # o histórico continua inteiro
    assert len(consulta(sistema, "SELECT * FROM produtos")) == 7  # a linha continua no banco


def test_banner_da_home_nao_depende_do_produto_1(cliente, outro_cliente):
    assert "MSI GeForce RTX 2080 Gaming" in pagina(cliente.get("/"))
    entrar_admin(outro_cliente)
    outro_cliente.post("/produto/1/excluir")
    texto = pagina(cliente.get("/"))
    assert "RTX 2080 Ti" in texto and "1.979,91" not in texto


# ---------- segurança ----------

def test_formulario_de_outro_site_e_bloqueado(cliente, sistema):
    resposta = cliente.post("/login", data={"email": "professor@confia.com", "senha": "professor123"},
                            headers={"Origin": "https://site-malicioso.example"})
    assert resposta.status_code == 403
    resposta = cliente.post("/cadastro", data={"nome": "X", "email": "x@x.com", "senha": "123456", "fonte": "650"},
                            headers={"Referer": "https://site-malicioso.example/pagina"})
    assert resposta.status_code == 403
    assert consulta(sistema, "SELECT * FROM usuarios WHERE email = 'x@x.com'") == []


def test_formulario_do_proprio_site_passa(cliente):
    resposta = cliente.post("/login", data={"email": "professor@confia.com", "senha": "professor123"},
                            headers={"Origin": "http://localhost"})
    assert resposta.status_code == 302


def test_conferencia_de_origem_pode_ser_desligada(cliente, monkeypatch):
    monkeypatch.setenv("CONFERIR_ORIGEM", "0")
    resposta = cliente.post("/login", data={"email": "professor@confia.com", "senha": "professor123"},
                            headers={"Origin": "https://qualquer.example"})
    assert resposta.status_code == 302


def test_cookie_de_sessao_e_samesite_lax(cliente):
    resposta = entrar(cliente)
    cookie = resposta.headers.get("Set-Cookie", "")
    assert "SameSite=Lax" in cookie and "HttpOnly" in cookie


def test_busca_com_aspas_nao_quebra_o_sql(cliente):
    for busca in ["'", "\" OR 1=1 --", "%", "'; DROP TABLE produtos; --"]:
        assert cliente.get("/produtos", query_string={"busca": busca}).status_code == 200
    assert "Ryzen" in pagina(cliente.get("/produtos"))  # a tabela continua lá


# ---------- banco de dados ----------

def test_contas_de_exemplo_existem(sistema):
    linhas = {l["email"]: l["admin"] for l in consulta(sistema, "SELECT email, admin FROM usuarios")}
    assert linhas == {"admin@confia.com": 1, "professor@confia.com": 0}


def test_iniciar_duas_vezes_nao_duplica_dados(sistema):
    banco.criar_banco()
    banco.criar_banco()
    assert len(consulta(sistema, "SELECT * FROM produtos")) == 7
    assert len(consulta(sistema, "SELECT * FROM usuarios")) == 2
    assert len(consulta(sistema, "SELECT * FROM imagens_produto")) == 8  # 7 capas + 1 foto extra da MSI


def test_chave_estrangeira_e_respeitada(sistema):
    conexao = sistema.conectar()
    with pytest.raises(sqlite3.IntegrityError):
        conexao.execute("INSERT INTO pedidos (usuario_id, cep, frete, pagamento, total, data) VALUES (999, '1', 0, 'pix', 1, 'x')")
    conexao.close()


def test_banco_da_etapa2_e_atualizado_sem_perder_dados(tmp_path, monkeypatch):
    antigo = str(tmp_path / "antigo.db")
    conexao = sqlite3.connect(antigo)
    conexao.executescript("""
        CREATE TABLE usuarios (id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
            senha TEXT NOT NULL, fonte_pc INTEGER NOT NULL DEFAULT 650);
        CREATE TABLE produtos (id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL, categoria TEXT NOT NULL,
            marca TEXT NOT NULL, preco REAL NOT NULL, preco_antigo REAL, fonte_minima INTEGER, imagem TEXT, descricao TEXT);
        CREATE TABLE pedidos (id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id INTEGER NOT NULL, cep TEXT NOT NULL,
            frete REAL NOT NULL, pagamento TEXT NOT NULL, total REAL NOT NULL, data TEXT NOT NULL);
        CREATE TABLE itens_pedido (id INTEGER PRIMARY KEY AUTOINCREMENT, pedido_id INTEGER NOT NULL,
            produto_id INTEGER NOT NULL, quantidade INTEGER NOT NULL, garantia INTEGER NOT NULL, preco_unitario REAL NOT NULL);
        INSERT INTO usuarios (nome, email, senha) VALUES ('Aluno Teste', 'aluno@teste.com', 'hash');
        INSERT INTO produtos (nome, categoria, marca, preco, imagem) VALUES ('Mouse Antigo', 'Mouses', 'Genérico', 100, 'mouse.jpg');
        INSERT INTO pedidos (usuario_id, cep, frete, pagamento, total, data) VALUES (1, '01310100', 0, 'pix', 90, '26/11/2026 19:29');
    """)
    conexao.commit()
    conexao.close()

    monkeypatch.setattr(banco, "CAMINHO", antigo)
    banco.criar_banco()

    conexao = banco.conectar()
    usuarios = {u["email"]: u["admin"] for u in conexao.execute("SELECT email, admin FROM usuarios")}
    assert usuarios["aluno@teste.com"] == 0 and usuarios["admin@confia.com"] == 1  # usuário antigo não vira admin
    produto = conexao.execute("SELECT * FROM produtos").fetchall()
    assert len(produto) == 1 and produto[0]["ativo"] == 1  # não recria os produtos de exemplo
    assert conexao.execute("SELECT arquivo FROM imagens_produto").fetchone()["arquivo"] == "mouse.jpg"
    assert conexao.execute("SELECT endereco FROM pedidos").fetchone()["endereco"] is None  # pedido antigo continua
    conexao.close()
