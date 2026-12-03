# 0009: Vídeo 360° de câmera comum como entrada principal

- **Status:** aceita
- **Data:** 2026-12-03

## Contexto

A especificação v0.1 parte de uma captura com GNSS RTK e, se possível, LiDAR (§1.1, §6.3, §19). O que foi construído até aqui (#16 a #29) usa fotos 360° soltas do Panoramax, com mediana de 13,9 m entre fotos vizinhas. Nessas condições a triangulação melhora pouco (−14% no erro de rumo): os raios ficam quase paralelos, o GPS da câmera treme, e postes sem o pé visível ficam de fora ([triangulação](../algorithms/triangulacao.md)).

A referência de produto é o Street Census (Robotictech). Ele usa uma câmera 360° de consumo com GPS, um bastão e um celular, por menos de R$ 5 mil, preso a carro, moto ou feito a pé. A câmera grava **vídeo** a até 40 km/h, sem RTK e sem LiDAR. A nuvem detecta, mede e georreferencia, e a entrega é mapa, KMZ, PDF e XLSX. Isso mostra que o mercado aceita esse equipamento e esse fluxo.

A câmera disponível na Houer é uma **Insta360 X3**. Ela não tem GPS interno: a posição vem do celular, pelo aplicativo da Insta360, ou do controle remoto com GPS, e fica gravada no `.insv`. O `.insv` guarda as duas lentes olho de peixe, e para virar equirretangular precisa ser costurado no Insta360 Studio, que é proprietário.

## Decisão

1. **Entrada principal: vídeo 360° equirretangular de câmera comum**, montada no teto do carro, num bastão ou levada a pé. Sequências de fotos 360° com GPS também entram (modo *timelapse* da X3 e da GoPro Max, Panoramax). As duas convergem numa sequência de quadros com instante e posição.
2. **RTK e LiDAR passam a ser opcionais.** Melhoram a precisão quando houver, mas o pipeline precisa funcionar com o GPS da câmera ou do celular e declarar a incerteza que resulta disso.
3. **Telemetria aceita, em ordem de preferência:**
   - trilha **CAMM** no MP4 (padrão do Google Street View, que vários programas de câmera 360 exportam);
   - **GPMF** no MP4 (GoPro);
   - **GPX** à parte (celular, controle remoto com GPS, ou extraído do `.insv` por ferramenta externa).

   O `.insv` não é lido diretamente: o analista exporta o MP4 equirretangular no Insta360 Studio. Se esse MP4 sai com CAMM, isso precisa ser **confirmado com a câmera**. O GPX cobre o caso em que não sai.
4. **Quadros escolhidos por distância, não por tempo:** um quadro a cada 3 m por padrão, sem quadros com o veículo parado. Isso mantém a quantidade de processamento proporcional aos quilômetros, não aos minutos.
5. **Decodificação com PyAV** (BSD), no extra opcional `video`, atrás de uma porta. A *wheel* traz o FFmpeg configurado como LGPL v3, mas inclui as bibliotecas libx264 e libx265, que são GPL. O pipeline só decodifica, com os decodificadores nativos do FFmpeg, e roda internamente no servidor, o que a §15.3 admite para GPL. Se o produto for distribuído para instalação no cliente, o PyAV precisa ser compilado contra um FFmpeg só LGPL.
6. **Cada ingestão grava um manifesto:** identificador da execução, hashes das entradas, parâmetros normalizados, versão do pipeline e hashes dos quadros. É o primeiro passo do manifesto de processamento (REP-01) da [avaliação técnica de 21/11/2026](../avaliacao-tecnica-2026-11-21.md).
7. **Defasagem relógio do vídeo ↔ GPS** é parâmetro explícito da captura (padrão 0 s). Ela é a maior fonte de erro sem RTK: 0,5 s a 30 km/h dão 4 m.
8. **Imagem em olho de peixe duplo é recusada.** A X3 grava as duas lentes lado a lado, também em 2:1. Um `.insv` ou um MP4 exportado sem costura passaria pela verificação de proporção e estragaria tudo o que vem depois. Uma sequência pública do Panoramax marcada como 360° estava assim.
9. **Até existir captura própria**, o caminho de vídeo é testado com sequências públicas do Panoramax (CC BY-SA 4.0) remontadas em MP4 + GPX ("vídeo reconstituído"). Isso exercita decodificação, alinhamento de tempo e seleção de quadros com imagens reais de ruas brasileiras. Não substitui o piloto com a X3, que continua obrigatório antes de medir precisão.

## Alternativas consideradas

- **Manter RTK como requisito (especificação v0.1):** dá precisão melhor, mas encarece e trava o piloto, e a referência de mercado mostra que não é necessário para o cadastro.
- **Ler o `.insv` direto:** formato fechado, costura proprietária (MediaSDK sob contrato). Fica para depois, se o volume justificar.
- **Quadros a cada N segundos:** simples, mas desperdiça processamento em semáforos e engarrafamentos e espaça demais os quadros em vias rápidas.
- **FFmpeg da linha de comando:** obriga instalação no sistema e, nas distribuições comuns, vem compilado com GPL. O PyAV traz o FFmpeg embutido e expõe os quadros direto em Python.

## Consequências

- A especificação passa a ler "RTK opcional" na §1.1, na §6.3 e nos itens 1 e 2 da §19. Este ADR prevalece.
- Novo perfil de sensor `insta360-x3`. A altura e a orientação da montagem pertencem à captura, não ao modelo da câmera (avaliação técnica, §4.2).
- O teste do "poste isolado nos dois sentidos" (§19, item 1) passa a ser a forma de estimar a defasagem de relógio em cada campanha.
- A precisão de posição esperada cai para a do GPS de consumo (3 a 5 m). A triangulação com muitos quadros por poste e a associação ao cadastro compensam em parte. O benchmark de campo (VAL-01) diz quanto.
- O detector passa a ser chamado em muito mais imagens por km (cerca de 330 a 3 m). Com o OWLv2 zero-shot num Apple M3 (cerca de 20 s por panorama), isso dá perto de 2 h por km. Escala de produção exige o detector próprio menor em GPU (fase C do roadmap).
