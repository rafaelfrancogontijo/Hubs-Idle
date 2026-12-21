# Hubs Idle

Programa próprio para as cinco contas, com o bot dentro. Criado em 13/12.

- Compilar: `.\compilar.ps1` (usa o compilador do Windows e o WebView2; as DLLs vieram do Office).
- Cada conta tem o seu login, guardado em `app_novo\dados` (não copiar nem compartilhar essa pasta).
- Porta de controle 9223, só em 127.0.0.1. O Idle Labs usa a 9222.
- "Ligar bot" roda `bot_hub.py` (os quatro precisam estar logados). "Desligar" manda para a cidade e treinar; "Pausar" só para o bot.
- Não abrir as mesmas contas no Idle Labs e no Hub ao mesmo tempo, e só um bot por vez.

## Contas, memória e outros jogos
- "+ Adicionar conta": nome e endereço (pode ser outro jogo idle). Botão direito no cartão: recarregar ou tirar da lista (o login fica guardado). A lista fica em `contas.json`.
- O bot só entende o Huntera e os quatro nomes de sempre; em outro jogo o Hub só abre a página.
- Cada cartão mostra a memória daquela conta. Passou do limite (`limiteMB`, 2000) três vezes seguidas: recarrega, no máximo a cada 30 min, e **nunca durante a caçada** (só avisa). `recarregarCacando: true` muda isso.
- A memória de vídeo, compartilhada, entra no total do rodapé, não no cartão.

## Ainda não tem (o Idle Labs tem)
Planilha, alarmes, chat, extensões, downloads, renomear conta, reorganizar painéis.

## Trabalho dos modelos locais (13/12)
| Pedido | Modelo | Tempo | Resultado |
|---|---|---|---|
| Programa inteiro | qwen3-coder:30b | 356 s | 460 linhas, compilou com 3 erros, mas a tela saía montada errada |
| Programa inteiro | qwen3.5:9b | 225 s | entrou em repetição, inutilizável |
| Só o cartão da conta | qwen3.5:9b | 42 s | 21 erros; ele mesmo baixou para 4; o desenho saiu torto e foi refeito |

Lição: com modelo pequeno, pedir pedaços curtos e conferir o desenho na tela. `ia_local.py` faz o pedido; `consertar_local.py` devolve os erros.

## Medição de economia (17/12, 22:20–22:57, os quatro caçando Grounds)
Hub aberto: **~34% da máquina** (WebView2: placa de vídeo ~150% de um núcleo, telas ~35–45% cada, Midgard ~1 núcleo e ~1 GB). RAM ~7,7 GB.

| Teste | Resultado |
|---|---|
| Twitch em 160p | já estava nos 5 players (284x160); pausar os 5 vídeos: sem mudança |
| Anúncios (amazon-adsystem) | 0% de processador e 1 MB cada: não vale bloquear |
| Limite de FPS da conta da frente (15 → 5) | sem mudança (o jogo é Phaser/WebGL e desenha 2 vezes por quadro, mas não é o peso) |
| Tela da FARM invisível, sem layout, ou ícones congelados | só ~8% de um núcleo na aba dela; total igual |
| Midgard | ~1 núcleo (6% da máquina) e ~1 GB quando aberto |
| **Hub minimizado** | **5–6% da máquina** (placa de vídeo 15–21%). 9 min minimizado: XP no mesmo ritmo (10,8kk/h x 10,9 aberto), bot normal, FARM caçando |

Conclusão: o peso é o navegador montar a imagem da janela; nada dentro da aba muda isso. **Minimizar o Hub corta ~80% do processador sem perder nada.** As abas do Huntera seguem com `document.hidden = false` quando minimizado (o jogo e a leitura do bot continuam). Escrever em Java não ajudaria: o peso não é a linguagem.

## Economia (FPS e segundo plano)
- **FPS:** o botão troca entre livre, 30 e 15 quadros por segundo.
- **Economia: sim:** a conta na tela usa o FPS escolhido; as outras e a janela minimizada ficam em 5. Em "Grade", todas contam como na tela.
- O FPS aparece em cada cartão e no rodapé ("Na tela").
- Só o desenho é limitado; o jogo continua. Arquivo: `fps.js`.
- A página de teste mostrou economia grande (17% para 3%), mas **no Huntera isso não se repetiu**: 29% com limite e 28% sem.
- No jogo o limite é cumprido (30 na frente, 5 atrás); o peso do processador está em outra parte, ainda não identificada.

