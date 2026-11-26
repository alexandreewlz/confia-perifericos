# Confia Periféricos

Trabalho da disciplina de Interação Humano-Computador (IHC) - professor Vinicius.
É uma loja virtual de periféricos com tela no formato de celular.

## Como rodar

Precisa ter o Python instalado.

```
pip install -r requirements.txt
python app.py
```

Depois é só abrir http://127.0.0.1:5000 no navegador.
Para ver no tamanho de celular: F12 e depois o ícone de celular.

O banco (`confia.db`) é criado sozinho na primeira vez, já com alguns produtos.
Para começar do zero é só apagar esse arquivo.

Para ver o que está salvo no banco:

```
python ver_banco.py
```

## Arquivos

- `app.py` - as rotas (telas e ações)
- `banco.py` - criação das tabelas e produtos de exemplo
- `templates/` - as telas em HTML
- `static/` - CSS e imagens
- `docs/` - prints e documento da etapa

## Já funciona

- cadastro e login de usuário
- cadastro de produto
- busca, filtros e ordenação de produtos
- página do produto com aviso de compatibilidade pela fonte do PC
- carrinho (quantidade, remover, frete, Pix com 10% de desconto)
- pedido salvo no banco e lista "Meus pedidos"

## Falta fazer

- favoritos
- avaliações dos produtos
- galeria com várias fotos
- busca do endereço pelo CEP
- usuário administrador (hoje qualquer logado cadastra produto)
- editar e excluir produtos

O pagamento é só simulação.

## Créditos

Fotos do Wikimedia Commons: Jacek Halicki (CC BY-SA 4.0), Radeon RX 6800 XT e teclado (CC BY-SA 4.0),
Evan-Amos (domínio público) e Fritzchens Fritz (CC0). As marcas são dos seus donos.

A fonte Heavitas (Deepak Singh Dogra) não está no repositório por causa da licença.
Sem ela o sistema usa a fonte Sora.
