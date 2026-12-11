# Como colocar o Confia Periféricos no ar (PythonAnywhere, plano gratuito)

O plano gratuito (Beginner) do PythonAnywhere hospeda uma aplicação Flask no endereço
`https://SEU_USUARIO.pythonanywhere.com`. O banco SQLite fica salvo no disco da conta,
então os cadastros não somem quando o site reinicia.

## 1. Criar a conta
Crie uma conta Beginner (gratuita) em https://www.pythonanywhere.com.
O nome de usuário escolhido vira o endereço do site.

## 2. Baixar o código
Na aba **Consoles**, abra um console **Bash** e rode:

```bash
git clone https://github.com/alexandreewlz/confia-perifericos.git
cd confia-perifericos
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 3. Criar o site
1. Aba **Web** → **Add a new web app** → **Next**.
2. Escolha **Manual configuration** (não escolha "Flask") e **Python 3.12**.
3. Em **Virtualenv**, coloque: `/home/SEU_USUARIO/confia-perifericos/venv`
4. Em **Static files**, adicione: URL `/static/` e diretório `/home/SEU_USUARIO/confia-perifericos/static`
5. Clique no link do **WSGI configuration file**, apague tudo e cole o conteúdo do arquivo
   `pythonanywhere_wsgi.py` do repositório, trocando `SEU_USUARIO` e a `SECRET_KEY`.
6. Marque **Force HTTPS** e clique em **Reload**.

O banco `confia.db` é criado sozinho no primeiro acesso, já com os produtos de exemplo e as duas
contas de avaliação (admin@confia.com / admin123 e professor@confia.com / professor123).

## 4. Conferir pela internet
Abra o endereço em outro aparelho (por exemplo, no celular usando os dados móveis) e teste:
login, busca, carrinho com CEP, pedido, favoritos, avaliação e, com a conta de administrador,
cadastro de produto com foto.

Para testar tudo automaticamente (cria um pedido, uma avaliação e um produto de teste):
```bash
python tests/navegador.py https://SEU_USUARIO.pythonanywhere.com
```

## 5. Atualizar depois de mudar o código
```bash
cd ~/confia-perifericos && git pull
```
e clique em **Reload** na aba Web.

## Avisos
- No plano gratuito o site **expira se não for renovado**: entre na aba Web e clique em
  "Run until 1 month from today" antes da data que aparece lá, para o professor conseguir acessar.
- A busca de endereço pelo CEP é feita pelo navegador de quem usa o site (direto no ViaCEP),
  então a limitação de internet do plano gratuito não atrapalha.
- Se der erro 500, veja o **Error log** na aba Web.
