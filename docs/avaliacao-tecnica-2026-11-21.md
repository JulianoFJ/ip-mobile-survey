# Avaliação técnica e plano de evolução do ip-mobile-survey

**Data de consolidação:** 21 de novembro de 2026
**Escopo:** maturidade técnica, precisão geométrica, rastreabilidade, revisão humana, reprodutibilidade e conclusão do fluxo de inspeção.
**Origem:** avaliação fornecida pelo responsável pelo projeto na conversa, consolidada e ampliada com recomendações e critérios de aceite.

> Cópia versionada em 03/12/2026, sem alterar o conteúdo (os links para o código viraram caminhos). O plano que deriva dela está na §18 da [especificação](especificacao.md).
>
> Este documento registra a avaliação recebida. Não constitui uma nova auditoria do estado atual do repositório. Os números, defeitos reproduzidos e resultados de testes abaixo pertencem à avaliação original; não foram novamente medidos nesta consolidação. Há alterações locais em andamento, portanto alguns achados podem já estar parcialmente tratados. Antes de encerrar uma ação, verificar o código vigente e registrar a evidência correspondente.

## 1. Síntese executiva

O projeto tem uma boa base técnica e uma direção útil, mas a avaliação o posiciona como um protótipo de pesquisa com demonstração funcional. A arquitetura, o cuidado com geometria e a combinação entre imagens, cadastro e mapas justificam continuar o investimento.

A principal lacuna é transformar resultados plausíveis em resultados verificáveis e rastreáveis. Um atributo preenchido, uma distribuição aparentemente coerente ou um detector com score alto não demonstram que uma medida corresponde à realidade de campo.

Para evoluir para uma ferramenta confiável de levantamento, o projeto precisa demonstrar simultaneamente:

1. **Precisão:** comparação com medidas independentes e erro conhecido por atributo.
2. **Rastreabilidade:** identificação das observações, fontes, parâmetros e decisões que sustentam cada resultado.
3. **Consistência da revisão:** rejeições e correções humanas refletidas nos atributos derivados e nas exportações.
4. **Reprodutibilidade:** processamento identificado e cache compatível com entradas, configuração, código e modelos.
5. **Conclusão operacional:** uma inspeção pequena que possa ser importada, processada, revisada, persistida e exportada.
6. **Identidade dos ativos:** distinção entre detecções, observações repetidas, postes únicos e pontos de iluminação.

O próximo marco deve ser uma inspeção pequena, correta, auditável e útil ao analista. Ampliar o catálogo de atributos e a escala antes disso aumenta a quantidade de resultados sem necessariamente aumentar sua confiabilidade.

## 2. Base de evidências e limites desta avaliação

### 2.1 Material informado

O conjunto local de demonstração descrito na avaliação contém:

| Indicador | Quantidade informada |
|---|---:|
| Panoramas | 68 |
| Cidades | 17 |
| Detecções | 1.162 |

Esse material permite iniciar uma avaliação sistemática de comportamento e cobertura. Entretanto, variedade de imagens não substitui referência independente de campo: os panoramas só poderão sustentar um benchmark de precisão quando houver medidas de referência compatíveis e rastreáveis.

### 2.2 Limitações declaradas na avaliação original

- A interface foi revisada pelo código e pelo build; a restrição do ambiente impediu abrir o servidor local.
- Não houve validação visual das telas.
- Não foi executada uma nova inferência dos modelos.
- Não foi certificada a precisão de campo.
- Não foi certificada conformidade normativa.
- A revisão original informou que não alterou o código.

Nesta consolidação foi criado somente este documento. As recomendações abaixo não significam que as funcionalidades propostas já estejam implementadas.

### 2.3 Como interpretar as afirmações

- **Achado informado:** comportamento, evidência ou limitação descritos na avaliação original.
- **Risco:** consequência possível do achado; não representa necessariamente um incidente já observado.
- **Recomendação:** mudança proposta para reduzir o risco.
- **Critério de aceite:** evidência sugerida para considerar uma mudança concluída.

As referências a linhas de código são as da avaliação original e podem mudar conforme o projeto evolui.

## 3. Pontos fortes que devem ser preservados

### 3.1 Separação de responsabilidades

Domínio, casos de uso e adaptadores apresentam responsabilidades claras, com verificação automatizada das regras de dependência. Essa estrutura favorece a introdução de novos fluxos sem obrigar a lógica de negócio a depender diretamente de serviços externos ou da interface.

