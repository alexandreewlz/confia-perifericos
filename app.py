# Confia Periféricos - trabalho de IHC (Etapa 3: versão final)
# Para rodar: python app.py  e abrir http://127.0.0.1:5000
import os
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps
from urllib.parse import urlparse

from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, g
from werkzeug.security import generate_password_hash, check_password_hash

from banco import conectar, criar_banco

PASTA = os.path.dirname(os.path.abspath(__file__))
PASTA_UPLOADS = os.path.join(PASTA, "static", "uploads")

app = Flask(__name__)
# na hospedagem a chave vem da variável de ambiente SECRET_KEY (a do código é só para rodar no PC)
app.secret_key = os.environ.get("SECRET_KEY", "chave-do-trabalho")
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024  # limite do envio de fotos: 12 MB
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # o cookie de login não vai em formulários de outros sites
if os.environ.get("COOKIE_SEGURO") == "1":  # ligar quando o site estiver em https
    app.config["SESSION_COOKIE_SECURE"] = True

CATEGORIAS = ["Placas de vídeo", "Placas-mãe", "Processadores", "Mouses", "Teclados", "Headsets"]
GARANTIAS = {0: 0, 12: 149.90, 24: 249.90}  # meses extras: preço
FRETES = {"economica": 0, "expressa": 39.90}
CAMPOS_ENDERECO = ["logradouro", "numero", "complemento", "bairro", "cidade", "uf"]

# produto + nota média e quantidade de avaliações (usado nas listas)
SQL_PRODUTO = """SELECT p.*,
    (SELECT ROUND(AVG(nota), 1) FROM avaliacoes WHERE produto_id = p.id) AS media,
    (SELECT COUNT(*) FROM avaliacoes WHERE produto_id = p.id) AS qtd_avaliacoes
    FROM produtos p"""


# ---------- funções de apoio ----------

@app.template_filter("dinheiro")
def dinheiro(valor):
    # transforma 1979.91 em R$ 1.979,91
    texto = f"{valor:,.2f}"
    texto = texto.replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + texto


@app.template_filter("estrelas")
def estrelas(nota):
    cheias = int(round(nota or 0))
    return "★" * cheias + "☆" * (5 - cheias)


@app.template_filter("nome_curto")
def nome_curto(nome):
    # no banner o "Placa de Vídeo" do começo só ocupa espaço
    if nome.startswith("Placa de Vídeo "):
        return nome[len("Placa de Vídeo "):]
    return nome


@app.template_global()
def url_imagem(nome):
    # as fotos enviadas pelo administrador ficam em static/uploads, as de exemplo em static/img
    if nome.startswith("uploads/"):
        return url_for("static", filename=nome)
    return url_for("static", filename="img/" + nome)


def agora():
    # horário de Brasília (UTC-3). O servidor da hospedagem pode estar em outro fuso.
    return datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y %H:%M")


def usuario_logado():
    # guarda o usuário em g para não consultar o banco várias vezes na mesma página
    if "usuario" not in g:
        g.usuario = None
        if "usuario_id" in session:
            conexao = conectar()
            g.usuario = conexao.execute("SELECT * FROM usuarios WHERE id = ?", (session["usuario_id"],)).fetchone()
            conexao.close()
    return g.usuario


def precisa_login(funcao):
    @wraps(funcao)
    def interna(*args, **kwargs):
        if usuario_logado() is None:
            flash("Entre na sua conta para continuar.")
            return redirect(url_for("login"))
        return funcao(*args, **kwargs)
    return interna


def so_admin(funcao):
    @wraps(funcao)
    def interna(*args, **kwargs):
        usuario = usuario_logado()
        if usuario is None:
            flash("Entre na sua conta para continuar.")
            return redirect(url_for("login"))
        if not usuario["admin"]:
            abort(403)
        return funcao(*args, **kwargs)
    return interna


def fonte_do_pc():
    usuario = usuario_logado()
    if usuario:
        return usuario["fonte_pc"]
    return 650


def buscar_produto(id):
    # produto "excluído" (ativo = 0) não aparece mais na loja, mas continua nos pedidos antigos
    conexao = conectar()
    produto = conexao.execute("SELECT * FROM produtos WHERE id = ? AND ativo = 1", (id,)).fetchone()
    conexao.close()
    return produto


