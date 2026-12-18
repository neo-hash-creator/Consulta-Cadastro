# Buscador de cadastro de produtos

Página de consulta em HTML/JavaScript com servidor Python leve para evitar cadastro duplicado no Protheus, gerar o arquivo de importação e enviar o TXT por e-mail.

## O que faz

1. **Consulta** a base de produtos por descrição ou código, com busca de similares. O NCM é informativo e não participa da validação de correspondência.
2. **Importa XML de NF-e** e combina xProd + infAdProd na descrição, removendo marcas reconhecidas e rótulos como REF:. A partir de 85% sugere candidatos; acima de 90% usa automaticamente o cadastro mais similar. De 85% a 90%, deixa a decisão para o usuário.
   - **Usar item:** confirmação manual entre 85% e 90%; acima de 90%, o código existente é usado automaticamente.
   - **Cadastrar:** permanece na lista de cadastro.
3. **Solicita cadastro** de itens novos e monta a tabela `DESCRICAO, TIPO, UN, ARMAZEM, GRUPO, NCM`, com TIPO e GRUPO sugeridos (regras fixas + produtos parecidos da base).
4. **Exporta e envia**: copiar, CSV, TXT ou envio automático do TXT anexado por SMTP; após envio confirmado, a lista é limpa.

O NCM informado é exportado como dado auxiliar; a aplicação não valida sua existência nem o usa para decidir se o produto já está cadastrado.

## Como rodar

1. Gere a base a partir do mata010.csv exportado do Protheus. Só entram itens ativos (Blq. de Tela diferente de Sim; em branco conta como ativo). O gerador cria também produtos-info.json, com data e quantidade de registros:

   ~~~bash
   python gerar_base.py
   ~~~

   Formato esperado do CSV (separador ponto e vírgula, codificação latin-1):

   ~~~
   Codigo;Descricao;Tipo;Unidade;Grupo;Pos.IPI/NCM;Blq. de Tela
   ~~~

2. Configure SMTP no ambiente do servidor para habilitar o envio do TXT como anexo. Exemplo no PowerShell; substitua os valores pelos dados do serviço corporativo:

   ~~~powershell
   $env:SMTP_HOST = "smtp.suaempresa.com.br"
   $env:SMTP_PORT = "587"
   $env:SMTP_USER = "usuario"
   $env:SMTP_PASSWORD = "senha-do-servico"
   $env:SMTP_STARTTLS = "true"
   $env:MAIL_FROM = "cadastro@suaempresa.com.br"
   $env:MAIL_TO = "responsavel@suaempresa.com.br"
   ~~~

   Se o relay corporativo não exigir autenticação, deixe SMTP_USER e SMTP_PASSWORD vazios. Em SMTP com TLS implícito, use a porta 465.

3. Inicie o servidor integrado, que serve a página e recebe o pedido de envio:

   ~~~bash
   python servidor.py
   ~~~

   Abra http://localhost:8000. O navegador envia o TXT ao servidor; o servidor anexa o arquivo e envia ao destinatário definido em MAIL_TO. As credenciais SMTP ficam no ambiente do servidor, nunca no HTML.

   Para acesso pela rede, configure APP_HOST=0.0.0.0, APP_USER e APP_PASSWORD, e publique por um proxy HTTPS. Não exponha o servidor diretamente à internet.

## Varredura de cadastros duplicados

Para limpar duplicidades que já existem na base, rode a varredura sobre os itens ativos:

```bash
python duplicados.py                    # lê mata010.csv, grava relatorio-duplicados.xlsx
python duplicados.py --minimo 0.8       # lista também pares a partir de 80%
python duplicados.py --livre            # desliga as regras estritas (mais pares, mais falsos positivos)
```

A planilha tem três abas: **Resumo**, **Identicas** (mesma descrição) e **Similares**, com a classificação de cada par:

- **Duplicado:** similaridade de 90% ou mais, ou mesmo código de referência (letras + números, como `RE546336`) sem conflito de medida, cor, tamanho ou lado.
- **Avaliar:** de 85% até menos de 90%.
- Abaixo de 85%: itens diferentes, não listados.

Os limites são ajustáveis (`--duplicado 0.9`, `--minimo 0.85`). A similaridade é a média dos dois sentidos da comparação. `1.1/2` e `1 1/2` são tratados como a mesma medida. Itens que diferem em cor, tamanho (MINI/MEDIO), lado ou macho/fêmea são tratados como produtos diferentes, no relatório e na sugestão de similar do buscador (lista `ATRIB` no `index.html` e no `duplicados.py`; mantenha as duas iguais). O relatório é para revisão humana. Requer `openpyxl` (sem ele, grava CSVs). O relatório contém dados da empresa: não versione.

## Atualização da base

A base é atualizada por quem mantém o projeto: exporte o `mata010.csv` novamente e rode `gerar_base.py`. A tela mostra a data da última geração da base. A tela não tem campo de atualização para o usuário final.

## Dados da empresa

`mata010.csv`, `produtos.json` e `produtos-info.json` estão no `.gitignore`. Não suba a base de produtos para um repositório público. As tabelas de TIPO e GRUPO (`TIPOS` e `GRUPOS` no `index.html`) vêm dos cadastros do Protheus (`Tipo.xml` e `Grupo.xml`) e contêm nomes internos: revise antes de publicar.

## Configuração no código (`index.html`)

| Item | Onde |
|---|---|
| Similaridade mínima (85%) | `MINSIM` |
| Marcas ignoradas na comparação | `STOP` |
| Regras de TIPO/GRUPO | `RULES` |
| Tabelas de tipo e grupo | `TIPOS`, `GRUPOS` |
| Regra informada | Tipo MM força o grupo 0165 |

Até receber a relação completa de combinações permitidas, TIPO e GRUPO são sugeridos em conjunto a partir dos produtos similares da base. A regra MM → 0165 é aplicada sempre. O envio e o TXT são bloqueados enquanto houver classificação em branco.

O servidor envia somente para MAIL_TO, configurado no ambiente. As credenciais SMTP devem ficar no servidor; não as coloque no HTML ou em um arquivo versionado.

## Escopo e decisões

Veja [`docs/ESCOPO.md`](docs/ESCOPO.md).