A evolução deve preservar essa separação, especialmente ao retirar regras importantes dos scripts e conectá-las à API.

### 3.2 Geometria e testes

Há cuidado com projeções, costura de panoramas, detecções cortadas e testes de propriedade. Esses aspectos são relevantes porque erros nas bordas, nas unidades ou nas transformações de coordenadas podem contaminar muitos resultados sem produzir uma falha visível de execução.

Os testes existentes são uma boa base para testar novas regras de identidade, agrupamento, invalidação e propagação de revisão.

### 3.3 Transparência sobre limitações

A documentação reconhece dificuldades relacionadas a chão plano, oclusões e associação com o cadastro. A decisão de adiar o casamento poste a poste quando os resultados não sustentavam seu uso demonstra uma postura adequada diante das evidências.

Essa transparência precisa aparecer também no produto: uma estimativa com hipótese forte não deve parecer equivalente a uma medida validada.

### 3.4 Fusão de fontes por atributo

A escolha entre imagem, cadastro ou mapa por atributo, preservando candidatos e sinalizando divergências, é uma das contribuições mais úteis do projeto.

A evolução deve manter os candidatos, os motivos da escolha e a procedência. Uma escolha final sem histórico eliminaria parte importante do valor dessa abordagem.

### 3.5 Vínculo com a entrega do analista

O contrato da planilha B–AW fornece uma entrega concreta. A preocupação com o uso real ajuda a orientar prioridades: um campo só agrega valor quando sua definição, unidade, origem e limitações são compreendidas por quem recebe a planilha.

## 4. Precisão de campo: principal lacuna de validação

**Prioridade: alta.**

### 4.1 Achado informado

Os testes mostram que os algoritmos seguem as regras programadas. Não demonstram, por si só, que uma largura calculada de 8 metros corresponde à largura real da rua.

Nas evidências examinadas foram encontradas contagens de campos preenchidos, medianas e avaliações qualitativas, mas não um benchmark completo com medidas independentes e erros por atributo.

### 4.2 Hipóteses que precisam ser verificadas por campanha

| Hipótese | Consequência a investigar |
|---|---|
| Chão plano para estimar distância e altura | Declividade e desníveis podem produzir erro sistemático |
| Altura global de câmera, com padrão de 1,90 m no exportador | Diferenças de montagem podem alterar a escala das estimativas |
| Orientação padrão associada ao modelo da câmera | A montagem física não é uma propriedade fixa de toda GoPro Max |
| Braço aproximadamente transversal à via | Outras orientações podem distorcer a interpretação da projeção |
| Número de faixas estimado por largura dividida por 3,3 m | Uma aproximação geométrica pode não representar a configuração real da via |

Essas hipóteses podem ser úteis como primeira aproximação, desde que estejam explícitas e tenham seu impacto avaliado. Parâmetros de montagem devem pertencer à campanha ou à captura, conforme a variabilidade observada.

### 4.3 Benchmark recomendado

Começar por altura, largura, vão e posição em um trecho real. Definir o significado de cada grandeza antes da coleta: altura do poste e altura de instalação não são necessariamente a mesma medida; largura da pista e largura total da via também não são intercambiáveis.

Para cada referência, registrar:

- Identificador do ativo ou trecho e vínculo inequívoco com as capturas.
- Atributo, valor e unidade.
- Método e instrumento utilizados, com incerteza conhecida ou estimada.
- Data, responsável e condições relevantes da medição.
- Evidência de localização e associação ao objeto avaliado.
- Diferença temporal entre captura e medição, incluindo mudanças conhecidas no local.

A referência precisa ser independente do resultado avaliado. Cadastro e mapa podem ser fontes úteis, mas não devem ser tratados automaticamente como verdade de campo, especialmente se já participam da fusão avaliada.

### 4.4 Métricas recomendadas

| Métrica | Objetivo |
|---|---|
| Erro assinado e viés médio | Identificar tendência de superestimar ou subestimar |
| Erro absoluto médio e mediano | Expressar a magnitude típica do erro |
| RMSE | Evidenciar maior influência dos erros grandes |
| Percentil 90 ou 95 do erro absoluto | Expor o comportamento da cauda da distribuição |
| Cobertura | Medir a fração dos casos elegíveis com resultado utilizável |
| Fração dentro da tolerância | Relacionar desempenho ao requisito do levantamento |
| Falhas e abstenções por motivo | Separar impossibilidade de medir de erro numérico |

