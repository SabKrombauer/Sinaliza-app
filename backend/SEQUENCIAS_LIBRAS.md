# Etapa 2: reconhecer sinais com movimento (duas mãos)

O modelo atual (`modelo_libras.pkl`) classifica **uma imagem por vez**.
Por isso pode reconhecer EU TE AMO parado e confundir OI durante o movimento.
O MediaPipe já recebe até duas mãos, mas faltam exemplos temporais.

## Coleta nova (não substitui os arquivos atuais)

Na raiz do DuoManos (onde está `hand_landmarker.task`):

```powershell
python coletar_sequencias.py
```

1. Informe o sinal (por exemplo `oi`).
2. Com as mãos visíveis na webcam, pressione **Espaço** e realize **o sinal inteiro**, do começo ao fim.
3. A gravação captura 24 leituras, aproximadamente 2 s, a 12 leituras por segundo.
4. Repita várias vezes, variando velocidade e posição, e use **Q** para encerrar.
5. Execute novamente para `eu te amo`, `trabalhar`, `desconhecido` e novos sinais.

A coleta guarda, **por quadro**, 21 pontos por mão, mais a posição
absoluta dos pulsos e um indicador de presença. São **132 valores por quadro**
(66 por mão). Esse formato mantém a trajetória entre quadros, ao contrário
da normalização estática de `dados.csv`. Sinais de duas mãos devem ser
gravados com as duas mãos visíveis do começo ao fim.

As amostras são armazenadas localmente em `sequencias/<sinal>/*.npz`.
Os arquivos estão no `.gitignore`: não envie amostras pessoais ao GitHub
sem autorização explícita de quem aparece nas gravações.

## Treinamento experimental

Depois de gravar **20-40 execuções completas por classe**, preferencialmente
com pessoas diferentes, execute:

```powershell
python treinar_sequencias.py
```

Isso cria `modelo_sequencias.pkl` e `modelo_sequencias_info.json`.
O treinamento usa Random Forest com pontos e deslocamentos entre quadros;
é uma primeira base temporal mais simples que LSTM.

**Atenção:** os exemplos precisam representar cada execução inteira do sinal.
O teste aleatório impresso pelo script não prova generalização; separe pessoas
ou sessões diferentes para validar e conte falsos reconhecimentos. É
importante validar os sinais e o vocabulário com pessoas fluentes em Libras.

## Integracao experimental com Sinaliza

Esta branch inclui `reconhecedor_temporal.py` e atualiza a API `api.py`.
O classificador temporal e carregado **automaticamente ao iniciar o servidor**,
se `modelo_sequencias.pkl` existir ao lado de `api.py`.
O modelo estatico `modelo_libras.pkl` continua sendo usado como alternativa.

A API recebe `sessao` no mesmo POST `/reconhecer`, preserva ate aproximadamente
2 segundos de landmarks por sessao, reamostra 24 quadros (132 dados por quadro)
e aplica exatamente as caracteristicas do treinamento (posicoes + deslocamentos).
Para reduzir falsos positivos, so prioriza a previsao temporal com confianca
de pelo menos 78%, normalmente exigindo movimento das maos. Tambem permite
testar configuracoes paradas de duas maos quando o classificador antigo nao
as reconhece com confianca, ou quando o modelo antigo esta ausente.

O `GET /saude` informa quais modelos estao carregados:

```json
{"status":"ok","modelo_estatico":true,"modelo_temporal":true}
```

Esse exemplo so mostrara ambos como `true` se ambos os arquivos `.pkl` estiverem
presentes. Reinicie a API depois de treinar para carregar o novo modelo.

### Teste local (Windows / VS Code)

Na pasta `DuoManos-git`, depois de atualizar para a branch
`feat/integracao-sequencias-ao-vivo`, execute:

```powershell
& "C:\Users\bakro\OneDrive\Documents\TESTE\.venv\Scripts\python.exe" ".\treinar_sequencias.py"
```

Se o treinamento terminou, mantenha `modelo_sequencias.pkl` na **mesma pasta**
de `api.py`. Para preservar o classificador estatico, copie também
`modelo_libras.pkl` da pasta antiga (se ainda nao estiver nessa pasta).
O `hand_landmarker.task` copiado durante a coleta deve continuar presente.

