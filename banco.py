# Parte do banco de dados (SQLite)
# O arquivo confia.db é criado sozinho na primeira vez que o sistema roda
import os
import sqlite3

CAMINHO = os.path.join(os.path.dirname(__file__), "confia.db")


def conectar():
    conexao = sqlite3.connect(CAMINHO)
    conexao.row_factory = sqlite3.Row  # para acessar as colunas pelo nome
    return conexao


def criar_banco():
    conexao = conectar()
    conexao.executescript("""
    CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        senha TEXT NOT NULL,
        fonte_pc INTEGER NOT NULL DEFAULT 650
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
        descricao TEXT
    );

    CREATE TABLE IF NOT EXISTS pedidos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER NOT NULL,
        cep TEXT NOT NULL,
        frete REAL NOT NULL,
        pagamento TEXT NOT NULL,
        total REAL NOT NULL,
        data TEXT NOT NULL,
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
    """)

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

    conexao.commit()
    conexao.close()
