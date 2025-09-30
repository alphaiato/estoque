# Controle de Estoque (simples)

Pequeno CLI para controlar entrada/saída de produtos e alertar quando o estoque estiver baixo.

Requisitos
- Python 3.7+

Como usar

1. Listar produtos:
   python main.py list

2. Adicionar produto:
   python main.py add SKU "Nome do produto" 10 --min 2

3. Registrar entrada:
   python main.py in SKU 5

4. Registrar saída:
   python main.py out SKU 3

5. Ver alertas de baixo estoque:
   python main.py alert

## Testes

Para garantir que o Python encontre o pacote `inventory_app`, defina `PYTHONPATH` para a raiz do projeto (no PowerShell):

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -m unittest discover -v
```

Ou simplesmente:

```powershell
python -m unittest -v inventory_app.tests.test_inventory
```

## API (FastAPI)

Para executar o servidor FastAPI (usado pela GUI em rede):

```powershell
$env:INVENTORY_SECRET_KEY = 'sua-chave-bem-segura'
# Opcional: usar outro banco (ex: Postgres)
# $env:DATABASE_URL = 'postgresql+psycopg://user:pass@host:5432/inventory'
python -m uvicorn inventory_app.server:app --host 127.0.0.1 --port 8000 --reload
```

Se `INVENTORY_SECRET_KEY` não for definido, uma chave efêmera será gerada (apenas para desenvolvimento).

### Teste rápido da API (PowerShell)
```powershell
Invoke-WebRequest http://127.0.0.1:8000/products | Select-Object -ExpandProperty Content
```

### Próximos passos recomendados (Hardening)
1. Adicionar testes de integração (auth, criação de produto, alteração de quantidade, buylist, logs).
2. Forçar HTTPS em produção por meio de um proxy reverso (Nginx / Traefik / IIS).
3. Rotacionar SECRET_KEY e armazenar em um gerenciador de segredos.
4. Migrar para Postgres em ambiente multiusuário.
5. Adicionar controle de CORS se exposto publicamente.
6. Adicionar limites de taxa (rate limiting) a endpoints de autenticação.
7. Logging estruturado em arquivo com rotação (logrotate ou timed rotating handler).
8. Implementar logout/refresh token se sessões mais longas forem necessárias.

Instalador (Inno Setup)

1. Gerar instalador:
   - Windows: execute `.uild_installer.ps1` no PowerShell. O script gera o exe e, se o Inno Setup estiver instalado, compila o instalador em `installer\Output\InventoryApp-Setup.exe`.
2. Ícone e licença:
   - O script gera um ícone em `assets\inventory_icon.ico` e inclui `installer\License.txt` no instalador.

Assinatura de código

Para assinar o executável/instalador, forneça um certificado PFX e execute:

```powershell
.
\build_installer.ps1 -PfxPath 'C:\path\to\cert.pfx' -PfxPassword 'senha'
```

O script usa `signtool.exe` (parte do Windows SDK). Se `signtool.exe` não estiver instalado, a etapa de assinatura será ignorada.

Gerar MSI (WiX)

Um esqueleto WiX foi adicionado em `installer_msi`. Para gerar um MSI você precisa instalar o WiX Toolset e então executar:

```powershell
cd installer_msi
.\build_msi.ps1
```

Isso produzirá `installer\Output\InventoryApp.msi` se o WiX estiver instalado.