Para posição, usar erro horizontal em sistema métrico adequado. Para atributos categóricos, como configuração de posteação, usar métricas de classificação e análise das confusões; métricas de distância não se aplicam a esses campos.

Dividir os resultados por condições relevantes, como declividade, distância ao objeto, oclusão, orientação e campanha. Reportar o tamanho das amostras e a incerteza das estimativas. Observações repetidas do mesmo ativo não devem ser tratadas como evidências independentes.

Separar dados de calibração e avaliação por ativo, trecho ou campanha para evitar que imagens quase idênticas apareçam nos dois conjuntos.

### 4.5 Critérios de aceite propostos

- Existe um conjunto de referências independente, versionado e rastreável.
- A definição de cada atributo e de sua tolerância foi acordada antes da avaliação final.
- O relatório apresenta erro, cobertura, falhas e tamanho de amostra por atributo.
- O método pode se abster quando não há evidência suficiente.
- Os parâmetros de câmera e montagem utilizados estão registrados por campanha ou captura.
- A aprovação se baseia na finalidade do levantamento, sem inventar limites normativos ou tolerâncias sem respaldo.

**Referências:** estimativa pelo chão (`src/ipsurvey/domain/detection/ground.py`); avaliação de seção transversal (`scripts/eval_cross_section.py`), linha 56 na avaliação original.

## 5. Propagação da revisão humana

**Prioridade: alta.**

### 5.1 Achado informado

O relatório exclui postes rejeitados de algumas contagens e do CSV, mas a tabela de atributos da via continua utilizando valores calculados anteriormente. Rejeitar uma luminária também não recalcula sua contribuição.

Assim, um objeto rejeitado pode continuar influenciando espaçamento, posteação, altura de instalação ou projeção do braço.

### 5.2 Risco

O analista pode concluir que corrigiu o levantamento enquanto os valores derivados continuam representando evidências descartadas. A interface, o relatório e a planilha podem apresentar estados inconsistentes da mesma inspeção.

### 5.3 Solução recomendada

Vincular cada resultado às observações que participaram de seu cálculo. Ao receber uma revisão, identificar os resultados afetados e aplicar uma política explícita:

1. Recalcular automaticamente quando houver suporte e evidência suficientes.
2. Marcar como desatualizado quando o recálculo não puder ser imediato.
3. Tornar indisponível quando a evidência restante não sustentar a medida.

O simples ajuste das contagens não resolve a dependência dos atributos derivados. A revisão deve ser considerada na mesma lógica que prepara a exportação.

Estados sugeridos para um resultado: válido, pendente de recálculo, indisponível e substituído. Esses estados são uma proposta de modelagem, não a descrição de um contrato já existente.

### 5.4 Critérios de aceite propostos

- Rejeitar um poste afeta todos os atributos que dependem dele.
- Rejeitar uma luminária invalida ou recalcula apenas os resultados relacionados.
- Desfazer uma decisão produz resultados consistentes com o conjunto de evidências novamente aceito.
- Resultados sem dependência do objeto revisado permanecem válidos.
- Exportações identificam a revisão utilizada e não apresentam resultados desatualizados como válidos.
- Testes cobrem rejeição, reversão, ausência de evidência e atualização do relatório e da exportação.

**Referência:** relatório da inspeção (`web/src/app/(portal)/inspecao/[id]/relatorio/page.tsx`), linha 145 na avaliação original.

## 6. Identidade das detecções e histórico de revisão

**Prioridade: alta.**

### 6.1 Achado informado

O identificador de uma detecção é formado pelo prefixo da captura e pela posição na lista. As decisões ficam no navegador, vinculadas à campanha e a esse identificador.

Se um detector, filtro ou ordenação mudar, a mesma posição pode passar a representar outro objeto. Uma revisão antiga pode então ser aplicada silenciosamente à detecção errada.

### 6.2 Solução recomendada

Separar quatro identidades:

| Entidade | Função |
|---|---|
| Captura | Identificar a aquisição e seu conteúdo |
| Execução de processamento | Identificar entradas, configuração, modelos e código |
| Observação ou detecção | Identificar um resultado imutável dentro de uma execução |
| Ativo físico | Consolidar observações consideradas pertencentes ao mesmo objeto real |

A identidade de uma detecção não deve depender de sua posição numa lista mutável. Um hash de geometria também não resolve sozinho a identidade entre execuções: caixas podem variar legitimamente após reprocessamento.