Pare a API anterior que usava a porta 8000 com `Ctrl + C` e inicie **nesta
nova pasta**:

```powershell
& "C:\Users\bakro\OneDrive\Documents\TESTE\.venv\Scripts\python.exe" -m uvicorn api:app --host 127.0.0.1 --port 8000
```

No Sinaliza, atualize o projeto para a branch do **mesmo nome** e mantenha
`.env.local` com `VITE_LIBRAS_API_URL=http://127.0.0.1:8000`.

### Limites desta primeira integracao

- As imagens precisam chegar frequentemente (ideal ~12 FPS) para que a
  reamostragem se aproxime das gravacoes de treino; lentidao da maquina
  pode dificultar o reconhecimento.
- Os dois modelos nao traduzem frases inteiras em Libras.
- A previsao temporal e experimental e depende de exemplos adequados,
  pessoas diferentes, sinais de rejeicao/nenhum sinal e validacao real.
- A API e apenas para uso local: nao exponha a internet.
- As gravacoes brutas ficam em `sequencias/`, fora do controle de versao.


## Melhorias de precisão e velocidade (novembro/2026)

Problemas encontrados: sinais demorando, texto que não aparecia abaixo de
72–78% e a segunda mão sumindo.

**O que mudou**

- **Pontos em vez de fotos.** O navegador já roda o MediaPipe; agora envia só
  os 21 pontos de cada mão para `POST /reconhecer_pontos` (~12x por segundo).
  Antes cada leitura era um JPEG, o Python rodava o MediaPipe de novo, foto a
  foto, sem rastreamento — lento e perdia mãos. Se a API for antiga, o
  Sinaliza volta sozinho para o envio de fotos.
- **Duas mãos mais estáveis.** Limiar de detecção 0.7 → 0.5 (padrão do
  MediaPipe) e rastreamento contínuo. Nas gravações de `banana` e
  `trabalhar`, as duas mãos só apareciam juntas em ~35% dos quadros.
- **Mãos em ordem fixa.** O MediaPipe às vezes troca o rótulo Left/Right da
  mesma mão; o modelo via isso como outro sinal. A ordem agora não depende do
  rótulo, e falhas curtas de detecção (até ~0,3 s) são preenchidas.
- **Reconhece antes.** O modelo novo começa a prever com ~1 s de movimento
  (antes esperava 2 s completos).
- **Limiar realista e ajustável.** Com 15 sinais o modelo costuma acertar com
  55–75% de confiança; o limiar antigo (78% no Python + 72% no app) jogava
  fora cerca de metade dos acertos. Agora o padrão é **50%**, com votação
  (2 das últimas 4 leituras) e um controle **"Confiança mínima"** na tela.
  Abaixe se os sinais certos não viram texto; aumente se aparecem palavras
  erradas.
- **Proporção da imagem.** O navegador pede vídeo 16:9 e a coleta em Python
  usa 4:3; os pontos agora são convertidos para 4:3 antes da análise.
- **Treino.** `treinar_sequencias.py` usa ExtraTrees com aumento de dados e
  inclui sinais com 6+ gravações (`e`, `i`, `l`, `m`, `y`, `prazer em
  conhecer você` estavam ficando de fora). Validação cruzada: ~90% → ~99%
  (mesma pessoa; valide com outras pessoas).
- Previsão ~35 ms mais rápida por leitura (`n_jobs=1`) e uma chamada ao
  modelo estático em vez de duas.

**Para aplicar**

1. Na pasta `DuoManos-git`: `python treinar_sequencias.py` (gera o modelo
   novo; leva segundos).
2. Reinicie a API. Em `http://127.0.0.1:8000/saude` deve aparecer
   `"temporal_versao": 2` e `"aceita_pontos": true`.
3. Reinicie o Sinaliza (`npm run dev`) e recarregue a página.

**Para melhorar mais:** grave a classe `desconhecido` (mãos paradas, coçando
o rosto, gestos aleatórios) com `coletar_sequencias.py` e mais gravações de
outras pessoas. A coleta agora também usa rastreamento contínuo e mostra
quantas mãos estão sendo vistas.