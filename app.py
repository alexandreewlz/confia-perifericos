# Confia Periféricos - trabalho de IHC (Etapa 2)
# Para rodar: python app.py  e abrir http://127.0.0.1:5000
from datetime import datetime
import sqlite3

from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

from banco import conectar, criar_banco

app = Flask(__name__)
app.secret_key = "chave-do-trabalho"  # em um sistema de verdade isso não ficaria no código

CATEGORIAS = ["Placas de vídeo", "Placas-mãe", "Processadores", "Mouses", "Teclados", "Headsets"]
GARANTIAS = {0: 0, 12: 149.90, 24: 249.90}  # meses extras: preço
FRETES = {"economica": 0, "expressa": 39.90}


@app.template_filter("dinheiro")
def dinheiro(valor):
    # transforma 1979.91 em R$ 1.979,91
    texto = f"{valor:,.2f}"
    texto = texto.replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + texto


def usuario_logado():
    if "usuario_id" not in session:
        return None
    conexao = conectar()
    usuario = conexao.execute("SELECT * FROM usuarios WHERE id = ?", (session["usuario_id"],)).fetchone()
    conexao.close()
    return usuario


def fonte_do_pc():
    usuario = usuario_logado()
    if usuario:
        return usuario["fonte_pc"]
    return 650


def buscar_produto(id):
    conexao = conectar()
    produto = conexao.execute("SELECT * FROM produtos WHERE id = ?", (id,)).fetchone()
    conexao.close()
    return produto


@app.context_processor
def dados_de_todas_as_telas():
    # número que aparece em cima do ícone do carrinho
    total = 0
    for item in session.get("carrinho", {}).values():
        total = total + item["qtd"]
    return {"total_carrinho": total}


# ---------- telas de consulta ----------

@app.route("/")
def inicio():
    conexao = conectar()
    ofertas = conexao.execute("SELECT * FROM produtos WHERE preco_antigo IS NOT NULL LIMIT 6").fetchall()
    conexao.close()
    return render_template("inicio.html", ofertas=ofertas, categorias=CATEGORIAS)


@app.route("/produtos")
def produtos():
    busca = request.args.get("busca", "")
    categoria = request.args.get("categoria", "")
    marca = request.args.get("marca", "")
    ordem = request.args.get("ordem", "")
    compativel = request.args.get("compativel", "")

    # vai montando o SELECT de acordo com os filtros escolhidos
    sql = "SELECT * FROM produtos WHERE 1 = 1"
    valores = []
    if busca:
        sql += " AND nome LIKE ?"
        valores.append("%" + busca + "%")
    if categoria:
        sql += " AND categoria = ?"
        valores.append(categoria)
    if marca:
        sql += " AND marca = ?"
        valores.append(marca)
    if compativel:
        sql += " AND (fonte_minima IS NULL OR fonte_minima <= ?)"
        valores.append(fonte_do_pc())

    if ordem == "menor":
        sql += " ORDER BY preco"
    elif ordem == "maior":
        sql += " ORDER BY preco DESC"

    conexao = conectar()
    lista = conexao.execute(sql, valores).fetchall()
    marcas = conexao.execute("SELECT DISTINCT marca FROM produtos ORDER BY marca").fetchall()
    conexao.close()

    return render_template("produtos.html", produtos=lista, marcas=marcas, categorias=CATEGORIAS,
                           busca=busca, categoria=categoria, marca=marca, ordem=ordem,
                           compativel=compativel, fonte=fonte_do_pc())


@app.route("/produto/<int:id>")
def produto(id):
    item = buscar_produto(id)
    if item is None:
        abort(404)
    return render_template("produto.html", p=item, fonte=fonte_do_pc(), garantias=GARANTIAS)


# ---------- carrinho ----------

def itens_do_carrinho():
    itens = []
    subtotal = 0
    for id, dados in session.get("carrinho", {}).items():
        item = buscar_produto(int(id))
        if item is None:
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
                           pagamento=pagamento, cep=cep)