Uma opção é persistir identificadores imutáveis de observações associados à execução. A transferência de decisões entre execuções deve ocorrer por correspondência explícita, com evidências e tratamento de ambiguidades. Sem correspondência confiável, a decisão permanece ligada à observação antiga e a nova observação exige revisão.

### 6.3 Persistência e auditoria

O armazenamento local pode servir à demonstração, mas não oferece, por si só, histórico compartilhado, autoria e recuperação centralizada.

Registrar eventos de revisão com identificador, observação, execução, decisão, autor, data e motivo quando aplicável. Preservar reversões e substituições em vez de apagar o histórico. Definir também como o sistema detecta revisões simultâneas conflitantes.

### 6.4 Critérios de aceite propostos

- Reordenar as detecções não altera a associação de decisões existentes.
- Reprocessar não reaplica silenciosamente decisões sobre novos objetos.
- A migração entre execuções é explícita, auditável e trata ambiguidades.
- As decisões podem ser recuperadas em outra sessão ou dispositivo autorizado.
- A exportação identifica o estado da revisão utilizado.
- Decisões legadas baseadas em índices são tratadas como potencialmente ambíguas, sem conversão automática que suponha correspondência inexistente.

**Referências:** exportador da demonstração (`scripts/export_web_demo.py`), linha 196; armazenamento das revisões (`web/src/dados/revisao.ts`), linha 20, na avaliação original.

## 7. Reprodutibilidade e invalidação de cache

**Prioridade: alta.**

### 7.1 Achado informado

Os scripts reutilizam resultados quando o arquivo de cache existe, sem verificar conjuntamente código, imagem de entrada, configuração das vistas, parâmetros e revisão dos pesos.

A presença de um arquivo não comprova que ele corresponde ao processamento solicitado. Uma mudança relevante pode ficar oculta pelo reaproveitamento de resultados antigos.

### 7.2 Manifesto recomendado

Cada execução deve ter identidade própria e um manifesto com, no mínimo:

- Versão do esquema do manifesto e identificador da execução.
- Identificadores e hashes das imagens de entrada.
- Revisão do código; se houver alterações locais, identificação adicional do conteúdo executado.
- Configuração normalizada de vistas, projeções, filtros e limiares.
- Modelo, revisão dos pesos e identificador verificável do artefato.
- Parâmetros de câmera, montagem e calibração.
- Versões relevantes de dependências e ambiente de execução.
- Sementes e opções de determinismo quando aplicáveis.
- Fontes externas, consultas, datas e referência aos dados efetivamente utilizados.
- Artefatos produzidos, seus hashes e relações de dependência.
- Avisos, falhas parciais e motivos de abstenção.

A identidade da execução e a chave de cache têm funções diferentes. Execuções distintas podem reutilizar um mesmo artefato válido; a chave deve representar os insumos que determinam aquele artefato, sem incorporar campos voláteis desnecessários.

### 7.3 Política recomendada

Calcular uma assinatura por etapa a partir de entradas e parâmetros relevantes. Reutilizar o cache somente quando a assinatura e a integridade do artefato forem compatíveis. Registrar o motivo da reutilização ou recomputação.

Resultados antigos sem manifesto devem ser identificados como legado não verificado ou recomputados. Para fontes mutáveis, registrar a versão ou preservar o recorte utilizado quando permitido.

### 7.4 Critérios de aceite propostos

- Alterar imagem, pesos, parâmetros geométricos ou configuração relevante invalida a etapa correspondente.
- Entradas equivalentes reutilizam resultados compatíveis.
- Cache corrompido ou incompleto não é aceito silenciosamente.
- Cada resultado exportado pode ser relacionado a uma execução e ao seu manifesto.
- Está documentado se a reprodução esperada é exata ou sujeita a uma tolerância numérica definida.

**Referências:** avaliação do detector (`scripts/eval_zero_shot.py`), linha 55; avaliação de seção transversal (`scripts/eval_cross_section.py`), linha 139, na avaliação original.

## 8. Problemas concretos nos contratos geométricos

### 8.1 Agrupamento de postes por células arredondadas

**Achado informado:** dois pontos separados por aproximadamente 1 centímetro foram classificados como dois postes, apesar de uma tolerância declarada de 50 centímetros. A função utiliza células arredondadas; pontos próximos em lados diferentes da fronteira não se juntam.

