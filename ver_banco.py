# Mostra o que está salvo no banco (uso para conferir os cadastros)
from banco import conectar

conexao = conectar()

for tabela in ["usuarios", "produtos", "pedidos", "itens_pedido"]:
    linhas = conexao.execute("SELECT * FROM " + tabela).fetchall()
    print("\n=== " + tabela + " (" + str(len(linhas)) + " registros) ===")
    for linha in linhas:
        dados = dict(linha)
        dados.pop("senha", None)  # não mostra a senha
        dados.pop("descricao", None)
        print(dados)

conexao.close()
