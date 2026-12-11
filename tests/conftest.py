# Configuração dos testes: cada teste usa um banco novo e vazio (só com os produtos de exemplo)
import os
import sys
import tempfile

# precisa vir antes de importar o app, senão o app cria o confia.db da pasta do projeto
os.environ["CONFIA_DB"] = os.path.join(tempfile.mkdtemp(), "import.db")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

import banco
import app as modulo


@pytest.fixture
def sistema(tmp_path, monkeypatch):
    for variavel in ["ADMIN_EMAIL", "ADMIN_SENHA", "CLIENTE_EMAIL", "CLIENTE_SENHA", "CONFERIR_ORIGEM"]:
        monkeypatch.delenv(variavel, raising=False)
    monkeypatch.setattr(banco, "CAMINHO", str(tmp_path / "teste.db"))
    monkeypatch.setattr(modulo, "PASTA_UPLOADS", str(tmp_path / "uploads"))
    banco.criar_banco()
    modulo.app.config.update(TESTING=True)
    return modulo


@pytest.fixture
def cliente(sistema):
    return sistema.app.test_client()


@pytest.fixture
def outro_cliente(sistema):
    return sistema.app.test_client()