**Impacto possível:** alteração da contagem de postes, da quantidade de luminárias por poste e das estatísticas derivadas do cadastro.

**Recomendação:** definir o agrupamento por distância métrica real. Uma grade pode acelerar a busca, desde que também sejam examinadas as células vizinhas e a decisão final utilize a distância.

É necessário definir o significado da tolerância. Em componentes conectados, A pode se unir a C por meio de B, mesmo que A e C estejam além da tolerância. Se isso não for aceitável, será preciso um critério de diâmetro máximo ou distância a um representante. Essa decisão pertence ao contrato de domínio.

**Critérios de aceite propostos:**

- Pontos a 1 centímetro em lados opostos de uma célula são agrupados conforme a tolerância.
- Casos imediatamente abaixo, iguais e acima de 50 centímetros têm comportamento definido.
- O resultado é determinístico e não depende da ordem dos pontos.
- Cadeias de proximidade obedecem à regra de agrupamento documentada.
- O cálculo utiliza CRS e unidades compatíveis com a tolerância em metros.

**Referência:** cadastro no domínio (`src/ipsurvey/domain/cadastre.py`), linha 56 na avaliação original.

### 8.2 CRS geográfico aceito em um contrato métrico

**Achado informado:** `ProjectedPoint` aceita `EPSG:4326`, embora prometa coordenadas em metros. Uma diferença de um grau retornou distância `1.0`, apresentada pelo contrato como metros.

**Impacto possível:** distâncias numericamente válidas, mas dimensionalmente incorretas, contaminando agrupamento, associação e geometria.

**Recomendação:** validar o tipo do sistema de referência e as unidades dos eixos, além da sintaxe `EPSG:número`. Um CRS projetado também pode usar unidades diferentes de metros. Rejeitar entradas incompatíveis ou convertê-las explicitamente antes de construir o objeto métrico.

A implementação deve respeitar a arquitetura: a validação pode usar uma porta, ocorrer na fronteira de entrada ou apoiar-se num conjunto explícito de referências admitidas, sem introduzir dependências indevidas no domínio.

**Critérios de aceite propostos:**

- `EPSG:4326` não é aceito como coordenada cartesiana métrica.
- CRS projetado com unidade não métrica é rejeitado ou convertido explicitamente.
- Distâncias entre pontos de sistemas diferentes exigem transformação explícita.
- Testes verificam unidades e sistemas, além do formato do identificador.

**Referência:** modelos geométricos centrais (`src/ipsurvey/domain/models/core.py`), linha 25 na avaliação original.

## 9. Conclusão do fluxo operacional de inspeção

### 9.1 Achado informado

A API implementada expõe apenas `/health`. A interface lê JSONs estáticos. Ingestão, processamento pelo servidor, persistência e exportação integrada ainda não estão conectados. As pastas de migrações e fluxos permanecem praticamente vazias segundo a avaliação original.

A demonstração permite explorar resultados, mas não comprova o ciclo completo de uma inspeção operacional.

### 9.2 Fluxo mínimo recomendado

1. Criar uma campanha com parâmetros de aquisição explícitos.
2. Importar capturas e validar arquivos, metadados e vínculos.
3. Iniciar uma execução com manifesto e acompanhamento de estado.
4. Persistir observações, resultados, candidatos e procedência.
5. Revisar objetos e atributos com histórico recuperável.
6. Recalcular ou invalidar resultados afetados.
7. Consolidar os ativos necessários à entrega.
8. Exportar uma versão identificada segundo o contrato B–AW.
9. Reabrir a inspeção e recuperar o mesmo estado e sua trilha de auditoria.

Prever falhas parciais, repetição de requisições, retomada e prevenção de duplicação. Isso pode ser demonstrado em uma campanha pequena antes de uma arquitetura de processamento em grande escala.

### 9.3 Critérios de aceite propostos

- O percurso completo funciona sem edição manual de JSONs intermediários.
- Reiniciar a aplicação não perde decisões nem resultados persistidos.
- Repetir uma operação de importação ou processamento tem comportamento definido e não duplica entidades indevidamente.
- Falhas deixam estado e motivo visíveis.
- Relatório e planilha refletem a mesma execução e revisão.
- Há uma demonstração reproduzível com dados de teste e um piloto real separado.

**Referências:** API (`src/ipsurvey/api/main.py`); acesso aos dados web (`web/src/dados/api.ts`).

## 10. Detecções, postes únicos e pontos de iluminação

