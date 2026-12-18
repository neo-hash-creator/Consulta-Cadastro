# Melhorias no buscador de cadastro de produtos

> Escopo para issue/projeto. Atualizado em 17/12/2026.

## Contexto

O buscador atual consulta a base de produtos cadastrados no Protheus (`mata010`), compara itens solicitados com o que já existe e gera a tabela para importação de novos cadastros. Esta entrega melhora a conferência de similaridade, a leitura de XML de NF-e e as regras de classificação.

## Objetivo

A partir de uma solicitação (lista digitada ou XML de NF-e), identificar itens já cadastrados e gerar a planilha de importação somente com os itens que realmente precisam de cadastro.

## Fluxo

1. Receber a solicitação (texto ou XML de NF-e).
2. Conferir cadastro similar na base.
3. Para similares entre 85% e 90%, o usuário escolhe **Usar item** ou **Cadastrar**; acima de 90%, o sistema usa o cadastro mais similar automaticamente.
4. Gerar a planilha de cadastro com os itens que permanecem.
5. Gerar a relação de códigos dos itens que usarão cadastro existente.

## Já implementado (manter)

- [x] Consulta por descrição ou código
- [x] Similaridade por palavras ponderadas, ignorando marcas e comparando medidas/códigos
- [x] Importação de XML de NF-e (código, descrição, NCM, UN, quantidade, fornecedor, número da nota)
- [x] Toggle por item (usar código existente / solicitar cadastro)
- [x] Relação de códigos dos itens que usarão cadastro existente
- [x] Sugestão de TIPO e GRUPO pelo histórico da base
- [x] Saídas: copiar, CSV, TXT, e-mail

## Escopo das melhorias

### 1. Similaridade mínima de 85%

- [x] Sugerir item cadastrado com **85% de similaridade ou mais**, tanto no XML quanto na digitação.
- [x] Itens sem similar a 85% ou mais não são destacados e seguem direto para a solicitação.

Agora: abaixo de 85% não há sugestão; de 85% até 90% o usuário confirma; acima de 90% o melhor cadastro existente é selecionado automaticamente.

### 2. Leitura do XML

- [x] Ler xProd e infAdProd, combiná-los na descrição e retirar marcas reconhecidas.
- [x] Usar os dois na comparação de similaridade.
- [ ] Validar com XML real como o fornecedor preenche `infAdProd`.

### 3. Toggle USAR ITEM / CADASTRAR

- [x] Item com similar: linha destacada, exibindo o cadastro similar (código, descrição, tipo, grupo, NCM).
- [x] **USAR ITEM:** mostra qual é o cadastro similar e **elimina o item da lista de cadastro**.
- [x] **CADASTRAR:** o item **permanece** na lista de cadastro.
- [x] Acima de 90%, usar automaticamente o melhor cadastro; de 85% até 90%, deixar pendente para escolha; sem candidato a 85%, seguir para solicitação.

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

- [x] Marcas reconhecidas na lista BRANDS são ignoradas na comparação e removidas da descrição consolidada.

### 6. NCM

NCM é um dado auxiliar: não valida correspondência nem aciona consulta automática. Se informado, permanece na saída.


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

- XML com item similar (85% ou mais) aparece destacado com o cadastro parecido e o toggle.
- Item marcado como **Usar item** sai da lista de cadastro e entra na relação de códigos.
- Item marcado como **Cadastrar** permanece na lista de cadastro.
- xProd e infAdProd são combinados na descrição; marcas reconhecidas são removidas antes da comparação e do cadastro.
- NCM não é validado nem usado para decidir se o produto existe; se informado, é mantido como dado auxiliar.
- Regras de TIPO/GRUPO da tabela acima são aplicadas por padrão e podem ser ajustadas na tela.

## Ordem de entrega sugerida

1. Limiar de 85% e destaque no XML (itens 1 e 3)
2. Leitura de `infAdProd` (item 2)
3. Relação de códigos dos itens existentes (item 4)
4. Regras de TIPO/GRUPO e NCM (itens 5 e 6)