def ler_endereco(origem):
    return {campo: origem.get(campo, "").strip()[:100] for campo in CAMPOS_ENDERECO}


@app.context_processor
def dados_de_todas_as_telas():
    # número que aparece em cima do ícone do carrinho e o usuário (para mostrar botões de administrador)
    total = 0
    for item in session.get("carrinho", {}).values():
        total = total + item["qtd"]
    try:
        usuario = usuario_logado()
    except sqlite3.Error:  # se o banco falhar, a tela de erro ainda precisa abrir
        usuario = None
    return {"total_carrinho": total, "usuario_atual": usuario}


@app.before_request
def conferir_origem():
    # proteção contra CSRF: um formulário (POST) só vale se vier do próprio site.
    # O navegador manda o cabeçalho Origin (ou Referer) dizendo de onde o formulário saiu.
    if request.method != "POST" or os.environ.get("CONFERIR_ORIGEM") == "0":
        return
    origem = request.headers.get("Origin") or request.headers.get("Referer")
    if origem:
        permitidos = {request.host, request.headers.get("X-Forwarded-Host", "")}
        if urlparse(origem).netloc not in permitidos:
            abort(403)


MENSAGENS_DE_ERRO = {
    403: "Você não tem permissão para fazer isso.",
    404: "Não encontramos essa página.",
    413: "O arquivo é grande demais. O limite é de 12 MB.",
    500: "Algo deu errado do nosso lado. Tente de novo em instantes.",
}


def mostrar_erro(erro):
    codigo = getattr(erro, "code", 500)
    return render_template("erro.html", codigo=codigo, mensagem=MENSAGENS_DE_ERRO.get(codigo, "Erro inesperado.")), codigo


for _codigo in MENSAGENS_DE_ERRO:
    app.register_error_handler(_codigo, mostrar_erro)


# ---------- telas de consulta ----------

@app.route("/")
def inicio():
    conexao = conectar()
    ofertas = conexao.execute(
        SQL_PRODUTO + " WHERE p.ativo = 1 AND p.preco_antigo IS NOT NULL ORDER BY p.id LIMIT 6").fetchall()
    conexao.close()
    destaque = next((o for o in ofertas if o["imagem"]), None)  # o primeiro com foto vai para o banner
    return render_template("inicio.html", ofertas=ofertas, destaque=destaque, categorias=CATEGORIAS)


@app.route("/produtos")
def produtos():
    busca = request.args.get("busca", "")
    categoria = request.args.get("categoria", "")
    marca = request.args.get("marca", "")
    ordem = request.args.get("ordem", "")
    compativel = request.args.get("compativel", "")

    # vai montando o SELECT de acordo com os filtros escolhidos
    sql = SQL_PRODUTO + " WHERE p.ativo = 1"
    valores = []
    if busca:
        sql += " AND p.nome LIKE ?"
        valores.append("%" + busca + "%")
    if categoria:
        sql += " AND p.categoria = ?"
        valores.append(categoria)
    if marca:
        sql += " AND p.marca = ?"
        valores.append(marca)
    if compativel:
        sql += " AND (p.fonte_minima IS NULL OR p.fonte_minima <= ?)"
        valores.append(fonte_do_pc())

    if ordem == "menor":
        sql += " ORDER BY p.preco"
    elif ordem == "maior":
        sql += " ORDER BY p.preco DESC"
    elif ordem == "nota":
        sql += " ORDER BY media DESC"
    else:
        sql += " ORDER BY p.id"

    conexao = conectar()
    lista = conexao.execute(sql, valores).fetchall()
    marcas = conexao.execute("SELECT DISTINCT marca FROM produtos WHERE ativo = 1 ORDER BY marca").fetchall()
    conexao.close()

    return render_template("produtos.html", produtos=lista, marcas=marcas, categorias=CATEGORIAS,
                           busca=busca, categoria=categoria, marca=marca, ordem=ordem,
                           compativel=compativel, fonte=fonte_do_pc())