Parte relevante dos resultados atuais é calculada por panorama ou trecho, enquanto a entrega desejada é um registro por ponto de iluminação pública. Sem associação entre capturas, o mesmo ativo pode aparecer várias vezes na contagem de “postes levantados”.

Adotar terminologia explícita:

| Termo | Definição proposta |
|---|---|
| Detecção | Saída de um detector em uma imagem ou vista |
| Observação | Evidência de um objeto em uma captura e execução |
| Poste único | Ativo físico consolidado a partir de uma ou mais observações |
| Luminária | Equipamento associado ao suporte, quando identificado |
| Ponto de IP | Unidade de entrega definida pelo contrato do levantamento |
| Trecho ou vão | Relação espacial com definição própria e limites identificados |

A definição de ponto de IP deve ser alinhada ao contrato B–AW; não se deve presumir uma equivalência universal entre poste, luminária e ponto.

A consolidação deve preservar as observações originais, registrar os motivos da associação e permitir desfazer uniões incorretas. Casos ambíguos precisam permanecer identificados, sem gerar uma falsa certeza de identidade.

**Critérios de aceite propostos:** um ativo visto em várias capturas pode ser consolidado sem perder evidências; ativos próximos não são fundidos apenas por proximidade; as contagens informam sua unidade; cada linha exportada permite recuperar as observações e decisões que a sustentam.

## 11. Qualidade automatizada e lacunas de cobertura

### 11.1 Resultados informados na avaliação original

| Verificação | Resultado informado |
|---|---|
| Testes Python | 153 passaram |
| Cobertura Python | 91% |
| Lint e formatação | Passaram |
| Tipagem do domínio e aplicação | Passou |
| Contratos de arquitetura | 4 passaram |
| Testes web | 8 passaram |
| Tipagem e build web | Passaram |
| Build da documentação | Passou, com avisos de links internos |

Esses resultados não foram reexecutados para produzir este documento.

### 11.2 Limitações de interpretação

A cobertura descrita é concentrada no núcleo. Na avaliação original, os adaptadores BDGD e Overpass estavam com 0% de cobertura e a pasta de testes de integração estava vazia. Os oito testes web cobriam geometria, sem validar o fluxo de revisão.

Há lógica importante em `scripts/`, fora da cobertura apresentada de `src/`. Portanto, 91% de cobertura não equivale a 91% do fluxo completo validado. Um build aprovado também não demonstra que as telas são utilizáveis ou que suas interações estão corretas.

### 11.3 Ampliação orientada a risco

Priorizar testes que provem comportamentos relevantes:

- Regressões dos dois contratos geométricos descritos.
- Identidade de detecções diante de reordenação e reprocessamento.
- Propagação de rejeição e reversão até a exportação.
- Assinatura, invalidação e integridade do cache.
- Contratos dos adaptadores com respostas representativas, campos ausentes e falhas.
- Integração de importação, persistência, revisão e exportação.
- Validação visual do fluxo web em ambiente que permita abrir a aplicação.

Separar testes determinísticos com dados controlados de verificações contra serviços reais. Não tornar a suíte básica dependente da disponibilidade ou mutabilidade de serviços externos.

## 12. Exportador da demonstração e arquitetura de aplicação

O exportador concentra consulta a fontes, associação de vias, geometria, fusão de atributos e montagem do contrato web. Essa concentração dificulta testar o fluxo como unidade de negócio e favorece diferenças futuras entre execução por script e execução pela API.

A recomendação é extrair um caso de uso de preparação dos resultados de inspeção, com entradas e saídas explícitas. O script deve cuidar dos argumentos e arquivos; a API deve cuidar do transporte e acompanhamento; ambos devem chamar a mesma lógica de aplicação.

Preservar cálculos puros no domínio e acesso externo nos adaptadores. A extração deve permitir testar o fluxo com fontes controladas, propagando identidade de execução, dependências dos resultados e estados de revisão.

**Critérios de aceite propostos:** a mesma entrada e configuração produzem resultados equivalentes pelos diferentes pontos de entrada; a fusão e a derivação não ficam duplicadas; o contrato web tem versão; um teste de aplicação exercita o fluxo sem depender de rede ou inferência pesada.

## 13. Significado da confiança e apresentação dos resultados

Score do detector, divergência entre fontes e confiança da medida são informações distintas.