@app.route("/carrinho/adicionar/<int:id>", methods=["POST"])
def adicionar(id):
    if buscar_produto(id) is None:
        abort(404)
    garantia = int(request.form.get("garantia", 0))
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
    if frete not in FRETES:
        frete = "economica"
    if pagamento not in ["pix", "cartao"]:
        pagamento = "pix"

    if len(cep) != 8 or not cep.isdigit():
        flash("CEP errado. Digite os 8 números, por exemplo 01310-100.")
        return redirect(url_for("carrinho", frete=frete, pagamento=pagamento, cep=cep))

    total = subtotal + FRETES[frete]
    if pagamento == "pix":
        total = total - round(subtotal * 0.10, 2)

    conexao = conectar()
    cursor = conexao.execute(
        "INSERT INTO pedidos (usuario_id, cep, frete, pagamento, total, data) VALUES (?, ?, ?, ?, ?, ?)",
        (usuario["id"], cep, FRETES[frete], pagamento, round(total, 2), datetime.now().strftime("%d/%m/%Y %H:%M")))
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
def pedido(id):
    usuario = usuario_logado()
    if usuario is None:
        return redirect(url_for("login"))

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

        if not nome or "@" not in email:
            flash("Preencha o nome e um e-mail válido.")
        elif len(senha) < 6:
            flash("A senha precisa ter pelo menos 6 caracteres.")
        elif not fonte.isdigit():
            flash("A fonte precisa ser um número, tipo 650.")
        else:
            try:
                conexao = conectar()
                cursor = conexao.execute(
                    "INSERT INTO usuarios (nome, email, senha, fonte_pc) VALUES (?, ?, ?, ?)",
                    (nome, email, generate_password_hash(senha), int(fonte)))
                conexao.commit()
                session["usuario_id"] = cursor.lastrowid
                conexao.close()
                flash("Cadastro feito!")
                return redirect(url_for("conta"))
            except sqlite3.IntegrityError:
                conexao.close()
                flash("Esse e-mail já está cadastrado.")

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
def conta():
    usuario = usuario_logado()
    if usuario is None:
        return redirect(url_for("login"))
    conexao = conectar()
    pedidos = conexao.execute("SELECT * FROM pedidos WHERE usuario_id = ? ORDER BY id DESC",
                              (usuario["id"],)).fetchall()
    conexao.close()
    return render_template("conta.html", usuario=usuario, pedidos=pedidos)


# ---------- cadastro de produto ----------

@app.route("/produtos/novo", methods=["GET", "POST"])
def novo_produto():
    # por enquanto qualquer usuário logado pode cadastrar (falta criar o administrador)
    if usuario_logado() is None:
        flash("Entre na sua conta para cadastrar produtos.")
        return redirect(url_for("login"))

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        marca = request.form.get("marca", "").strip()
        categoria = request.form.get("categoria", "")
        descricao = request.form.get("descricao", "").strip()
        fonte = request.form.get("fonte", "").strip()
        try:
            preco = float(request.form.get("preco", "").replace(",", "."))
        except ValueError:
            preco = 0

        if not nome or not marca or categoria not in CATEGORIAS or not 0 < preco < 1000000:
            flash("Preencha nome, marca, categoria e um preço maior que zero.")
        else:
            conexao = conectar()
            cursor = conexao.execute(
                "INSERT INTO produtos (nome, categoria, marca, preco, fonte_minima, descricao) VALUES (?, ?, ?, ?, ?, ?)",
                (nome, categoria, marca, preco, int(fonte) if fonte.isdigit() else None, descricao))
            conexao.commit()
            conexao.close()
            flash("Produto cadastrado!")
            return redirect(url_for("produto", id=cursor.lastrowid))

    return render_template("novo_produto.html", categorias=CATEGORIAS)


@app.route("/favoritos")
def favoritos():
    return render_template("favoritos.html")


criar_banco()

if __name__ == "__main__":
    app.run(debug=False)