@app.route("/produto/<int:id>")
def produto(id):
    item = buscar_produto(id)
    if item is None:
        abort(404)

    conexao = conectar()
    imagens = conexao.execute("SELECT * FROM imagens_produto WHERE produto_id = ? ORDER BY ordem, id", (id,)).fetchall()
    # "comprou" é o que dá o selo "Compra verificada": a pessoa tem esse produto em algum pedido
    avaliacoes = conexao.execute("""SELECT a.*, u.nome,
            EXISTS (SELECT 1 FROM itens_pedido i JOIN pedidos pe ON pe.id = i.pedido_id
                    WHERE pe.usuario_id = a.usuario_id AND i.produto_id = a.produto_id) AS comprou
        FROM avaliacoes a JOIN usuarios u ON u.id = a.usuario_id
        WHERE a.produto_id = ? ORDER BY a.id DESC""", (id,)).fetchall()
    resumo = conexao.execute("SELECT ROUND(AVG(nota), 1) AS media, COUNT(*) AS qtd FROM avaliacoes WHERE produto_id = ?",
                             (id,)).fetchone()

    usuario = usuario_logado()
    favorito = False
    minha = None
    if usuario:
        favorito = conexao.execute("SELECT 1 FROM favoritos WHERE usuario_id = ? AND produto_id = ?",
                                   (usuario["id"], id)).fetchone() is not None
        minha = next((a for a in avaliacoes if a["usuario_id"] == usuario["id"]), None)
    conexao.close()

    return render_template("produto.html", p=item, fonte=fonte_do_pc(), garantias=GARANTIAS, imagens=imagens,
                           avaliacoes=avaliacoes, resumo=resumo, favorito=favorito, minha=minha)


# ---------- favoritos ----------

@app.route("/favoritos")
def favoritos():
    usuario = usuario_logado()
    lista = []
    if usuario:
        conexao = conectar()
        lista = conexao.execute(SQL_PRODUTO + """ JOIN favoritos f ON f.produto_id = p.id
            WHERE f.usuario_id = ? AND p.ativo = 1 ORDER BY f.data DESC, p.id DESC""", (usuario["id"],)).fetchall()
        conexao.close()
    return render_template("favoritos.html", produtos=lista, fonte=fonte_do_pc())


@app.route("/favoritos/<int:id>", methods=["POST"])
@precisa_login
def alternar_favorito(id):
    if buscar_produto(id) is None:
        abort(404)
    usuario = usuario_logado()
    conexao = conectar()
    existe = conexao.execute("SELECT 1 FROM favoritos WHERE usuario_id = ? AND produto_id = ?",
                             (usuario["id"], id)).fetchone()
    if existe:
        conexao.execute("DELETE FROM favoritos WHERE usuario_id = ? AND produto_id = ?", (usuario["id"], id))
        flash("Produto tirado dos favoritos.")
    else:
        conexao.execute("INSERT INTO favoritos (usuario_id, produto_id, data) VALUES (?, ?, ?)",
                        (usuario["id"], id, agora()))
        flash("Produto salvo nos favoritos!")
    conexao.commit()
    conexao.close()
    if request.form.get("de") == "favoritos":
        return redirect(url_for("favoritos"))
    return redirect(url_for("produto", id=id))


# ---------- avaliações ----------

@app.route("/produto/<int:id>/avaliar", methods=["POST"])
@precisa_login
def avaliar(id):
    if buscar_produto(id) is None:
        abort(404)
    nota = request.form.get("nota", "")
    comentario = request.form.get("comentario", "").strip()

    if not nota.isdigit() or not 1 <= int(nota) <= 5:
        flash("Escolha uma nota de 1 a 5 estrelas.")
    elif len(comentario) > 500:
        flash("O comentário pode ter no máximo 500 caracteres.")
    else:
        usuario = usuario_logado()
        conexao = conectar()
        # uma avaliação por pessoa em cada produto: se já existe, atualiza
        conexao.execute("""INSERT INTO avaliacoes (usuario_id, produto_id, nota, comentario, data)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (usuario_id, produto_id)
            DO UPDATE SET nota = excluded.nota, comentario = excluded.comentario, data = excluded.data""",
                        (usuario["id"], id, int(nota), comentario, agora()))
        conexao.commit()
        conexao.close()
        flash("Avaliação salva. Obrigado!")
    return redirect(url_for("produto", id=id) + "#avaliacoes")


@app.route("/produto/<int:id>/avaliacao/excluir", methods=["POST"])
@precisa_login
def excluir_avaliacao(id):
    usuario = usuario_logado()
    conexao = conectar()
    conexao.execute("DELETE FROM avaliacoes WHERE usuario_id = ? AND produto_id = ?", (usuario["id"], id))
    conexao.commit()
    conexao.close()
    flash("Sua avaliação foi apagada.")
    return redirect(url_for("produto", id=id) + "#avaliacoes")


