# Confia Periféricos

Trabalho da disciplina de Interação Humano-Computador (IHC) - professor Vinicius.
É uma loja virtual de periféricos com tela no formato de celular.

**Sistema online:** https://SEU_USUARIO.pythonanywhere.com  *(trocar pelo link depois de hospedar)*

## Contas para avaliação

| Perfil | E-mail | Senha | O que pode fazer |
|---|---|---|---|
| Cliente | professor@confia.com | professor123 | comprar, favoritar, avaliar, editar a conta |
| Administrador | admin@confia.com | admin123 | tudo do cliente + cadastrar, editar e excluir produtos |

Também dá para criar uma conta nova em "Conta → Cadastre-se".

## Como rodar no PC

Precisa ter o Python instalado.

```
pip install -r requirements.txt
python app.py
```

Depois é só abrir http://127.0.0.1:5000 no navegador.
Para ver no tamanho de celular: F12 e depois o ícone de celular.

O banco (`confia.db`) é criado sozinho na primeira vez, já com alguns produtos e as contas acima.
Para começar do zero é só apagar esse arquivo. Um `confia.db` da Etapa 2 é atualizado sozinho, sem perder dados.

Para ver o que está salvo no banco: `python ver_banco.py`

## Testes

```
pip install -r requirements-dev.txt
pytest                      # 56 testes do servidor e do banco
python tests/navegador.py   # teste no navegador (precisa do Playwright) e gera os prints
```

## Hospedagem

Passo a passo em [docs/HOSPEDAGEM.md](docs/HOSPEDAGEM.md) (PythonAnywhere, plano gratuito).

## Arquivos

- `app.py` - as rotas (telas e ações)
- `banco.py` - criação das tabelas, produtos e contas de exemplo
- `templates/` - as telas em HTML
- `static/` - CSS e imagens (as fotos enviadas pelo administrador vão para `static/uploads/`)
- `tests/` - testes automáticos
- `docs/` - prints e documentos das etapas

## Funcionalidades

- cadastro, login, sair e edição da conta (nome, fonte do PC e senha)
- busca, filtros (categoria, marca, compatível com meu PC) e ordenação (preço e avaliação)
- página do produto com galeria de fotos e aviso de compatibilidade pela fonte do PC
- favoritos salvos no banco
- avaliações com nota de 1 a 5, comentário e selo "Compra verificada"
- carrinho (quantidade, remover, garantia estendida, frete, Pix com 10% de desconto)
- endereço preenchido pelo CEP (ViaCEP), com aviso se o CEP não existir ou a consulta falhar
- pedido salvo no banco e lista "Meus pedidos"
- administrador: cadastrar, editar e excluir produtos e enviar várias fotos
- páginas de erro amigáveis (403, 404, 413 e 500)

O pagamento é só simulação.

## Créditos

Fotos do Wikimedia Commons: Jacek Halicki (CC BY-SA 4.0), Radeon RX 6800 XT e teclado (CC BY-SA 4.0),
Evan-Amos (domínio público) e Fritzchens Fritz (CC0). As marcas são dos seus donos.
Endereços pelo CEP: ViaCEP (https://viacep.com.br).

A fonte Heavitas (Deepak Singh Dogra) não está no repositório por causa da licença.
Sem ela o sistema usa a fonte Sora.
