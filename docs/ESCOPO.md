# Melhorias no buscador de cadastro de produtos

> Escopo para issue/projeto. Atualizado em 17/12/2026.

## Contexto

O buscador atual consulta a base de produtos cadastrados no Protheus (`mata010`), compara itens solicitados com o que já existe e gera a tabela para importação de novos cadastros. Esta entrega melhora a conferência de similaridade, a leitura de XML de NF-e e as regras de classificação.

## Objetivo

A partir de uma solicitação (lista digitada ou XML de NF-e), identificar itens já cadastrados e gerar a planilha de importação somente com os itens que realmente precisam de cadastro.

## Fluxo

1. Receber a solicitação (texto ou XML de NF-e).
2. Conferir cadastro similar na base.
3. Para cada item com similar, o usuário escolhe **Usar item** ou **Cadastrar**.
4. Gerar a planilha de cadastro com os itens que permanecem.
5. Gerar a relação de códigos dos itens que usarão cadastro existente.

## Já implementado (manter)

- [x] Consulta por descrição, código ou NCM
- [x] Similaridade por palavras ponderadas, ignorando marcas e comparando medidas/códigos
- [x] Importação de XML de NF-e (código, descrição, NCM, UN, quantidade, fornecedor, número da nota)
- [x] Toggle por item (usar código existente / solicitar cadastro)
- [x] Relação de códigos dos itens que usarão cadastro existente
- [x] Sugestão de TIPO e GRUPO pelo histórico da base
- [x] Saídas: copiar, CSV, TXT, e-mail

## Escopo das melhorias

### 1. Similaridade mínima de 70%

- [ ] Sugerir item cadastrado com **70% de similaridade ou mais**, tanto no XML quanto na digitação.
- [ ] Itens sem similar a 70% ou mais não são destacados e seguem direto para a solicitação.

Hoje: candidatos do XML a partir de 40%, "usar código" automático a partir de 85%, digitação manual a partir de 60%.

### 2. Leitura do XML

- [ ] Ler o campo **item** (`xProd`) e o campo **informação adicional do item** (`infAdProd`).
- [ ] Usar os dois na comparação de similaridade.
- [ ] Validar com XML real como o fornecedor preenche `infAdProd`.

### 3. Toggle USAR ITEM / CADASTRAR

- [ ] Item com similar: linha destacada, exibindo o cadastro similar (código, descrição, tipo, grupo, NCM).
- [ ] **USAR ITEM:** mostra qual é o cadastro similar e **elimina o item da lista de cadastro**.
- [ ] **CADASTRAR:** o item **permanece** na lista de cadastro.
- [ ] Valor inicial do toggle: a definir. Proposta: itens com similar começam como pendentes até o usuário escolher.

### 4. Relação de códigos (retorno ao solicitante)

- [ ] Para solicitações por XML, gerar a **relação dos itens que já têm cadastro**, com o código do sistema, para devolver ao solicitante.
- [ ] Não há coluna CODIGO SISTEMA na planilha de importação: o código só aparece na relação dos itens existentes.

### 5. Classificação (TIPO e GRUPO)

- [ ] TIPO: verificar o histórico da base.
- [ ] GRUPO: avaliar o histórico e consultar a internet; **validar** antes de fechar.
- [ ] Incluir as regras já definidas nas solicitações anteriores:

| Item | TIPO | GRUPO |
|---|---|---|
| Parafuso, porca, arruela | (histórico) | 0144 |
| Peças e produtos de máquinas (filtros, bicos, elementos filtrantes e peças de fabricantes de máquinas) | MM | 0165 (peças em geral) |
| Tinta spray, lixa | MC | 0144 |

- [ ] Marcas genéricas (ex.: rolamentos) são ignoradas na verificação de duplicidade e no cadastro.

### 6. NCM

- [ ] Se informado (XML ou solicitante) e **válido** (8 dígitos), usar como informado.
- [ ] Se **não informado ou inválido**, **executar consulta na internet** para achar o NCM correto do item e validar.

### 7. Planilha de importação

Colunas: `DESCRICAO`, `TIPO`, `UN` (sempre "UN"), `ARMAZEM` (sempre "01"), `GRUPO`, `NCM`.

### 8. Base de produtos

- [ ] A base (`mata010`) é **atualizada pelo responsável**. Não haverá campo de atualização para o usuário final.

### 9. Somente itens ativos

- [ ] A base do buscador contém apenas itens **ativos**: `Blq. de Tela` diferente de Sim (em branco conta como ativo). Itens bloqueados não são sugeridos.

### 10. Varredura de cadastros duplicados na base

- [ ] Varrer os itens ativos e gerar planilha com (a) grupos de descrição idêntica e (b) pares classificados: **Duplicado** (90% ou mais) e **Avaliar** (85% a menos de 90%); abaixo de 85% são itens diferentes. Indicar mesmo NCM.
- [ ] **Código de referência:** itens com o mesmo código de referência (ex.: RE546336) e sem conflito de medida, cor, tamanho ou lado são Duplicado, mesmo com descrições diferentes.
- [ ] Medidas equivalentes são normalizadas (`1.1/2` = `1 1/2`).
- [ ] Regras estritas para reduzir falsos positivos: mesmos números/medidas, mesmas letras soltas, mesma primeira palavra e **mesmos identificadores de variação** (cor, tamanho como MINI/MEDIO, lado, macho/fêmea). Itens que diferem nesses identificadores são produtos diferentes (ex.: FUSIVEL LAMINA MEDIO 15A x FUSIVEL LAMINA MINI 15A).
- [ ] A mesma regra vale na sugestão de similar do buscador (digitação e XML).
- [ ] Resultado serve para revisão humana.

## Fora do escopo

- Lançamento direto no Protheus.
- Histórico em ClickUp (etapa futura).

## Pendências

- Possível duplicidade: `ESPIGAO 1/2 X 3/8 FIXO MACHO` vs. código `003479`, aguardando confirmação.

## Critérios de aceite

- XML com item similar (70% ou mais) aparece destacado com o cadastro parecido e o toggle.
- Item marcado como **Usar item** sai da lista de cadastro e entra na relação de códigos.
- Item marcado como **Cadastrar** permanece na lista de cadastro.
- `infAdProd` é lido e influencia a similaridade.
- NCM ausente ou inválido dispara consulta do NCM correto; NCM válido informado é mantido.
- Regras de TIPO/GRUPO da tabela acima são aplicadas por padrão e podem ser ajustadas na tela.

## Ordem de entrega sugerida

1. Limiar de 70% e destaque no XML (itens 1 e 3)
2. Leitura de `infAdProd` (item 2)
3. Relação de códigos dos itens existentes (item 4)
4. Regras de TIPO/GRUPO e NCM (itens 5 e 6)