# ---------- carrinho ----------

def itens_do_carrinho():
    itens = []
    subtotal = 0
    for id, dados in session.get("carrinho", {}).items():
        item = buscar_produto(int(id))
        if item is None:  # produto foi excluído da loja
            continue
        preco = item["preco"] + GARANTIAS[dados["garantia"]]
        subtotal += preco * dados["qtd"]
        itens.append({"produto": item, "qtd": dados["qtd"], "garantia": dados["garantia"], "preco": preco})
    return itens, subtotal


@app.route("/carrinho")
def carrinho():
    itens, subtotal = itens_do_carrinho()

    frete = request.args.get("frete", "economica")
    pagamento = request.args.get("pagamento", "pix")
    cep = request.args.get("cep", "")
    if frete not in FRETES:
        frete = "economica"

    desconto = 0
    if pagamento == "pix":
        desconto = round(subtotal * 0.10, 2)
    total = subtotal - desconto + FRETES[frete]

    return render_template("carrinho.html", itens=itens, subtotal=subtotal, desconto=desconto,
                           total=total, frete=frete, valor_frete=FRETES[frete],
                           pagamento=pagamento, cep=cep, endereco=ler_endereco(request.args))


@app.route("/carrinho/adicionar/<int:id>", methods=["POST"])
def adicionar(id):
    if buscar_produto(id) is None:
        abort(404)
    try:
        garantia = int(request.form.get("garantia", 0))
    except ValueError:
        garantia = 0
    if garantia not in GARANTIAS:
        garantia = 0

    carrinho = session.get("carrinho", {})
    chave = str(id)
    if chave in carrinho:
        carrinho[chave]["qtd"] += 1
        carrinho[chave]["garantia"] = garantia
    else:
        carrinho[chave] = {"qtd": 1, "garantia": garantia}
    session["carrinho"] = carrinho

    flash("Produto colocado no carrinho!")
    return redirect(url_for("carrinho"))


@app.route("/carrinho/<int:id>/<acao>", methods=["POST"])
def mudar_carrinho(id, acao):
    carrinho = session.get("carrinho", {})
    chave = str(id)
    if chave in carrinho:
        if acao == "mais":
            carrinho[chave]["qtd"] += 1
        elif acao == "menos" and carrinho[chave]["qtd"] > 1:
            carrinho[chave]["qtd"] -= 1
        elif acao == "remover":
            del carrinho[chave]
            flash("Produto removido do carrinho.")
    session["carrinho"] = carrinho
    return redirect(url_for("carrinho"))


# ---------- pedidos ----------

