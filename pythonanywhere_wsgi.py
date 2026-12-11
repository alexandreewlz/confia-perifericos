# Arquivo WSGI para o PythonAnywhere.
# Copie este conteúdo para o arquivo WSGI da aba "Web" e troque SEU_USUARIO pelo seu usuário.
import os
import sys

pasta = "/home/SEU_USUARIO/confia-perifericos"
if pasta not in sys.path:
    sys.path.insert(0, pasta)

# troque por um texto grande e aleatório (é o que protege o login)
os.environ["SECRET_KEY"] = "TROQUE-POR-UM-TEXTO-GRANDE-E-ALEATORIO"
os.environ["COOKIE_SEGURO"] = "1"  # o PythonAnywhere usa https

from app import app as application  # noqa: E402
