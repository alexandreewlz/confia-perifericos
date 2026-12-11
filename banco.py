# Parte do banco de dados (SQLite)
# O arquivo confia.db é criado sozinho na primeira vez que o sistema roda
import os
import sqlite3

from werkzeug.security import generate_password_hash

# o caminho pode ser trocado pela variável CONFIA_DB (usado nos testes e na hospedagem)
CAMINHO = os.environ.get("CONFIA_DB") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "confia.db")


def conectar():
    conexao = sqlite3.connect(CAMINHO)
    conexao.row_factory = sqlite3.Row  # para acessar as colunas pelo nome
    conexao.execute("PRAGMA foreign_keys = ON")  # o SQLite só confere as chaves estrangeiras se pedirmos
    return conexao


def adicionar_coluna(conexao, tabela, coluna, definicao):
    # bancos criados na Etapa 2 não têm as colunas novas, então a gente acrescenta
    colunas = [c["name"] for c in conexao.execute("PRAGMA table_info(" + tabela + ")")]
    if coluna not in colunas:
        conexao.execute("ALTER TABLE " + tabela + " ADD COLUMN " + coluna + " " + definicao)


def criar_banco():
    conexao = conectar()
    conexao.executescript("""
    CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        senha TEXT NOT NULL,
        fonte_pc INTEGER NOT NULL DEFAULT 650,
        admin INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS produtos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        categoria TEXT NOT NULL,
        marca TEXT NOT NULL,
        preco REAL NOT NULL,
        preco_antigo REAL,
        fonte_minima INTEGER,
        imagem TEXT,
        descricao TEXT,
        ativo INTEGER NOT NULL DEFAULT 1
    );

    CREATE TABLE IF NOT EXISTS pedidos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER NOT NULL,
        cep TEXT NOT NULL,
        frete REAL NOT NULL,
        pagamento TEXT NOT NULL,
        total REAL NOT NULL,
        data TEXT NOT NULL,
        endereco TEXT,
        FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
    );

    CREATE TABLE IF NOT EXISTS itens_pedido (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pedido_id INTEGER NOT NULL,
        produto_id INTEGER NOT NULL,
        quantidade INTEGER NOT NULL,
        garantia INTEGER NOT NULL,
        preco_unitario REAL NOT NULL,
        FOREIGN KEY (pedido_id) REFERENCES pedidos (id),
        FOREIGN KEY (produto_id) REFERENCES produtos (id)
    );

    CREATE TABLE IF NOT EXISTS favoritos (
        usuario_id INTEGER NOT NULL,
        produto_id INTEGER NOT NULL,
        data TEXT NOT NULL,
        PRIMARY KEY (usuario_id, produto_id),
        FOREIGN KEY (usuario_id) REFERENCES usuarios (id),
        FOREIGN KEY (produto_id) REFERENCES produtos (id)
    );

    CREATE TABLE IF NOT EXISTS avaliacoes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER NOT NULL,
        produto_id INTEGER NOT NULL,
        nota INTEGER NOT NULL CHECK (nota BETWEEN 1 AND 5),
        comentario TEXT,
        data TEXT NOT NULL,
        UNIQUE (usuario_id, produto_id),
        FOREIGN KEY (usuario_id) REFERENCES usuarios (id),
        FOREIGN KEY (produto_id) REFERENCES produtos (id)
    );

    CREATE TABLE IF NOT EXISTS imagens_produto (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        produto_id INTEGER NOT NULL,
        arquivo TEXT NOT NULL,
        ordem INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY (produto_id) REFERENCES produtos (id)
    );
    """)

    # colunas que entraram na Etapa 3 (para quem já tinha um confia.db antigo)
    adicionar_coluna(conexao, "usuarios", "admin", "INTEGER NOT NULL DEFAULT 0")
    adicionar_coluna(conexao, "produtos", "ativo", "INTEGER NOT NULL DEFAULT 1")
    adicionar_coluna(conexao, "pedidos", "endereco", "TEXT")

    # só coloca os produtos de exemplo se a tabela estiver vazia
    quantidade = conexao.execute("SELECT COUNT(*) FROM produtos").fetchone()[0]
    if quantidade == 0:
        produtos = [
            ("Placa de Vídeo MSI GeForce RTX 2080 Gaming X Trio 8GB GDDR6", "Placas de vídeo", "MSI",
             2199.90, 2499.90, 650, "gpu-msi-3.jpg", "8GB GDDR6, 3 fans, 3x DisplayPort e 1x HDMI."),
            ("Placa de Vídeo MSI GeForce RTX 2080 Ti Gaming X Trio 11GB GDDR6", "Placas de vídeo", "MSI",
             2999.90, 3499.90, 650, "gpu-msi-2.jpg", "11GB GDDR6, 3 fans."),
            ("Placa de Vídeo AMD Radeon RX 6800 XT 16GB GDDR6", "Placas de vídeo", "AMD",
             3799.90, 4299.90, 750, "gpu-6800-angle.jpg", "16GB GDDR6, precisa de uma fonte de 750W."),
            ("Placa de Vídeo AMD Radeon RX 6800 16GB GDDR6", "Placas de vídeo", "AMD",
             2899.90, 3499.90, 650, "gpu-6800-front.jpg", "16GB GDDR6."),
            ("Placa de Vídeo Sapphire Radeon HD 5570 1GB DDR3", "Placas de vídeo", "Sapphire",
             349.90, 399.90, 400, "gpu-sapphire.jpg", "Placa mais antiga e simples, 1GB DDR3."),
            ("Processador AMD Ryzen 5 2600 3.4GHz", "Processadores", "AMD",
             699.90, 899.90, None, "cpu-ryzen.png", "6 núcleos e 12 threads, até 3.9GHz."),
            ("Teclado Gamer RGB com Teclas G Programáveis", "Teclados", "Genérico",
             399.90, 499.90, None, "keyboard.jpg", "Teclado com iluminação RGB."),
        ]
        conexao.executemany("""INSERT INTO produtos
            (nome, categoria, marca, preco, preco_antigo, fonte_minima, imagem, descricao)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", produtos)

    # toda foto de capa também entra na galeria (serve para os bancos da Etapa 2)
    conexao.execute("""INSERT INTO imagens_produto (produto_id, arquivo, ordem)
        SELECT id, imagem, 0 FROM produtos
        WHERE imagem IS NOT NULL
          AND id NOT IN (SELECT produto_id FROM imagens_produto)""")

    # segunda foto da MSI RTX 2080 (só no banco novo, para a galeria ter mais de uma foto)
    if quantidade == 0:
        msi = conexao.execute("SELECT id FROM produtos WHERE imagem = 'gpu-msi-3.jpg'").fetchone()
        if msi:
            conexao.execute("INSERT INTO imagens_produto (produto_id, arquivo, ordem) VALUES (?, 'gpu-msi-1.jpg', 1)",
                            (msi["id"],))

    criar_usuarios_de_exemplo(conexao)
    conexao.commit()
    conexao.close()


def criar_usuarios_de_exemplo(conexao):
    # contas para o professor testar. Na hospedagem dá para trocar pelas variáveis de ambiente.
    contas = [
        ("Administrador", os.environ.get("ADMIN_EMAIL", "admin@confia.com"),
         os.environ.get("ADMIN_SENHA", "admin123"), 1),
        ("Professor Teste", os.environ.get("CLIENTE_EMAIL", "professor@confia.com"),
         os.environ.get("CLIENTE_SENHA", "professor123"), 0),
    ]
    for nome, email, senha, admin in contas:
        existe = conexao.execute("SELECT id FROM usuarios WHERE email = ?", (email.lower(),)).fetchone()
        if existe is None:
            conexao.execute("INSERT INTO usuarios (nome, email, senha, fonte_pc, admin) VALUES (?, ?, ?, 650, ?)",
                            (nome, email.lower(), generate_password_hash(senha), admin))