@app.route("/finalizar", methods=["POST"])
def finalizar():
    usuario = usuario_logado()
    if usuario is None:
        flash("Entre na sua conta para terminar a compra. O carrinho fica salvo.")
        return redirect(url_for("login"))

    itens, subtotal = itens_do_carrinho()
    if not itens:
        flash("Seu carrinho está vazio.")
        return redirect(url_for("carrinho"))

    frete = request.form.get("frete", "economica")
    pagamento = request.form.get("pagamento", "pix")
    cep = request.form.get("cep", "").replace("-", "").strip()
    endereco = ler_endereco(request.form)
    if frete not in FRETES:
        frete = "economica"
    if pagamento not in ["pix", "cartao"]:
        pagamento = "pix"

    # se algo estiver errado, volta para o carrinho sem perder o que a pessoa digitou
    voltar = url_for("carrinho", frete=frete, pagamento=pagamento, cep=cep, **endereco)
    if len(cep) != 8 or not cep.isdigit():
        flash("CEP errado. Digite os 8 números, por exemplo 01310-100.")
        return redirect(voltar)
    if not endereco["logradouro"] or not endereco["numero"] or not endereco["cidade"] or len(endereco["uf"]) != 2:
        flash("Falta o endereço: preencha rua, número, cidade e UF.")
        return redirect(voltar)

    texto_endereco = endereco["logradouro"] + ", " + endereco["numero"]
    if endereco["complemento"]:
        texto_endereco += " (" + endereco["complemento"] + ")"
    if endereco["bairro"]:
        texto_endereco += " - " + endereco["bairro"]
    texto_endereco += ", " + endereco["cidade"] + "/" + endereco["uf"].upper()

    total = subtotal + FRETES[frete]
    if pagamento == "pix":
        total = total - round(subtotal * 0.10, 2)

    conexao = conectar()
    cursor = conexao.execute(
        "INSERT INTO pedidos (usuario_id, cep, frete, pagamento, total, data, endereco) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (usuario["id"], cep, FRETES[frete], pagamento, round(total, 2), agora(), texto_endereco))
    pedido_id = cursor.lastrowid

    for item in itens:
        conexao.execute(
            "INSERT INTO itens_pedido (pedido_id, produto_id, quantidade, garantia, preco_unitario) VALUES (?, ?, ?, ?, ?)",
            (pedido_id, item["produto"]["id"], item["qtd"], item["garantia"], item["preco"]))

    conexao.commit()
    conexao.close()

    session["carrinho"] = {}
    return redirect(url_for("pedido", id=pedido_id))


@app.route("/pedido/<int:id>")
@precisa_login
def pedido(id):
    usuario = usuario_logado()
    conexao = conectar()
    # o usuario_id no WHERE impede ver o pedido de outra pessoa
    dados = conexao.execute("SELECT * FROM pedidos WHERE id = ? AND usuario_id = ?",
                            (id, usuario["id"])).fetchone()
    if dados is None:
        conexao.close()
        abort(404)
    itens = conexao.execute("""SELECT i.*, p.nome, p.imagem FROM itens_pedido i
                               JOIN produtos p ON p.id = i.produto_id
                               WHERE i.pedido_id = ?""", (id,)).fetchall()
    conexao.close()
    return render_template("pedido.html", pedido=dados, itens=itens)


# ---------- cadastro e login ----------

@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")
        fonte = request.form.get("fonte", "650")

        if not nome or len(nome) > 80 or "@" not in email or len(email) > 120:
            flash("Preencha o nome e um e-mail válido.")
        elif len(senha) < 6:
            flash("A senha precisa ter pelo menos 6 caracteres.")
        elif not fonte.isdigit() or not 200 <= int(fonte) <= 2000:
            flash("A fonte precisa ser um número entre 200 e 2000, tipo 650.")
        else:
            conexao = conectar()
            try:
                cursor = conexao.execute(
                    "INSERT INTO usuarios (nome, email, senha, fonte_pc) VALUES (?, ?, ?, ?)",
                    (nome, email, generate_password_hash(senha), int(fonte)))
                conexao.commit()
                session["usuario_id"] = cursor.lastrowid
                flash("Cadastro feito!")
                return redirect(url_for("conta"))
            except sqlite3.IntegrityError:
                flash("Esse e-mail já está cadastrado.")
            finally:
                conexao.close()

    return render_template("cadastro.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")
        conexao = conectar()
        usuario = conexao.execute("SELECT * FROM usuarios WHERE email = ?", (email,)).fetchone()
        conexao.close()

        if usuario and check_password_hash(usuario["senha"], senha):
            session["usuario_id"] = usuario["id"]
            if session.get("carrinho"):
                return redirect(url_for("carrinho"))
            return redirect(url_for("conta"))
        flash("E-mail ou senha errados.")

    return render_template("login.html")


@app.route("/sair")
def sair():
    session.clear()
    return redirect(url_for("inicio"))


@app.route("/conta")
@precisa_login
def conta():
    usuario = usuario_logado()
    conexao = conectar()
    pedidos = conexao.execute("SELECT * FROM pedidos WHERE usuario_id = ? ORDER BY id DESC",
                              (usuario["id"],)).fetchall()
    conexao.close()
    return render_template("conta.html", usuario=usuario, pedidos=pedidos)


@app.route("/conta/editar", methods=["GET", "POST"])
@precisa_login
def editar_conta():
    usuario = usuario_logado()
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        fonte = request.form.get("fonte", "")
        senha_atual = request.form.get("senha_atual", "")
        senha_nova = request.form.get("senha_nova", "")

        if not nome or len(nome) > 80:
            flash("Preencha o nome.")
        elif not fonte.isdigit() or not 200 <= int(fonte) <= 2000:
            flash("A fonte precisa ser um número entre 200 e 2000, tipo 650.")
        elif senha_nova and not check_password_hash(usuario["senha"], senha_atual):
            flash("A senha atual está errada.")
        elif senha_nova and len(senha_nova) < 6:
            flash("A senha nova precisa ter pelo menos 6 caracteres.")
        else:
            conexao = conectar()
            conexao.execute("UPDATE usuarios SET nome = ?, fonte_pc = ? WHERE id = ?", (nome, int(fonte), usuario["id"]))
            if senha_nova:
                conexao.execute("UPDATE usuarios SET senha = ? WHERE id = ?",
                                (generate_password_hash(senha_nova), usuario["id"]))
            conexao.commit()
            conexao.close()
            flash("Dados atualizados!")
            return redirect(url_for("conta"))

    return render_template("editar_conta.html", usuario=usuario)


# ---------- administrador: cadastrar, editar e excluir produtos ----------

def tipo_da_imagem(dados):
    # confere os primeiros bytes do arquivo (não dá para confiar só na extensão)
    if dados.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if dados.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP":
        return "webp"
    if dados[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    return None


def atualizar_capa(conexao, produto_id):
    # a capa do produto é sempre a primeira foto da galeria
    primeira = conexao.execute("SELECT arquivo FROM imagens_produto WHERE produto_id = ? ORDER BY ordem, id LIMIT 1",
                               (produto_id,)).fetchone()
    conexao.execute("UPDATE produtos SET imagem = ? WHERE id = ?", (primeira["arquivo"] if primeira else None, produto_id))


def salvar_imagens(conexao, produto_id, arquivos):
    # devolve (quantas salvou, quantas não eram imagem)
    salvas = 0
    invalidas = 0
    os.makedirs(PASTA_UPLOADS, exist_ok=True)
    ordem = conexao.execute("SELECT COALESCE(MAX(ordem), -1) + 1 FROM imagens_produto WHERE produto_id = ?",
                            (produto_id,)).fetchone()[0]
    for arquivo in arquivos[:5]:  # no máximo 5 fotos por envio
        if not arquivo or not arquivo.filename:
            continue
        dados = arquivo.read()
        tipo = tipo_da_imagem(dados)
        if tipo is None:
            invalidas += 1
            continue
        nome = uuid.uuid4().hex + "." + tipo  # nome novo: o nome enviado pela pessoa nunca é usado
        with open(os.path.join(PASTA_UPLOADS, nome), "wb") as saida:
            saida.write(dados)
        conexao.execute("INSERT INTO imagens_produto (produto_id, arquivo, ordem) VALUES (?, ?, ?)",
                        (produto_id, "uploads/" + nome, ordem))
        ordem += 1
        salvas += 1
    atualizar_capa(conexao, produto_id)
    return salvas, invalidas


def remover_imagens(conexao, produto_id, ids):
    for id in ids:
        if not id.isdigit():
            continue
        foto = conexao.execute("SELECT arquivo FROM imagens_produto WHERE id = ? AND produto_id = ?",
                               (int(id), produto_id)).fetchone()
        if foto is None:
            continue
        conexao.execute("DELETE FROM imagens_produto WHERE id = ?", (int(id),))
        if foto["arquivo"].startswith("uploads/"):  # as fotos de exemplo (static/img) nunca são apagadas
            try:
                os.remove(os.path.join(PASTA_UPLOADS, os.path.basename(foto["arquivo"])))
            except OSError:
                pass
    atualizar_capa(conexao, produto_id)


def ler_valor(texto):
    # aceita 1299,90 e também 1.299,90
    texto = texto.strip()
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    return float(texto)


def ler_formulario_produto():
    # devolve (dados, mensagem de erro)
    nome = request.form.get("nome", "").strip()
    marca = request.form.get("marca", "").strip()
    categoria = request.form.get("categoria", "")
    descricao = request.form.get("descricao", "").strip()
    fonte = request.form.get("fonte", "").strip()
    try:
        preco = ler_valor(request.form.get("preco", ""))
    except ValueError:
        preco = 0
    preco_antigo = None
    texto_antigo = request.form.get("preco_antigo", "").strip()
    if texto_antigo:
        try:
            preco_antigo = ler_valor(texto_antigo)
        except ValueError:
            return None, "O preço antigo precisa ser um número, tipo 1499,90."

    if not nome or not marca or categoria not in CATEGORIAS or not 0 < preco < 1000000:
        return None, "Preencha nome, marca, categoria e um preço maior que zero."
    if len(nome) > 150 or len(marca) > 50 or len(descricao) > 1000:
        return None, "Algum texto ficou grande demais (nome até 150, marca até 50 e descrição até 1000 letras)."
    if preco_antigo is not None and preco_antigo <= preco:
        return None, "O preço antigo precisa ser maior que o preço atual."
    if fonte and (not fonte.isdigit() or not 50 <= int(fonte) <= 3000):
        return None, "A fonte mínima precisa ser um número em W, tipo 650."

    return {"nome": nome, "marca": marca, "categoria": categoria, "descricao": descricao, "preco": preco,
            "preco_antigo": preco_antigo, "fonte_minima": int(fonte) if fonte else None}, None


@app.route("/produtos/novo", methods=["GET", "POST"])
@so_admin
def novo_produto():
    if request.method == "POST":
        dados, erro = ler_formulario_produto()
        if erro:
            flash(erro)
        else:
            conexao = conectar()
            cursor = conexao.execute(
                """INSERT INTO produtos (nome, categoria, marca, preco, preco_antigo, fonte_minima, descricao)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (dados["nome"], dados["categoria"], dados["marca"], dados["preco"], dados["preco_antigo"],
                 dados["fonte_minima"], dados["descricao"]))
            produto_id = cursor.lastrowid
            salvas, invalidas = salvar_imagens(conexao, produto_id, request.files.getlist("imagens"))
            conexao.commit()
            conexao.close()
            if invalidas:
                flash("Algum arquivo não era uma imagem e foi ignorado. Use JPG, PNG, WEBP ou GIF.")
            flash("Produto cadastrado!")
            return redirect(url_for("produto", id=produto_id))

    return render_template("form_produto.html", produto=None, valores=request.form, categorias=CATEGORIAS, imagens=[])


@app.route("/produto/<int:id>/editar", methods=["GET", "POST"])
@so_admin
def editar_produto(id):
    item = buscar_produto(id)
    if item is None:
        abort(404)

    conexao = conectar()
    if request.method == "POST":
        dados, erro = ler_formulario_produto()
        if erro:
            flash(erro)
        else:
            conexao.execute(
                """UPDATE produtos SET nome = ?, categoria = ?, marca = ?, preco = ?, preco_antigo = ?,
                   fonte_minima = ?, descricao = ? WHERE id = ?""",
                (dados["nome"], dados["categoria"], dados["marca"], dados["preco"], dados["preco_antigo"],
                 dados["fonte_minima"], dados["descricao"], id))
            remover_imagens(conexao, id, request.form.getlist("remover"))
            salvas, invalidas = salvar_imagens(conexao, id, request.files.getlist("imagens"))
            conexao.commit()
            conexao.close()
            if invalidas:
                flash("Algum arquivo não era uma imagem e foi ignorado. Use JPG, PNG, WEBP ou GIF.")
            flash("Produto atualizado!")
            return redirect(url_for("produto", id=id))

    imagens = conexao.execute("SELECT * FROM imagens_produto WHERE produto_id = ? ORDER BY ordem, id", (id,)).fetchall()
    conexao.close()
    valores = request.form if request.method == "POST" else {
        "nome": item["nome"], "marca": item["marca"], "categoria": item["categoria"], "descricao": item["descricao"] or "",
        "preco": str(item["preco"]).replace(".", ","),
        "preco_antigo": str(item["preco_antigo"]).replace(".", ",") if item["preco_antigo"] else "",
        "fonte": item["fonte_minima"] or ""}
    return render_template("form_produto.html", produto=item, valores=valores, categorias=CATEGORIAS, imagens=imagens)


@app.route("/produto/<int:id>/excluir", methods=["POST"])
@so_admin
def excluir_produto(id):
    if buscar_produto(id) is None:
        abort(404)
    # não apaga a linha: os pedidos antigos continuam apontando para o produto
    conexao = conectar()
    conexao.execute("UPDATE produtos SET ativo = 0 WHERE id = ?", (id,))
    conexao.commit()
    conexao.close()
    flash("Produto retirado da loja.")
    return redirect(url_for("produtos"))


criar_banco()

if __name__ == "__main__":
    app.run(debug=False)