## Grupos por jogo
- As contas ficam agrupadas pelo site. O título do grupo só aparece quando há mais de um jogo.
- "Grade" mostra só as contas do mesmo jogo da conta escolhida; "Recarregar" na grade também.
- O bot só mexe em páginas do huntera.com.br. O botão "Jogar" automático do Hub também.
- Nome da conta: letras sem acento, números, espaço, - ou _.
- **Economia:** com limite de FPS, os enfeites que se mexem sem parar ficam parados. O ganho de processador no jogo ainda não foi comprovado.

## Level, carga e FPS por jogo
- O Hub lê level, carga e stamina da própria tela de cada conta, com o bot ligado ou não (FARM incluída, só leitura).
- O quadrado colorido do cartão mostra o level. No Midgard é o level base, com a classe ao lado do FPS; a carga dele ainda não é lida.
- O botão FPS vale para o jogo da conta escolhida: livre, 60, 30, 15.
- Midgard medido no jogo, livre contra 30: placa de vídeo de 19% para 13%; processador quase igual.

## Som e gráficos
- O Hub abre sempre sem som. O botão "Som: não / Som: sim" liga e desliga todas as contas.
- O Midgard tem gráficos próprios (Menu > Configurações): "Modo leve" é 30 FPS, resolução reduzida e sem antialiasing. É onde há mais ganho; o limite do Hub só corta quadros.
- Nenhum jogo é pausado quando sai da tela; com a Economia ligada ele só passa a desenhar 5 quadros por segundo.


## Otimizações de memória, FPS e estabilidade (16/12)
- **Limite de heap e cache do WebView2 (`HunteraHub.cs`):** `--js-flags=--expose-gc,--max-old-space-size=512`, `--disk-cache-size=52428800` (50 MB) e `--media-cache-size=10485760` (10 MB, importante por causa dos 4 players da Twitch), além de `--disable-features=Translate,BackForwardCache,MediaRouter,OptimizationHints`. Com isso, cada renderer caiu de ~2,0–2,4 GB para ~0,6–0,9 GB.
- **Limpeza de memória sem travar o GPU process:** `LimparMemoria()` roda `window.gc()` periodicamente e só aplica `EmptyWorkingSet` em processos `Renderer` acima de 1.200 MB — **nunca** no `gpu-process` nem no próprio `HunteraHub.exe` (aplicar `EmptyWorkingSet` no `gpu-process` compartilhado pelas 6 telas WebGL + 4 streams da Twitch causava travamento de aba e do Hub).
- **Proteção contra travamento da interface:** `LerContas()`, `Quadros()` e `MedirContas()` usam `ScriptComTimeout` (2,5s) e travas contra chamadas sobrepostas, impedindo que uma aba travada congele a janela do Hub.
- **FPS preciso (`fps.js`):** limites de 60, 30 e 15 FPS usam `requestAnimationFrame` nativo (VSync) pulando quadros no intervalo exato (em vez de `setTimeout` de 16 ms, que no Windows caía para ~47–48 FPS); o segundo plano (5 FPS) continua em `setTimeout`, e `document.getAnimations()` só roda na troca de estado.
- **Checagem (`checagem.py`):** aguarda o detalhe do Analisador abrir antes de falhar, reconhece `"Ataque básico"` e evita falso aviso `não consegui ler o que está batendo` no início da sessão.