| Informação | O que pode indicar | O que não comprova sozinha |
|---|---|---|
| Score do detector | Evidência do modelo para uma classe | Precisão de altura, largura ou posição |
| Concordância entre fontes | Compatibilidade entre valores disponíveis | Correção, sobretudo se as fontes compartilham origem |
| Qualidade geométrica | Adequação de condições e restrições do cálculo | Erro real sem validação independente |
| Incerteza ou confiança calibrada | Desempenho esperado sob condições avaliadas | Validade fora das condições de calibração |
| Revisão humana | Decisão registrada por um analista | Medição independente quando não houve verificação em campo |

A avaliação informa que a ausência de confiança na planilha não recebe o destaque reservado à baixa confiança. Um campo sem avaliação pode assim parecer mais seguro do que realmente é.

Recomenda-se separar valor, origem, método, estado de validação e incerteza disponível. Distinguir “não avaliado”, “baixa confiança”, “indisponível” e “desatualizado”. Não converter automaticamente score de detecção em precisão métrica nem atribuir percentuais de confiança sem calibração.

**Critérios de aceite propostos:** campos sem avaliação são identificáveis; a legenda explica os estados; exportações preservam a semântica; o analista consegue distinguir uma estimativa, uma informação cadastral e uma medida verificada.

## 14. Documentação e coerência com a implementação

A documentação é detalhada, mas a avaliação aponta divergências: README ainda em “Sprint 0”, escolhas substituídas mantidas na especificação e comentários descrevendo estados anteriores.

Revisar a documentação após consolidar o comportamento atual, distinguindo:

- Funcionalidades implementadas e verificadas.
- Recursos disponíveis apenas na demonstração.
- Hipóteses e limitações conhecidas.
- Funcionalidades planejadas.
- Decisões substituídas e o motivo da mudança, quando isso ajudar a compreender o sistema.

Atualizar o README, a especificação, as descrições de confiança, o contrato de exportação e os links internos. A documentação deve permitir que um novo colaborador entenda o estágio real do projeto sem inferi-lo a partir de diretórios vazios ou de promessas futuras.

## 15. Plano de trabalho recomendado

As etapas abaixo representam uma ordem sugerida, sem estimativas de prazo ou esforço. A definição do benchmark pode começar enquanto as correções de rastreabilidade são implementadas; a avaliação final deve usar uma versão identificada do processamento.

### Etapa 1 — Corrigir contratos e estabelecer rastreabilidade

**Entregas:** correções de agrupamento e CRS; identidade das observações e execuções; vínculo entre resultados e evidências; propagação da revisão; manifesto e política de cache.

**Condição de saída:** rejeitar um objeto, reordenar detecções ou reprocessar uma campanha não produz associação silenciosamente incorreta nem atributo derivado apresentado como atual sem sustentação.

### Etapa 2 — Demonstrar precisão com benchmark independente

**Entregas:** protocolo de campo; referências versionadas; separação entre calibração e avaliação; relatório de erro e cobertura por atributo; limites de uso documentados.

**Condição de saída:** é possível responder quanto o método erra, em quais condições e em quantos casos consegue fornecer um resultado utilizável.

### Etapa 3 — Completar uma inspeção pequena de ponta a ponta

**Entregas:** importação, processamento, persistência, revisão, recálculo e exportação integrados; estados de falha e retomada; histórico recuperável.

**Condição de saída:** uma inspeção pode ser concluída e reaberta com resultados e decisões preservados, sem montagem manual dos artefatos intermediários.

### Etapa 4 — Consolidar ativos e alinhar a entrega B–AW

**Entregas:** associação entre capturas; tratamento de ambiguidades; contagens por unidade correta; vínculo entre linha de planilha, ativo, observações e revisão.

**Condição de saída:** a entrega não confunde observações repetidas com ativos únicos e cada registro tem definição contratual e procedência recuperável.

### Etapa 5 — Ampliar automação e escala

**Entregas:** novos atributos e fontes conforme benefício demonstrado; otimização de processamento; expansão de campanhas e de condições avaliadas.

**Condição de saída:** aumentos de volume ou automação preservam o desempenho e a rastreabilidade demonstrados no piloto.

## 16. Backlog resumido com evidências de conclusão

Todos os itens abaixo são propostas a verificar contra o estado atual; esta tabela não afirma que estejam integralmente pendentes.