## Despacho, Bolsa cheia e performance do Midgard (17/12)
- **Despacho e Bolsa cheia:** fechamento da venda rápida via `#quick-sell-close`, rolagem em `.quick-sell-row` com scroll e redirecionamento para Depot quando a Bolsa estiver cheia.
- **FPS do Midgard sem travar transições (`fps.js`):** removidas as guardas `!ehHuntera` de `h.definir`, `agendar()` e `passo()`, fazendo o Midgard também cair para **5 FPS** em segundo plano (`Economia: sim`) e respeitar o botão **FPS** (`livre`, `60`, `30`, `15`) quando na frente. Em `agendar()`, o controle usa `requestAnimationFrame` nativo (`real(passo)`) sempre que `!lim || (!document.hidden && lim >= 5)` (recorrendo a `setTimeout` apenas quando `document.hidden && lim > 0`), evitando jitter. A guarda `if (!ehHuntera) return;` foi mantida em `atualizarAnimacoes()` para que `document.getAnimations()` nunca pause as transições CSS (`veu.fadeMs`) do Midgard.
- **Heap V8 e causa raiz de CPU alta no Midgard em 2284x1329 / sombras Ultra (`HunteraHub.cs`):** alterado `--max-old-space-size=512` para `--max-old-space-size=1024`. No diagnóstico via CDP (porta 9223) com o processo antigo (`512`), mesmo travando `requestAnimationFrame` a 5 FPS, o renderer do Midgard permanecia em ~500–620% (equivalente a 1 núcleo, ~31–39% do sistema de 16 threads) por thrashing contínuo de `MajorGC` (`"approaching global allocation limit"`, com `global_consumed_bytes` ~1,36 GB contra `global_allocation_limit` ~1,37 GB — apenas ~6,5–8,1 MB livres — disparando 7 threads paralelas de `V8.GC_MC_BACKGROUND_MARKING`/`SWEEPING` além de mensagens de `spectator` com 4 Web Workers e timers de `mg-adaptive`). A ampliação do heap V8 para `1024` requer reiniciar o Hub usando o executável recompilado `HunteraHub_novo.exe`.

## Telemetria ao vivo, PID caching e nova interface (`HunteraHub.cs`, `ResumoDialog.cs`, `Cacada.cs`)
- **Zero-IPC PID Caching (`HunteraHub.cs`):** removido o `Performance.enable` permanente na inicialização das abas. `MedirContas()` guarda o `pid` do renderer em cache e lê `PrivateMemorySize64` diretamente via SO; o pareamento via `Performance.enable` / `Performance.getMetrics` / `Performance.disable` só ocorre pontualmente para abas sem `pid` válido (ou após `NavigationCompleted`).
- **Leitor leve do Midgard (`LerMidgard`), peso e ETA:** leitura direta pelos seletores `.sg-lv`, `.sg-purse-item`, `.sg-exp`, `.sg-hchip` e `.mgmc-st` a cada 10s (com fallback para `innerText`), exibindo estado (`Caçando`/`No jogo`), classe (`cl X`), carga na barra/status e ETA para o próximo level Base (`Regras.FormatarEta`).
- **Faixa de telemetria e log inteligente:** nova faixa verde acima de `ATIVIDADE` lendo `conhecimento\medicoes.jsonl` quando modificado (`XP ...kk/h · Saldo ...kk/h · ...k/s`); o painel de log só rola ao topo se o usuário já estiver no topo e destaca eventos de despacho, drop raro e transferência.
- **Resumo, Transferência e Caçadas (`ResumoDialog.cs`, `Cacada.cs`):** `MostrarResumo()` e `TransferirGold()` passam a usar a janela escura `ResumoDialog` (com histórico de sessões e preços de mercado); `Cacada.cs` inclui ordenação por lucro.

## Isolamento do Midgard e tolerância a engasgos (`HunteraHub.cs`, `AvisosHub.cs`)
- **`UserDataFolder` isolado (`dados_outros`):** contas fora de `HUNTERA` (como o Midgard Idle) rodam agora em ambiente WebView2 separado (`dados_outros`), com processo Browser e `gpu-process` próprios (sem disputar GPU/memória com as 5 contas do Huntera e os 5 players da Twitch), `--max-old-space-size=2048`, sem `--remote-debugging-port=9223` e sem `window.gc()` síncrono. Ao iniciar, `MigrarPerfilIsolado()` copia o login (`Local State` + pasta `WV2Profile_*`, sem caches pesados) de `dados` para `dados_outros` automaticamente.
- **`RenderProcessUnresponsive` sem reload prematuro (`AvisosHub.cs`):** ao detectar pausa temporária (ex.: descompactação de mapa/sprites do Midgard), o Hub aguarda 6s e testa a aba por 5s antes de recarregar, evitando abortar carregamentos normais.
- **Botão `Limpar RAM` (`HunteraHub.cs`):** limpeza sob demanda em 1 clique sem desconectar contas nem fechar o jogo: executa GC do .NET, `window.gc()` no Huntera, `HeapProfiler.collectGarbage` via CDP em todas as abas, pulso temporário de `MemoryUsageTargetLevel.Low` (1,8s) nas abas em segundo plano, `EmptyWorkingSet` apenas no Hub e nos processos `Renderer` (nunca no `gpu-process`), registra quanto de RAM física foi liberado no `hunt.log` e mostra o total liberado no botão.