| ID | Ação | Prioridade | Evidência esperada |
|---|---|---|---|
| GEO-01 | Corrigir agrupamento por distância | Alta | Regressões de fronteira, tolerância e ordem |
| GEO-02 | Garantir CRS e unidades métricas | Alta | Rejeição ou conversão de referências incompatíveis |
| REV-01 | Estabelecer identidade imutável das observações | Alta | Reordenação e reprocessamento sem troca de decisões |
| REV-02 | Propagar revisões aos atributos derivados | Alta | Rejeição e reversão verificadas até a exportação |
| REV-03 | Persistir histórico compartilhado de revisão | Alta | Recuperação, autoria e tratamento de conflitos |
| REP-01 | Criar manifesto de processamento | Alta | Resultado relacionado a entradas e versões |
| REP-02 | Validar cache por assinatura e integridade | Alta | Mudanças relevantes provocam recomputação |
| VAL-01 | Definir protocolo independente de campo | Alta | Referências, atributos e tolerâncias acordados |
| VAL-02 | Publicar benchmark por atributo | Alta | Erro, cobertura, falhas e amostras reportados |
| APP-01 | Extrair caso de uso do exportador | Alta, como suporte à integração | Fluxo testável e compartilhado entre script e API |
| OPS-01 | Integrar inspeção de ponta a ponta | Alta, após fundações | Campanha concluída e reaberta com histórico |
| AST-01 | Consolidar observações em ativos únicos | Alta para entrega por ativo | Associações auditáveis e ambiguidades visíveis |
| XLS-01 | Validar a entrega segundo B–AW | Alta para entrega operacional | Campos, unidades, estados e procedência coerentes |
| QUA-01 | Cobrir adaptadores e integrações críticas | Transversal | Testes dos contratos e falhas relevantes |
| UX-01 | Validar visualmente o fluxo de revisão | Transversal | Verificação das telas e interações reais |
| DOC-01 | Atualizar documentação e links | Transversal | Descrição consistente do estado implementado |
| CONF-01 | Separar score, confiança e validação | Alta para interpretação da entrega | Semântica explícita na interface e na planilha |

## 17. Critério global para considerar o piloto confiável

O piloto estará suficientemente fundamentado para uma decisão de adoção limitada quando houver evidências de que:

- [ ] As medidas prioritárias foram comparadas com referências independentes.
- [ ] Tolerâncias, cobertura mínima e condições de uso foram acordadas e avaliadas.
- [ ] As hipóteses de aquisição e geometria estão registradas por campanha ou captura.
- [ ] Cada resultado tem fonte, método, execução e dependências recuperáveis.
- [ ] Revisões afetam corretamente os resultados e a exportação.
- [ ] Reprocessamentos não transferem decisões para objetos sem correspondência verificada.
- [ ] O cache só reutiliza artefatos compatíveis e íntegros.
- [ ] Decisões e resultados sobrevivem ao encerramento da sessão.
- [ ] Detecções, ativos únicos e pontos de IP têm contagens e definições distintas.
- [ ] O contrato B–AW foi validado com a entrega do piloto.
- [ ] A inspeção completa foi exercitada, incluindo falha e recuperação.
- [ ] A interface foi verificada visualmente.
- [ ] Limitações e ausência de avaliação estão visíveis para o analista.

O atendimento desses critérios sustenta o uso dentro do escopo avaliado. Não equivale, por si só, a certificação normativa ou a validação para qualquer campanha, equipamento ou condição de aquisição.

## 18. Decisões que precisam ser registradas durante a execução

1. Qual é a definição operacional de cada atributo e de um ponto de IP no contrato B–AW?
2. Quais tolerâncias e coberturas mínimas atendem à finalidade do levantamento?
3. Quais parâmetros de montagem são fixos por campanha e quais variam por captura?
4. Qual regra de agrupamento representa corretamente a tolerância entre pontos cadastrais?
5. Como serão persistidas e auditadas as revisões, incluindo conflitos?
6. Quando uma decisão pode ser transferida entre execuções e quando exige nova revisão?
7. Quais estados impedem a exportação final e quais podem ser exportados com sinalização explícita?
8. Qual nível de reprodução é exigido: identidade exata ou equivalência dentro de tolerância?
9. Como serão preservados os dados externos necessários para reproduzir a fusão?
10. Quem aceita a entrega do piloto e com quais evidências?

Essas decisões devem acompanhar o trabalho técnico. A prioridade é demonstrar uma inspeção pequena que produza uma entrega correta, rastreável e útil, aproveitando a arquitetura existente e a combinação de imagem, cadastro e revisão humana.
