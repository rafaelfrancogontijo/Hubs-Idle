using System.Linq;
// Huntera Hub: as contas do Huntera em uma janela só, com o bot dentro. Compilar com compilar.ps1.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace HunteraHub
{
    public partial class HunteraHub : Form
    {
        static readonly Color Fundo = Cor("#0f1420"), Painel = Cor("#171e2e"), Texto = Cor("#e8ecf4"),
            Fraco = Cor("#96a0b4"), Ouro = Cor("#e6b450");

        readonly string raiz = Path.GetDirectoryName(Application.StartupPath);
        readonly string arquivoContas = Path.Combine(Application.StartupPath, "contas.json");
        readonly Config config;
        readonly List<WebView2> telas = new List<WebView2>();
        readonly List<AccountCard> cartoes = new List<AccountCard>();
        readonly Dictionary<WebView2, Uso> usos = new Dictionary<WebView2, Uso>();
        readonly bool previa = Environment.GetEnvironmentVariable("HUB_PREVIA") == "1";     // fotografar sem roubar o foco
        FlowLayoutPanel listaContas;
        int voltas;

        class Uso
        {
            public double megas;
            public int fps = -1;
            public DateTime acordadoEm = DateTime.MinValue;   // última vez que a página foi mantida "ativa" para o vídeo da Twitch tocar
            public int pid;
            public Dictionary<string, object> lido;
            public bool cacando = true;          // na dúvida, está lutando: não recarrega
            public int acima;
            public bool avisou;
            public bool entrou;              // já esteve dentro do jogo
            public bool desativada;          // tela trocada por página vazia: libera a memória, volta com "Ativar"
            public int fora, nivelInicial;
            public double progInicial = -1;
            public DateTime recarregada = DateTime.MinValue, entrarAte = DateTime.MinValue, horaProg = DateTime.MinValue;
        }

        protected override bool ShowWithoutActivation { get { return previa; } }
        readonly Panel palco = new Panel();
        TableLayoutPanel grade;
        Button botaoFps, botaoEconomia, botaoGrafico, botaoLimparRam, botaoGrade, botaoSom, botaoLigar, botaoPausar, botaoDesligar, botaoTransferir;
        ComboBox destinoGold;
        Label situacao, rodape, metricas, modoBot;
        ToolTip dicas = new ToolTip();
        Button ultimoBotao;
        DateTime horaMetricas = DateTime.MinValue;
        RichTextBox atividade;
        Process bot;
        int atual;
        bool mudo = true;          // o Hub abre sempre sem som
        string registroLido = "";
        double cpuAntes;
        DateTime horaAntes = DateTime.Now;
        FormWindowState ultimoEstadoJanela = FormWindowState.Maximized;
        DateTime ultimaLimpeza = DateTime.MinValue;
        bool lendoContas, medindoContas, atualizandoQuadros;

        [DllImport("dwmapi.dll")]
        static extern int DwmSetWindowAttribute(IntPtr h, int atributo, ref int valor, int tamanho);

        [DllImport("psapi.dll")]
        static extern bool EmptyWorkingSet(IntPtr hProcess);

        static Color Cor(string hex) { return ColorTranslator.FromHtml(hex); }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            int escuro = 1;
            DwmSetWindowAttribute(Handle, 20, ref escuro, 4);      // barra de título escura
        }

        public HunteraHub()
        {
            Text = "Hubs Idle";
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            MinimumSize = new Size(1100, 700);
            WindowState = FormWindowState.Maximized;
            if (previa)
            {
                WindowState = FormWindowState.Normal;
                StartPosition = FormStartPosition.Manual;
                Bounds = new Rectangle(-3000, 0, 1900, 1200);
            }
            config = Config.Ler(arquivoContas);
            BackColor = Fundo;
            Font = new Font("Segoe UI", 9F);
            MontarJanela();
            IniciarAvisos();
            var relogio = new Timer();
            relogio.Interval = 2000;
            relogio.Tick += delegate { Atualizar(); };
            relogio.Start();
            Load += delegate { for (int i = 0; i < telas.Count; i++) telas[i].Source = new Uri(config.contas[i].url); };
        }

        static void CopiarPastaPerfil(string origem, string destino)
        {
            Directory.CreateDirectory(destino);
            foreach (string arquivo in Directory.GetFiles(origem))
            {
                string nome = Path.GetFileName(arquivo);
                if (string.Equals(nome, "LOCK", StringComparison.OrdinalIgnoreCase) ||
                    string.Equals(nome, "LOG", StringComparison.OrdinalIgnoreCase) ||
                    string.Equals(nome, "LOG.old", StringComparison.OrdinalIgnoreCase)) continue;
                try { File.Copy(arquivo, Path.Combine(destino, nome), false); }
                catch (Exception) { }
            }
            foreach (string sub in Directory.GetDirectories(origem))
            {
                string nome = Path.GetFileName(sub);
                if (nome == "Cache" || nome == "Code Cache" || nome == "GPUCache" ||
                    nome == "DawnWebGPUCache" || nome == "DawnGraphiteCache" ||
                    nome == "CacheStorage" || nome == "blob_storage") continue;
                CopiarPastaPerfil(sub, Path.Combine(destino, nome));
            }
        }

        static void MigrarPerfilIsolado(Conta conta)
        {
            try
            {
                string origemBase = Path.Combine(Application.StartupPath, "dados", "EBWebView");
                string destinoBase = Path.Combine(Application.StartupPath, "dados_outros", "EBWebView");
                string pastaPerfil = "WV2Profile_" + conta.nome.ToLowerInvariant();
                string origemPerfil = Path.Combine(origemBase, pastaPerfil);
                string destinoPerfil = Path.Combine(destinoBase, pastaPerfil);
                if (!Directory.Exists(origemPerfil) || Directory.Exists(destinoPerfil)) return;
                Directory.CreateDirectory(destinoBase);
                string localStateOrigem = Path.Combine(origemBase, "Local State");
                string localStateDestino = Path.Combine(destinoBase, "Local State");
                if (File.Exists(localStateOrigem) && !File.Exists(localStateDestino))
                    try { File.Copy(localStateOrigem, localStateDestino, false); } catch (Exception) { }
                CopiarPastaPerfil(origemPerfil, destinoPerfil);
            }
            catch (Exception) { }
        }

        List<CoreWebView2Environment> Ambientes()
        {
            var lista = new List<CoreWebView2Environment>();
            foreach (var t in telas)
            {
                if (t.CoreWebView2 == null) continue;
                try
                {
                    var env = t.CoreWebView2.Environment;
                    if (!lista.Contains(env)) lista.Add(env);
                }
                catch (Exception) { }
            }
            return lista;
        }

        WebView2 NovaTela(Conta conta)
        {
            bool ehHuntera = Grupo(conta) == "HUNTERA";
            if (!ehHuntera) MigrarPerfilIsolado(conta);
            var tela = new WebView2();
            tela.Dock = DockStyle.Fill;
            tela.DefaultBackgroundColor = Fundo;
            tela.CreationProperties = new CoreWebView2CreationProperties();
            tela.CreationProperties.UserDataFolder = Path.Combine(Application.StartupPath, ehHuntera ? "dados" : "dados_outros");
            tela.CreationProperties.ProfileName = conta.nome;              // cada conta com o seu login
            tela.CreationProperties.AdditionalBrowserArguments =
                (ehHuntera
                    ? "--remote-debugging-port=9223 --disable-renderer-backgrounding --disable-backgrounding-occluded-windows "
                    : "") +
                "--disable-background-timer-throttling " +
                "--enable-gpu-rasterization " +
                "--enable-zero-copy " +
                "--ignore-gpu-blocklist " +
                "--disk-cache-size=268435456 " +
                "--media-cache-size=10485760 " +
                "--disable-features=Translate,BackForwardCache,MediaRouter,OptimizationHints " +
                (ehHuntera ? "--js-flags=--expose-gc,--max-old-space-size=1024" : "--js-flags=--max-old-space-size=2048");
            tela.CoreWebView2InitializationCompleted += TelaPronta;
            return tela;
        }

        // ---------- um grupo por jogo ----------
        static string Grupo(Conta conta)
        {
            Uri u;
            if (!Uri.TryCreate(conta.url, UriKind.Absolute, out u)) return "OUTROS";
            var h = u.Host.ToLowerInvariant();
            if (h.StartsWith("www.")) h = h.Substring(4);
            return h == "huntera.com.br" ? "HUNTERA" : h.ToUpperInvariant();
        }

        void Organizar()      // cartões juntos por jogo; o título só aparece quando há mais de um
        {
            var grupos = new List<string>();
            for (int i = 0; i < cartoes.Count; i++)
                if (!grupos.Contains(Grupo(config.contas[i]))) grupos.Add(Grupo(config.contas[i]));
            listaContas.SuspendLayout();
            listaContas.Controls.Clear();
            int altura = grupos.Count > 1 ? Math.Min(grupos.Count, 4) * 24 : 0;
            int visiveis = 0;
            foreach (var grupo in grupos)
            {
                if (grupos.Count > 1) { Rotulo(grupo, 7.5F, FontStyle.Bold, Ouro, listaContas).Margin = new Padding(2, 4, 0, 4); }
                for (int i = 0; i < cartoes.Count; i++)
                    if (Grupo(config.contas[i]) == grupo && NaParty(i)) { listaContas.Controls.Add(cartoes[i]); visiveis++; }
            }
            listaContas.Height = (altura + Math.Min(Math.Max(visiveis, 1), 6) * 72) * DeviceDpi / 96;
            listaContas.ResumeLayout();
        }

        bool NaFrente(int i)      // na grade aparecem as contas do mesmo jogo da escolhida
        {
            return grade == null ? i == atual : Grupo(config.contas[i]) == Grupo(config.contas[atual]) && NaParty(i);
        }

        void Incluir(Conta conta)
        {
            var tela = NovaTela(conta);
            var cartao = new AccountCard(conta.nome, Cor(conta.cor));
            telas.Add(tela);
            cartoes.Add(cartao);
            usos[tela] = new Uso();
            cartao.Click += delegate { Mostrar(telas.IndexOf(tela)); };
            var menu = new ContextMenuStrip();
            menu.Items.Add("Recarregar", null, delegate { if (!usos[tela].desativada) tela.Reload(); });
            var itemDesativar = new ToolStripMenuItem("Desativar (libera a memória)");
            itemDesativar.Click += delegate { AlternarAtiva(tela); };
            menu.Items.Add(itemDesativar);
            menu.Opening += delegate { itemDesativar.Text = usos[tela].desativada ? "Ativar" : "Desativar (libera a memória)"; };
            menu.Items.Add("Tirar da lista", null, delegate { Tirar(tela); });
            if (Grupo(conta) == "HUNTERA")
            {
                var mover = new ToolStripMenuItem("Mover para a party");
                mover.DropDownItems.Add("-");              // sem um item o submenu não abre
                mover.DropDownOpening += delegate { MontarMoverParty(mover, conta); };
                menu.Items.Add(mover);
            }
            cartao.ContextMenuStrip = menu;
            palco.Controls.Add(tela);
            Organizar();
        }

        void NovaConta()
        {
            using (var janela = new NovaContaDialog(config.contas.Select(x => x.nome)))
            {
                if (janela.ShowDialog(this) != DialogResult.OK) return;
                foreach (var c in config.contas)
                    if (string.Equals(c.nome, janela.Nome, StringComparison.OrdinalIgnoreCase))
                    {
                        Aviso.Show("Já existe uma conta com esse nome.");
                        return;
                    }
                var nova = new Conta();
                nova.nome = janela.Nome;
                nova.url = janela.Endereco;
                nova.cor = "#6fb7e8";
                config.contas.Add(nova);
                config.Salvar(arquivoContas);
                if (Grupo(nova) == "HUNTERA") { var destino = partys.lista.FirstOrDefault(p => p.bot == (nova.nome == "FARM" ? "farm" : "principal")) ?? partys.Ativa;
                    partys.Mover(nova.nome, destino); partys.Salvar(); }      // senão ela nascia escondida
                if (grade != null) AlternarGrade();
                Incluir(nova);
                telas[telas.Count - 1].Source = new Uri(nova.url);
                Mostrar(telas.Count - 1);
            }
        }

        // Desativar: troca a tela por uma página vazia (o jogo sai da memória); Ativar: abre o jogo de novo.
        // Nada é apagado: o login fica guardado. Vale até fechar o Hub, que abre todas as contas de novo.
        void AlternarAtiva(WebView2 tela)
        {
            int i = telas.IndexOf(tela);
            if (i < 0 || tela.CoreWebView2 == null) return;
            var uso = usos[tela];
            var conta = config.contas[i];
            if (uso.desativada)
            {
                uso.desativada = false;
                uso.entrou = false; uso.fora = 0; uso.megas = 0;
                tela.Source = new Uri(conta.url);
                Anotar("Hubs Idle: " + conta.nome + " ativada");
                return;
            }
            if (Ligado && Grupo(conta) == "HUNTERA" &&
                Aviso.Show("O bot está ligado. Se ele usa " + conta.nome + ", vai perder essa conta até você ativar de novo. Desativar mesmo assim?",
                    "Hubs Idle", MessageBoxButtons.YesNo) != DialogResult.Yes) return;
            uso.desativada = true;
            uso.entrou = false; uso.fora = 0; uso.lido = null; uso.megas = 0; uso.fps = -1;
            tela.CoreWebView2.Navigate("about:blank");
            Anotar("Hubs Idle: " + conta.nome + " desativada (memória liberada)");
        }

        void Tirar(WebView2 tela)
        {
            int i = telas.IndexOf(tela);
            if (i < 0 || telas.Count == 1) return;
            var pergunta = "Tirar " + config.contas[i].nome + " da lista? O login fica guardado: adicionar com o mesmo nome traz de volta.";
            if (Ligado && Grupo(config.contas[i]) == "HUNTERA") pergunta += "\n\nO bot está ligado: desligue e ligue de novo depois, para ele seguir sem essa conta.";
            if (Aviso.Show(pergunta, "Hubs Idle", MessageBoxButtons.YesNo) != DialogResult.Yes) return;
            RemoverConta(i);
        }

        void RemoverConta(int i)
        {
            var tela = telas[i];
            if (grade != null) AlternarGrade();
            listaContas.Controls.Remove(cartoes[i]);
            palco.Controls.Remove(tela);
            usos.Remove(tela);
            tela.Dispose();
            telas.RemoveAt(i);
            cartoes.RemoveAt(i);
            foreach (var p in partys.lista) p.contas.Remove(config.contas[i].nome);
            partys.Salvar();
            config.contas.RemoveAt(i);
            config.Salvar(arquivoContas);
            atual = 0;
            Organizar();
            Mostrar(0);
        }

        void TelaPronta(object origem, CoreWebView2InitializationCompletedEventArgs e)
        {
            var tela = (WebView2)origem;
            if (!e.IsSuccess)
            {
                Aviso.Show("Não consegui abrir a tela do jogo: " + e.InitializationException.Message);
                return;
            }
            tela.CoreWebView2.IsMuted = mudo;
            Acompanhar(tela);
            tela.CoreWebView2.AddScriptToExecuteOnDocumentCreatedAsync(Fps);
            // diz ao bot qual conta é esta tela (EK, ED...): assim ele não depende do nome do personagem
            int vaga = telas.IndexOf(tela);
            var marca = vaga < 0 ? "" : "try { sessionStorage.setItem('hub_conta', " + new System.Web.Script.Serialization.JavaScriptSerializer().Serialize(config.contas[vaga].nome) + "); } catch (e) {}";
            if (marca.Length > 0) tela.CoreWebView2.AddScriptToExecuteOnDocumentCreatedAsync(marca);
            tela.CoreWebView2.NavigationCompleted += async delegate {
                if (usos.ContainsKey(tela)) usos[tela].pid = 0;
                try { await tela.CoreWebView2.ExecuteScriptAsync(Fps); await tela.CoreWebView2.ExecuteScriptAsync(marca); } catch (Exception) { }
                Quadros();
            };
        }

        Button Botao(string texto, int largura, Control onde, EventHandler acao)
        {
            var b = new Button();
            b.Text = texto;
            b.Size = new Size(largura, 30);
            b.Margin = new Padding(0, 0, 5, 4);
            b.FlatStyle = FlatStyle.Flat;
            b.FlatAppearance.BorderSize = 1;
            b.FlatAppearance.BorderColor = Cor("#2a3650");
            b.FlatAppearance.MouseOverBackColor = Cor("#26324c");
            b.BackColor = Cor("#1c2540");
            b.ForeColor = Texto;
            b.Cursor = Cursors.Hand;
            b.Click += acao;
            onde.Controls.Add(b);
            ultimoBotao = b;
            return b;
        }

        void Dica(Control c, string texto) { dicas.SetToolTip(c, texto); }

        void Secao(string titulo, Control onde)
        {
            var l = Rotulo(titulo, 7.5F, FontStyle.Bold, Ouro, onde);
            l.Margin = new Padding(0, 8, 0, 3);
            l.Padding = new Padding(0, 0, 0, 0);
        }

        Label Rotulo(string texto, float tamanho, FontStyle estilo, Color cor, Control onde)
        {
            var l = new Label();
            l.Text = texto;
            l.AutoSize = true;
            l.Margin = new Padding(0, 0, 0, 6);
            l.Font = new Font("Segoe UI", tamanho, estilo);
            l.ForeColor = cor;
            onde.Controls.Add(l);
            return l;
        }

        readonly List<BlocoHub> blocos = new List<BlocoHub>();
        FlowLayoutPanel menuLateral;
        string arquivoLateral { get { return Path.Combine(Application.StartupPath, "lateral.json"); } }

        // um bloco da lateral: arrasta pela alça para mudar a ordem, clica para recolher; devolve onde pôr os botões
        Control Bloco(string titulo, string chave)
        {
            var b = new BlocoHub(titulo, chave, 256);
            b.Mudou += delegate { BlocoHub.Salvar(arquivoLateral, menuLateral); };
            blocos.Add(b);
            menuLateral.Controls.Add(b);
            return b.Corpo;
        }

        FlowLayoutPanel Fila(Control onde)
        {
            var f = new FlowLayoutPanel();
            f.AutoSize = true;
            f.MaximumSize = new Size(260, 0);
            f.Margin = new Padding(0);
            onde.Controls.Add(f);
            return f;
        }

        void MontarJanela()
        {
            var menu = new FluxoSuave();
            menu.FlowDirection = FlowDirection.TopDown;
            menu.WrapContents = false;
            menu.AutoSize = true;
            menu.Dock = DockStyle.Top;
            menuLateral = menu;

            Rotulo("Hubs Idle", 15F, FontStyle.Bold, Ouro, menu).Margin = new Padding(0, 0, 0, 2);

            // ---- estado do bot, sempre no topo ----
            situacao = Rotulo("●  Bot desligado", 10.5F, FontStyle.Bold, Fraco, menu);
            situacao.Margin = new Padding(0, 0, 0, 4);
            modoBot = Rotulo("Modo: —", 8.5F, FontStyle.Regular, Fraco, menu);
            modoBot.Margin = new Padding(2, 0, 0, 8);
            modoBot.Visible = false;

            Control sec;
            partys = new PartysHub(Path.Combine(Application.StartupPath, "partys.json"), config.contas.Where(c => Grupo(c) == "HUNTERA").Select(c => c.nome));
            sec = Bloco("PARTY", "party");
            var linhaParty = Fila(sec);
            seletorParty = new ComboBox();
            seletorParty.DropDownStyle = ComboBoxStyle.DropDownList;
            seletorParty.FlatStyle = FlatStyle.Flat;
            seletorParty.BackColor = Cor("#1c2540");
            seletorParty.ForeColor = Ouro;
            seletorParty.Font = new Font("Segoe UI", 9.5F, FontStyle.Bold);
            seletorParty.Width = 120;
            seletorParty.Margin = new Padding(0, 3, 5, 4);
            linhaParty.Controls.Add(seletorParty);
            Dica(seletorParty, "Escolhe qual party você controla: o bot, as contas e a grade abaixo passam a ser dela.");
            Dica(Botao("✎", 34, linhaParty, delegate { RenomearParty(); }), "Muda o nome desta party.");
            Dica(Botao("+", 34, linhaParty, delegate { NovaParty(); }), "Cria uma party nova (vazia). Depois clique com o botão direito numa conta para movê-la para a party.");
            Dica(Botao("✕", 34, linhaParty, delegate { ExcluirParty(); }), "Exclui a party escolhida (a principal fica). Dá para tirar da lateral as contas dela junto.");
            ReabastecerSeletor();
            seletorParty.SelectedIndexChanged += delegate { if (!montandoSeletor) TrocarParty(((PartyHub)partyDoIndice(seletorParty.SelectedIndex)).id); };
            botaoLigar = Botao("▶  Ligar bot", 246, sec, delegate { LigarSel(); });
            botaoLigar.BackColor = Ouro;
            botaoLigar.ForeColor = Fundo;
            botaoLigar.FlatAppearance.MouseOverBackColor = Cor("#f0c66c");
            botaoLigar.Font = new Font("Segoe UI", 10F, FontStyle.Bold);
            Dica(botaoLigar, "Liga o bot desta party: ele passa a caçar e cuidar das contas dela sozinho.");
            var controles = Fila(sec);
            botaoPausar = Botao("⏸  Pausar", 120, controles, delegate { PausarSel(); });
            Dica(botaoPausar, "Para o bot na hora, onde estiver. Os personagens ficam como estão.");
            botaoDesligar = Botao("■  Desligar", 121, controles, delegate { DesligarSel(); });
            botaoDesligar.BackColor = Cor("#3a2530");
            botaoDesligar.ForeColor = Cor("#ffb4b4");
            Dica(botaoDesligar, "Desliga com calma: leva os personagens para a cidade e só então para o bot.");
            caixaImbu = new CheckBox();
            caixaImbu.Text = "Fazer imbuements";
            caixaImbu.AutoSize = true;
            caixaImbu.ForeColor = Texto;
            caixaImbu.Font = new Font("Segoe UI", 9F);
            caixaImbu.Margin = new Padding(4, 6, 0, 2);
            sec.Controls.Add(caixaImbu);
            caixaImbu.CheckedChanged += delegate { if (!montandoSeletor) GravarImbuements(); };
            Dica(caixaImbu, "Marcado: o bot imbui as armas desta party quando faltar. Desmarcado: não gasta gold com imbuement (útil para personagem de nível baixo sem gold sobrando).");

            sec = Bloco("TREINO E BOSSES", "treino_e_bosses");
            var botaoTreinar = Botao("⌂  Treinar na cidade", 246, sec, delegate { TreinarNaCidade(); });
            botaoTreinar.TextAlign = ContentAlignment.MiddleLeft;
            MontarArmaDoKnight(sec);
            
            Dica(ultimoBotao, "Liga o bot (se estiver desligado), leva a party para a cidade e treina até a stamina encher.");
            var botaoCancelar = Botao("▶  Caçar", 246, sec, delegate { CacarAgora(); });
            botaoCancelar.TextAlign = ContentAlignment.MiddleLeft;
            Dica(botaoCancelar, "Liga o bot (se estiver desligado), sai do treino e vai caçar. Quando acabar a stamina ele volta para a cidade e treina.");
            var botaoBosses = Botao("⚔  Checar bosses agora", 246, sec, delegate { ChecarBosses(false); });
            botaoBosses.TextAlign = ContentAlignment.MiddleLeft;
            botoesPrincipal.Add(botaoBosses);
            Dica(botaoBosses, "Liga o bot (se estiver desligado), leva todos à cidade e roda os bosses liberados. No fim todos ficam treinando.");
            var botaoBossCacar = Botao("⚔▶  Bosses e depois caçar", 246, sec, delegate { ChecarBosses(true); });
            botaoBossCacar.TextAlign = ContentAlignment.MiddleLeft;
            botoesPrincipal.Add(botaoBossCacar);
            Dica(botaoBossCacar, "Roda os bosses liberados e em seguida vai caçar. No fim da caçada, cidade e treino.");

            sec = Bloco("FEEDBACK", "feedback");
            Dica(Botao("✎  Anotar ajuste ou erro", 246, sec, delegate { using (var f = new FeedbackDialog(raiz)) f.ShowDialog(this); }), "Anota uma correção, erro ou ideia no feedback.md. Depois é só pedir para olhar o feedback.");

            sec = Bloco("CAÇADA E LOOT", "caçada_e_loot");
            Button botaoCacada = null;
            botaoCacada = Botao("◎  Caçada: " + CacadaDialog.Atual(Dados), 246, sec, delegate {
                                using (var janela = new CacadaDialog(Dados))
                {
                    janela.ShowDialog(this);
                    for (int i = 0; janela.AbrirChar != null && i < telas.Count; i++)
                        if (config.contas[i].nome == (partys.Ativa.bot == "farm" && janela.AbrirChar == "EK" ? "FARM" : janela.AbrirChar) && NaParty(i)) { Mostrar(i); break; }
                }
                botaoCacada.Text = "◎  Caçada: " + CacadaDialog.Atual(Dados);
            });
            botaoCacada.TextAlign = ContentAlignment.MiddleLeft;
            botoesPrincipal.Add(botaoCacada);
            Dica(botaoCacada, "Escolhe onde cada personagem caça.");
            var botaoEscolherBosses = Botao("⚔  Bosses: escolher e ver", 246, sec, delegate { using (var janela = new BossesDialog(Dados)) janela.ShowDialog(this); });
            botaoEscolherBosses.TextAlign = ContentAlignment.MiddleLeft;
            botoesPrincipal.Add(botaoEscolherBosses);
            var botaoImbu = Botao("✦  Imbuements", 246, sec, delegate { using (var janela = new EscolhaImbuementsDialog(Dados)) janela.ShowDialog(this); });
            botaoImbu.TextAlign = ContentAlignment.MiddleLeft;
            botoesPrincipal.Add(botaoImbu);
            Dica(botaoImbu, "Escolhe o imbuement de cada personagem, por caçada ou boss.");
            var botaoAjustes = Botao("⚒  Ajustes do bot", 246, sec, delegate { using (var janela = new AjustesDialog(Dados)) janela.ShowDialog(this); });
            botaoAjustes.TextAlign = ContentAlignment.MiddleLeft;
            botoesPrincipal.Add(botaoAjustes);
            Dica(botaoAjustes, "As decisões que o bot segue: mortes, gold, reconexão, itens raros...");
            var botaoBestiario = Botao("☠  Modo bestiário", 246, sec, delegate { using (var janela = new BestiarioDialog(Dados)) janela.ShowDialog(this); });
            botaoBestiario.TextAlign = ContentAlignment.MiddleLeft;
            botoesPrincipal.Add(botaoBestiario);
            Dica(ultimoBotao, "Escolhe várias caçadas e o nível do Bestiary de cada uma. O bot caça uma depois da outra e desbloqueia as fases.");
            var botaoEquip = Botao("⚙  Melhor equipamento", 246, sec, delegate { MelhorEquipamento(); });
            botaoEquip.TextAlign = ContentAlignment.MiddleLeft;
            Dica(botaoEquip, "Lê a caçada (ou o boss), a classe e o que está na bolsa, escolhe os anéis e colares certos e configura a troca automática do jogo.");
            Botao("★  Itens raros", 246, sec, delegate { using (var janela = new RarosDialog(Dados)) janela.ShowDialog(this); }).TextAlign = ContentAlignment.MiddleLeft;
            Dica(ultimoBotao, "Lista de itens raros que o bot deve guardar e avisar.");
            Botao("▤  Resumo do dia", 246, sec, delegate { MostrarResumo(); }).TextAlign = ContentAlignment.MiddleLeft;
            Dica(ultimoBotao, "Mostra o que as contas ganharam hoje.");
            var linhaGold = Fila(sec);
            botaoTransferir = Botao("$ Enviar gold →", 168, linhaGold, delegate { TransferirGold(); });
            Dica(botaoTransferir, "Transfere o gold das outras contas para a conta escolhida ao lado.");
            destinoGold = new ComboBox();
            destinoGold.DropDownStyle = ComboBoxStyle.DropDownList;
            destinoGold.FlatStyle = FlatStyle.Flat;
            destinoGold.BackColor = Painel;
            destinoGold.ForeColor = Ouro;
            destinoGold.Font = new Font("Segoe UI", 9F, FontStyle.Bold);
            destinoGold.Width = 74;
            destinoGold.Margin = new Padding(0, 3, 0, 0);
            foreach (var c in config.contas) if (Grupo(c) == "HUNTERA") destinoGold.Items.Add(c.nome);
            if (destinoGold.Items.Contains("RP")) destinoGold.SelectedItem = "RP";
            else if (destinoGold.Items.Count > 0) destinoGold.SelectedIndex = 0;
            linhaGold.Controls.Add(destinoGold);
            Dica(destinoGold, "Conta que vai receber o gold.");

            sec = Bloco("CONTAS E TELAS", "contas_e_telas");
            listaContas = new FlowLayoutPanel();
            listaContas.FlowDirection = FlowDirection.TopDown;
            listaContas.WrapContents = false;
            listaContas.AutoScroll = true;
            listaContas.Width = 250;
            listaContas.Margin = new Padding(0);
            sec.Controls.Add(listaContas);
            var ferramentas = Fila(sec);
            botaoGrade = Botao("Grade", 70, ferramentas, delegate { AlternarGrade(); });
            Dica(botaoGrade, "Mostra as contas lado a lado numa grade (ou volta a uma só).");
            Dica(Botao("⟳ Recarregar", 94, ferramentas, delegate { Recarregar(); }), "Recarrega a tela do jogo das contas visíveis.");
            botaoSom = Botao("Som: não", 72, ferramentas, delegate { AlternarSom(); });
            Dica(botaoSom, "Liga ou desliga o som das telas.");
            Dica(Botao("+  Adicionar conta ou outro jogo", 246, sec, delegate { NovaConta(); }), "Abre uma nova conta ou outro jogo no Hub.");
            Dica(Botao("−  Tirar a conta selecionada", 246, sec, delegate { if (atual >= 0 && atual < telas.Count) Tirar(telas[atual]); }), "Tira da lista a conta que está na tela. O login fica guardado: adicionar com o mesmo nome traz de volta.");

            sec = Bloco("DESEMPENHO", "desempenho");
            var economizar = Fila(sec);
            botaoFps = Botao("", 120, economizar, delegate { TrocarFps(); });
            Dica(botaoFps, "Limite de quadros por segundo da tela atual. Menos FPS = menos processador.");
            botaoEconomia = Botao("", 121, economizar, delegate { TrocarEconomia(); });
            Dica(botaoEconomia, "Economia: com o Hub minimizado ou sem foco, reduz o uso de recursos mantendo o bot e os buffs ativos.");
            var linhaGrafico = Fila(sec);
            botaoGrafico = Botao("", 120, linhaGrafico, delegate { TrocarGrafico(); });
            Dica(botaoGrafico, "Gráfico: desenha só a tela ativa (economiza) ou todas as telas.");
            botaoLimparRam = Botao("♻ Limpar RAM", 121, linhaGrafico, delegate { LimparMemoriaManual(); });
            Dica(botaoLimparRam, "Libera memória das telas agora.");
            RotularEconomia();
            metricas = Rotulo("", 8.25F, FontStyle.Regular, Cor("#55c58a"), sec);
            metricas.Margin = new Padding(0, 6, 0, 0);
            metricas.MaximumSize = new Size(240, 0);
            metricas.Visible = false;
            var titulo = Rotulo("ATIVIDADE", 8F, FontStyle.Bold, Fraco, menu);
            titulo.Margin = new Padding(0, 12, 0, 6);
            BlocoHub.Aplicar(arquivoLateral, menu, new[] { "desempenho" });
            AplicarEstadoDaParty();     // ordem e blocos recolhidos da última vez

            atividade = new RichTextBox();
            atividade.ReadOnly = true;
            atividade.BorderStyle = BorderStyle.None;
            atividade.BackColor = Fundo;
            atividade.ForeColor = Fraco;
            atividade.Font = new Font("Segoe UI", 8.25F);
            atividade.Dock = DockStyle.None;
            atividade.Size = new Size(256, 260);
            atividade.Margin = new Padding(0, 0, 0, 8);
            atividade.ScrollBars = RichTextBoxScrollBars.Vertical;

            var lateral = new PainelSuave();
            lateral.Dock = DockStyle.Left;
            lateral.Width = 290;
            lateral.Padding = new Padding(12, 10, 10, 8);
            menu.Controls.Add(atividade);
            lateral.AutoScroll = true;
            lateral.Controls.Add(menu);

            rodape = new Label();
            rodape.Dock = DockStyle.Bottom;
            rodape.Height = 24;
            rodape.ForeColor = Fraco;
            rodape.BackColor = Painel;
            rodape.TextAlign = ContentAlignment.MiddleRight;
            rodape.Padding = new Padding(0, 0, 12, 0);

            palco.Dock = DockStyle.Fill;
            palco.Padding = new Padding(0, 8, 8, 8);
            foreach (var conta in config.contas) Incluir(conta);       // todas visíveis: tela escondida não carrega

            Controls.Add(palco);
            Controls.Add(lateral);
            Controls.Add(rodape);
            Mostrar(0);
        }

        void Mostrar(int indice)
        {
            if (grade != null) AlternarGrade();
            atual = indice;
            telas[indice].Visible = true;
            RotularEconomia();
            telas[indice].BringToFront();
            if (cartoes.Count == telas.Count) Quadros();     // acende a conta escolhida na hora
            for (int i = 0; i < cartoes.Count; i++) { cartoes[i].Selected = i == indice; cartoes[i].Invalidate(); }
        }

        void AlternarGrade()
        {
            palco.SuspendLayout();
            if (grade == null)
            {
                var grupo = new List<WebView2>();
                for (int i = 0; i < telas.Count; i++)
                    if (Grupo(config.contas[i]) == Grupo(config.contas[atual]) && NaParty(i)) grupo.Add(telas[i]);
                grade = new TableLayoutPanel();
                grade.Dock = DockStyle.Fill;
                int colunas = (int)Math.Ceiling(Math.Sqrt(grupo.Count)), linhas = (int)Math.Ceiling(grupo.Count / (double)colunas);
                grade.ColumnCount = colunas;
                grade.RowCount = linhas;
                for (int c = 0; c < colunas; c++) grade.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100F / colunas));
                for (int r = 0; r < linhas; r++) grade.RowStyles.Add(new RowStyle(SizeType.Percent, 100F / linhas));
                palco.Controls.Add(grade);
                for (int i = 0; i < grupo.Count; i++) grupo[i].Visible = true;
                for (int i = 0; i < grupo.Count; i++) grade.Controls.Add(grupo[i], i % colunas, i / colunas);
                grade.BringToFront();
                botaoGrade.Text = "Uma só";
            }
            else
            {
                foreach (var tela in telas) palco.Controls.Add(tela);
                palco.Controls.Remove(grade);
                grade.Dispose();
                grade = null;
                telas[atual].BringToFront();
                botaoGrade.Text = "Grade";
            }
            palco.ResumeLayout();
            if (cartoes.Count == telas.Count) Quadros();
        }

        void Recarregar()
        {
            for (int i = 0; i < telas.Count; i++)
                if (NaFrente(i)) telas[i].Reload();
        }

        void AlternarSom()
        {
            mudo = !mudo;
            foreach (var tela in telas)
                if (tela.CoreWebView2 != null) tela.CoreWebView2.IsMuted = mudo;
            botaoSom.Text = mudo ? "Som: não" : "Som: sim";
        }

        bool Ligado { get { return bot != null && !bot.HasExited; } }

        // ---------- bot da party secundária (FARM): processo próprio, independente do principal ----------
        Process botFarm;
        bool FarmLigado { get { return botFarm != null && !botFarm.HasExited; } }


        // ---------- partys: um seletor só para escolher quem você controla ----------
        Control blocoFeedback; CheckBox caixaImbu; PartysHub partys; ComboBox seletorParty; bool montandoSeletor;
        readonly List<Button> botoesPrincipal = new List<Button>();

        object partyDoIndice(int i) { return partys.lista[Math.Max(0, Math.Min(i, partys.lista.Count - 1))]; }

        bool NaParty(int i)      // contas de outros jogos aparecem sempre; as do Huntera, só na party escolhida
        {
            return partys == null || Grupo(config.contas[i]) != "HUNTERA" || partys.Ativa.contas.Contains(config.contas[i].nome);
        }

        void ReabastecerSeletor()
        {
            montandoSeletor = true;
            seletorParty.Items.Clear();
            foreach (var p in partys.lista) seletorParty.Items.Add(p.nome);
            seletorParty.SelectedIndex = Math.Max(0, partys.lista.FindIndex(p => p.id == partys.ativa));
            montandoSeletor = false;
        }

        void TrocarParty(string id)
        {
            if (partys.ativa == id) return;
            partys.ativa = id;
            partys.Salvar();
            PrepararPasta();
            SincronizarParty();
            registroLido = null;
            bool emGrade = grade != null;
            Organizar();
            int primeira = Enumerable.Range(0, config.contas.Count).FirstOrDefault(i => Grupo(config.contas[i]) == "HUNTERA" && NaParty(i));
            if (!NaParty(atual) || emGrade) Mostrar(primeira);       // a conta em tela é de outra party: mostra a primeira desta
            if (emGrade && partys.Ativa.contas.Count > 0) AlternarGrade();   // a grade mostra as contas da party nova
            AplicarEstadoDaParty();
        }

        // cada party tem a própria pasta; só o que é do jogo é copiado para ela (party2.py)
        string NomeDaPasta { get { var p = partys == null ? null : partys.Ativa; return p == null || p.bot == "principal" ? "" : p.bot == "farm" ? "party2" : "party_" + System.Text.RegularExpressions.Regex.Replace(p.id, "[^A-Za-z0-9_]", ""); } }
        string Dados { get { var n = NomeDaPasta; return n == "" ? raiz : Path.Combine(raiz, n); } }
        void PrepararPasta()
        {
            if (NomeDaPasta == "") return;
            string erro = Bot.Python(raiz, "\"" + Path.Combine(raiz, "party2.py") + "\" preparar " + NomeDaPasta, 30000);
            if (!string.IsNullOrEmpty(erro) && !Directory.Exists(Dados)) Aviso.Show(this, "Não consegui criar a pasta desta party: " + erro, "Hubs Idle");
        }

        // party que não é a principal se lê sozinha: onde está, o que veste, o que tem liberado (sincronizar.py)
        int sincronizando; Timer relogioParty;
        void SincronizarParty()
        {
            if (NomeDaPasta == "") return;
            if (System.Threading.Interlocked.Exchange(ref sincronizando, 1) == 1) return;
            string pasta = NomeDaPasta, dados = Dados;
            System.Threading.ThreadPool.QueueUserWorkItem(delegate
            {
                Bot.Python(raiz, "\"" + Path.Combine(raiz, "party2.py") + "\" preparar " + pasta, 60000);
                Bot.Python(dados, "-X utf8 \"" + Path.Combine(dados, "sincronizar.py") + "\"", 900000);
                sincronizando = 0;
                if (!IsDisposed) try { BeginInvoke((Action)AplicarEstadoDaParty); } catch (Exception) { }
            });
        }

        void LigarSincronia()
        {
            if (relogioParty != null) return;
            relogioParty = new Timer { Interval = 20000 };       // a primeira logo depois de abrir, as outras a cada 10 minutos
            relogioParty.Tick += delegate { relogioParty.Interval = 600000; SincronizarParty(); };
            relogioParty.Start();
        }

        string ArqImbu { get { return Path.Combine(Dados, "conhecimento", "imbuements.json"); } }

        System.Collections.Generic.Dictionary<string, object> LerImbu()
        {
            try { return new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(ArqImbu, Encoding.UTF8)) ?? new Dictionary<string, object>(); }
            catch (Exception) { return new Dictionary<string, object>(); }
        }

        // Espada, machado ou clava: o bot treina essa skill e não troca o knight para arma de outro tipo
        ComboBox listaArma; bool montandoArma;
        static readonly string[] TiposDeArma = { "sword", "axe", "club" };
        string ArqArma { get { return Path.Combine(Dados, "conhecimento", "arma_ek.json"); } }

        Dictionary<string, object> LerArmas()
        {
            try { return new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(ArqArma, Encoding.UTF8)) ?? new Dictionary<string, object>(); }
            catch (Exception) { return new Dictionary<string, object>(); }
        }

        // cada party tem o seu knight: mostra a escolha da que está selecionada
        void MostrarArmaDaParty()
        {
            if (listaArma == null) return;
            var d = LerArmas();
            int atual = d.ContainsKey("principal") ? Math.Max(0, Array.IndexOf(TiposDeArma, Convert.ToString(d["principal"]))) : 0;
            montandoArma = true; listaArma.SelectedIndex = atual; montandoArma = false;
            listaArma.Enabled = true;
        }

        void MontarArmaDoKnight(Control sec)
        {
            var linha = Fila(sec);
            var rotulo = new Label { Text = "Arma do knight", AutoSize = true, ForeColor = Texto, Font = new Font("Segoe UI", 9F), Margin = new Padding(4, 7, 6, 0) };
            linha.Controls.Add(rotulo);
            var lista = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 125, FlatStyle = FlatStyle.Flat, BackColor = Fundo, ForeColor = Texto };
            lista.Items.AddRange(new object[] { "Espada", "Machado", "Clava" });
            lista.SelectedIndex = 0;
            listaArma = lista;
            lista.SelectedIndexChanged += delegate
            {
                if (montandoArma) return;
                var d = LerArmas();
                d["principal"] = TiposDeArma[lista.SelectedIndex];
                try { File.WriteAllText(ArqArma, new JavaScriptSerializer().Serialize(d), new UTF8Encoding(false)); }
                catch (Exception erro) { Aviso.Show("Não consegui gravar a arma do knight: " + erro.Message); return; }
                Anotar("Hubs Idle: arma do knight (" + partys.Ativa.nome + "): " + lista.Text);
            };
            linha.Controls.Add(lista);
            Dica(lista, "Com que tipo de arma o knight joga. O bot treina essa skill e não troca para outro tipo. Com machado ou clava, ele fica com a arma que você vestiu, também nos bosses.");
        }

        void GravarImbuements()
        {
            var d = LerImbu();
            foreach (var c in partys.Ativa.contas) d[c] = caixaImbu.Checked;
            try { File.WriteAllText(ArqImbu, new JavaScriptSerializer().Serialize(d), new UTF8Encoding(false)); } catch (Exception) { }
            Anotar("Hubs Idle: imbuements " + (caixaImbu.Checked ? "ligados" : "desligados") + " para " + partys.Ativa.nome);
        }

        void AplicarEstadoDaParty()
        {
            LigarSincronia();
            MostrarArmaDaParty();
            if (caixaImbu != null)
            {
                var d = LerImbu();
                bool todos = partys.Ativa.contas.Count > 0 && partys.Ativa.contas.All(c => !d.ContainsKey(c) || Convert.ToBoolean(d[c]));
                montandoSeletor = true; caixaImbu.Checked = todos; montandoSeletor = false;
                caixaImbu.Enabled = true;
            if (botaoTransferir != null) botaoTransferir.Enabled = partys.Ativa.bot == "principal";      // enviar gold é da party principal
            }
            // o botão mostra a caçada da party escolhida
            foreach (var b in botoesPrincipal) if (b.Text.StartsWith("◎")) b.Text = "◎  Caçada: " + CacadaDialog.Atual(Dados);
            bool principal = partys.Ativa.bot == "principal";
            foreach (var b in botoesPrincipal)
            {
                b.Visible = true;
            }
            botaoLigar.Enabled = partys.Ativa.bot != "";
            StatusDaParty();
        }

        void StatusDaParty()
        {
            var p = partys.Ativa;
            if (p.bot == "farm")
            {
                AdotarFarm();
                bool desligando = FarmLigado && (File.Exists(Path.Combine(raiz, "conhecimento", "parar_farm.flag")) || File.Exists(Path.Combine(raiz, "party2", "conhecimento", "parar.flag")));
                situacao.Text = desligando ? "●  Desligando (cidade)..." : FarmLigado ? "●  Bot ligado" : "●  Bot desligado";
                situacao.ForeColor = desligando ? Ouro : FarmLigado ? Cor("#46c882") : Fraco;
                modoBot.Visible = false;
                botaoPausar.ForeColor = FarmLigado ? Texto : Fraco;
                botaoDesligar.ForeColor = FarmLigado ? Cor("#ffb4b4") : Fraco;
            }
            else if (p.bot == "")
            {
                situacao.Text = "●  Esta party ainda não tem bot";
                situacao.ForeColor = Fraco;
                modoBot.Visible = false;
                botaoPausar.ForeColor = Fraco;
                botaoDesligar.ForeColor = Fraco;
            }
        }

        void LigarSel()
        {
            var b = partys.Ativa.bot;
            if (b == "principal") Ligar();
            else if (b == "farm") { AdotarFarm(); if (!FarmLigado) AlternarFarm(); }
            else Aviso.Show(this, "Esta party ainda não tem um bot. Por enquanto só a party do bot principal e a da FARM têm.", "Hubs Idle");
        }

        void PausarSel()
        {
            var b = partys.Ativa.bot;
            if (b == "principal") Pausar();
            else if (b == "farm") { AdotarFarm(); if (FarmLigado) try { botFarm.Kill(); } catch (Exception) { } }
        }

        void DesligarSel()
        {
            var b = partys.Ativa.bot;
            if (b == "principal") Desligar();
            else if (b == "farm") { AdotarFarm(); if (FarmLigado) PararFarm(); }
        }

        string Perguntar(string titulo, string atualTexto)
        {
            using (var f = new Form())
            {
                f.Text = titulo; f.StartPosition = FormStartPosition.CenterParent; f.FormBorderStyle = FormBorderStyle.FixedDialog;
                f.MaximizeBox = false; f.MinimizeBox = false; f.ShowInTaskbar = false; f.ClientSize = new Size(320, 96);
                f.BackColor = Painel; f.ForeColor = Texto;
                var caixa = new TextBox { Left = 14, Top = 14, Width = 292, Text = atualTexto, MaxLength = 24, BackColor = Fundo, ForeColor = Texto, BorderStyle = BorderStyle.FixedSingle };
                var ok = new Button { Text = "Salvar", Left = 150, Top = 52, Width = 74, DialogResult = DialogResult.OK, FlatStyle = FlatStyle.Flat, BackColor = Ouro, ForeColor = Fundo };
                var cancela = new Button { Text = "Cancelar", Left = 232, Top = 52, Width = 74, DialogResult = DialogResult.Cancel, FlatStyle = FlatStyle.Flat };
                f.Controls.Add(caixa); f.Controls.Add(ok); f.Controls.Add(cancela);
                f.AcceptButton = ok; f.CancelButton = cancela;
                caixa.SelectAll();
                return f.ShowDialog(this) == DialogResult.OK ? caixa.Text.Trim() : null;
            }
        }

        void RenomearParty()
        {
            var nome = Perguntar("Nome da party", partys.Ativa.nome);
            if (string.IsNullOrEmpty(nome)) return;
            partys.Ativa.nome = nome;
            partys.Salvar();
            ReabastecerSeletor();
        }

        void NovaParty()
        {
            var n = partys.Nova();
            partys.ativa = n.id;
            partys.Salvar();
            ReabastecerSeletor();
            Organizar();
            AplicarEstadoDaParty();
        }

        void ExcluirParty()
        {
            var p = partys.Ativa;
            if (partys.lista.Count < 2 || p.bot == "principal")
            {
                Aviso.Show(this, "A party principal não pode ser excluída. Escolha a outra party na lista e clique no ✕.", "Hubs Idle");
                return;
            }
            if (p.bot == "farm") { AdotarFarm(); if (FarmLigado) { Aviso.Show(this, "O bot desta party está ligado: desligue antes de excluir.", "Hubs Idle"); return; } }
            var tirar = false;
            if (p.contas.Count == 0)
            {
                if (Aviso.Show(this, "Excluir a " + p.nome + "?", "Hubs Idle", MessageBoxButtons.YesNo) != DialogResult.Yes) return;
            }
            else
            {
                var r = Aviso.Show(this, "Excluir a " + p.nome + "?\n\nSim: tira também da lateral as contas dela (" + string.Join(", ", p.contas) +
                    "). O login fica guardado.\nNão: as contas passam para a party principal.", "Hubs Idle", MessageBoxButtons.YesNoCancel);
                if (r == DialogResult.Cancel) return;
                tirar = r == DialogResult.Yes;
            }
            if (tirar)
                foreach (var nome in p.contas.ToArray())
                {
                    int i = config.contas.FindIndex(c => c.nome == nome);
                    p.contas.Remove(nome);
                    if (i >= 0 && telas.Count > 1) RemoverConta(i);
                }
            partys.Excluir(p);
            partys.Salvar();
            if (grade != null) AlternarGrade();
            ReabastecerSeletor();
            Organizar();
            Mostrar(Math.Max(0, Enumerable.Range(0, config.contas.Count).FirstOrDefault(i => Grupo(config.contas[i]) == "HUNTERA" && NaParty(i))));
            AplicarEstadoDaParty();
        }

        void MontarMoverParty(ToolStripMenuItem m, Conta conta)
        {
            m.DropDownItems.Clear();
            foreach (var p in partys.lista)
            {
                var destino = p;
                var item = new ToolStripMenuItem(p.nome) { Checked = p.contas.Contains(conta.nome) };
                item.Click += delegate
                {
                    partys.Mover(conta.nome, destino);
                    partys.Salvar();
                    Organizar();
                    if (!NaParty(atual))
                    {
                        int primeira = Enumerable.Range(0, config.contas.Count).FirstOrDefault(i => Grupo(config.contas[i]) == "HUNTERA" && NaParty(i));
                        Mostrar(primeira);
                    }
                };
                m.DropDownItems.Add(item);
            }
        }

        void AdotarFarm()
        {
            if (FarmLigado) return;
            // o bot antigo (só caça) pode ainda estar ligado: adotado para poder desligar, nunca os dois juntos
            foreach (var arq in new[] { Path.Combine(raiz, "party2", "conhecimento", "bot.pid"), Path.Combine(raiz, "conhecimento", "farm.pid") })
                try
                {
                    int pid;
                    if (!File.Exists(arq) || !int.TryParse(File.ReadAllText(arq).Trim(), out pid)) continue;
                    var p = Process.GetProcessById(pid);
                    if (!p.HasExited && p.ProcessName.StartsWith("python", StringComparison.OrdinalIgnoreCase)) { botFarm = p; return; }
                }
                catch (Exception) { }
        }

        void PararFarm()      // sai da caçada, treina e para (os dois avisos: bot novo e antigo)
        {
            Directory.CreateDirectory(Path.Combine(raiz, "party2", "conhecimento"));
            File.WriteAllText(Path.Combine(raiz, "party2", "conhecimento", "parar.flag"), "");
            File.WriteAllText(Path.Combine(raiz, "conhecimento", "parar_farm.flag"), "");
        }

        void AlternarFarm()
        {
            AdotarFarm();
            try
            {
                if (FarmLigado)
                {
                    PararFarm();
                    return;
                }
                string python = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Programs\Python\Python313\pythonw.exe");
                if (!File.Exists(python)) python = "pythonw.exe";
                string flag = Path.Combine(raiz, "conhecimento", "parar_farm.flag");
                if (File.Exists(flag)) File.Delete(flag);
                flag = Path.Combine(raiz, "party2", "conhecimento", "parar.flag");
                if (File.Exists(flag)) File.Delete(flag);
                var inicio = new ProcessStartInfo(python, "\"" + Path.Combine(raiz, "party2.py") + "\"");
                inicio.WorkingDirectory = raiz;
                inicio.UseShellExecute = false;
                inicio.EnvironmentVariables["HUNTERA_PORTA"] = "9223";
                botFarm = Process.Start(inicio);
            }
            catch (Exception erro) { Aviso.Show("Bot da FARM: " + erro.Message); }
            AtualizarFarm();
        }

        void AtualizarFarm() { AdotarFarm(); }

        void Ligar()
        {
            if (Ligado) return;
            try
            {
                string python = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Programs\Python\Python313\pythonw.exe");
                if (!File.Exists(python)) python = "pythonw.exe";
                File.Delete(Path.Combine(raiz, "conhecimento", "parar.flag"));
                var inicio = new ProcessStartInfo(python, "\"" + Path.Combine(raiz, "bot_hub.py") + "\"");
                inicio.WorkingDirectory = raiz;
                inicio.UseShellExecute = false;
                inicio.EnvironmentVariables["HUNTERA_PORTA"] = "9223";
                bot = Process.Start(inicio);
                Atualizar();
            }
            catch (Exception erro) { Aviso.Show("Não consegui ligar o bot: " + erro.Message); }
        }

        void Pausar()
        {
            paradaPedida = true;
            if (Ligado) try { bot.Kill(); } catch (Exception) { }
        }

        // Pede ao bot: os quatro vão à cidade e treinam até a stamina encher (mesmo com stamina sobrando)
        void Pedir(string flagPrincipal, string flagFarm, string nota)
        {
            string pasta = Path.Combine(raiz, "conhecimento");
            if (partys.Ativa.bot == "farm")
            {
                AdotarFarm();
                if (FarmLigado && File.Exists(Path.Combine(raiz, "conhecimento", "farm.pid")) && !File.Exists(Path.Combine(raiz, "party2", "conhecimento", "bot.pid")))
                { Aviso.Show(this, "A FARM ainda está com o bot antigo. Clique em Desligar, espere parar e clique em Ligar bot.", "Hubs Idle"); return; }
                if (!FarmLigado) PrepararPasta();
                Directory.CreateDirectory(Path.Combine(Dados, "conhecimento"));
                File.WriteAllText(Path.Combine(Dados, "conhecimento", flagPrincipal), "");
                if (!FarmLigado) AlternarFarm();
            }
            else if (partys.Ativa.bot == "principal")
            {
                if (File.Exists(Path.Combine(pasta, "ocupado.flag"))) { Aviso.Show(this, "Boss em andamento: não saio agora.", "Hubs Idle"); return; }
                File.WriteAllText(Path.Combine(pasta, flagPrincipal), "");
                if (!Ligado) Ligar();
            }
            else return;
            Anotar("Hubs Idle: " + nota);
        }

        void CacadaDaFarm()
        {
            string arq = Path.Combine(raiz, "farm.json");
            string txt = File.ReadAllText(arq, Encoding.UTF8);
            var m = System.Text.RegularExpressions.Regex.Match(txt, "\"local\"\\s*:\\s*\"([^\"]*)\"");
            var novo = Perguntar("Caçada da FARM (nome igual ao do jogo)", m.Success ? m.Groups[1].Value : "");
            if (string.IsNullOrEmpty(novo) || (m.Success && novo == m.Groups[1].Value)) return;
            if (!m.Success) return;
            File.WriteAllText(arq, txt.Substring(0, m.Groups[1].Index) + novo.Replace("\"", "") + txt.Substring(m.Groups[1].Index + m.Groups[1].Length), new UTF8Encoding(false));
            Anotar("Hubs Idle: caçada da FARM trocada para " + novo + " (vale no próximo ciclo; se ela já caça, use Treinar e depois Caçar)");
        }

        void MelhorEquipamento()
        {
            using (var d = new MelhorDialog(Dados)) d.ShowDialog(this);
        }

        void TreinarNaCidade() { Pedir("treinar.flag", "", "treino na cidade pedido"); }
        void CacarAgora() { Pedir("cancelar_treino.flag", "", "caçar pedido"); }
        void ChecarBosses(bool depoisCacar) { Pedir(depoisCacar ? "bosses_cacar.flag" : "bosses.flag", "", depoisCacar ? "bosses e depois caçar pedido" : "checagem de bosses pedida"); }

        static string NomeModo(string v)
        {
            switch (v)
            {
                case "CACANDO": return "Caçando";
                case "TREINANDO": return "Treinando na cidade";
                case "BOSSES": return "Bosses";
                case "PREPARANDO_CIDADE": return "Indo para a cidade";
                case "CHECKLIST_PRE_SAIDA": return "Checklist antes de sair";
                case "DESPACHANDO": return "Despachando";
                case "RECONECTANDO": return "Reconectando";
                case "DESCONECTADO": return "Desconectado";
                case "ENCERRANDO": return "Encerrando";
                default: return v.Replace('_', ' ');
            }
        }

        void Desligar()
        {
            paradaPedida = true;
            if (Ligado) File.WriteAllText(Path.Combine(raiz, "conhecimento", "parar.flag"), "");
        }

        // ---------- o que muda a cada 2 segundos ----------
        // Bot ligado por fora do Hub (terminal, Claude): adota o processo pelo conhecimento\bot.pid
        void AdotarBot()
        {
            if (Ligado) return;
            try
            {
                string arq = Path.Combine(raiz, "conhecimento", "bot.pid");
                if (!File.Exists(arq)) return;
                int pid;
                if (!int.TryParse(File.ReadAllText(arq).Trim(), out pid)) return;
                var p = Process.GetProcessById(pid);
                if (!p.HasExited && p.ProcessName.StartsWith("python", StringComparison.OrdinalIgnoreCase)) bot = p;
            }
            catch (Exception) { }
        }

        void Atualizar()
        {
            menuLateral.SuspendLayout();
            try { AtualizarInterno(); }
            finally { menuLateral.ResumeLayout(true); }
        }

        void AtualizarInterno()
        {
            AdotarBot();
            AtualizarFarm();
            bool desligando = Ligado && File.Exists(Path.Combine(raiz, "conhecimento", "parar.flag"));
            string pulso = "", modo = "";
            if (Ligado)
            {
                try
                {
                    var est = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(
                        File.ReadAllText(Path.Combine(raiz, "conhecimento", "estado.json"), Encoding.UTF8));
                    if (est != null && est.ContainsKey("hora"))
                    {
                        double epoch = Convert.ToDouble(est["hora"]);
                        double agora = (DateTime.UtcNow - new DateTime(1970, 1, 1)).TotalSeconds;
                        int seg = Math.Max(0, (int)(agora - epoch));
                        pulso = "  ·  " + seg + "s";
                    }
                    if (est != null && est.ContainsKey("estado_motor") && est["estado_motor"] != null) modo = NomeModo(est["estado_motor"].ToString());
                }
                catch (Exception) { }
            }
            situacao.Text = desligando ? "●  Desligando (cidade)..." : Ligado ? "●  Bot ligado" + pulso : "●  Bot desligado";
            situacao.ForeColor = desligando ? Ouro : Ligado ? Cor("#46c882") : Fraco;
            modoBot.Visible = Ligado && modo != "";
            modoBot.Text = "Modo: " + modo;
            modoBot.ForeColor = Ligado ? Texto : Fraco;
            botaoPausar.ForeColor = Ligado ? Texto : Fraco;
            botaoDesligar.ForeColor = Ligado ? Cor("#ffb4b4") : Fraco;
            StatusDaParty();
            int cacando = AtualizarCartoes();
            LerMetricas();
            LerRegistro();
            VigiarRegistro();
            VigiarBot();
            VigiarPendencias();
            MedirUso(cacando);
            voltas++;
            if (voltas % 15 == 1) MedirContas();
            if (voltas % 5 == 0) LerContas();
            Entrar();
            if (WindowState != ultimoEstadoJanela || voltas % 2 == 0)
            {
                ultimoEstadoJanela = WindowState;
                Quadros();
            }
            if ((DateTime.Now - ultimaLimpeza).TotalMinutes >= 10) LimparMemoria(false);
        }

        // ---------- level, carga e stamina lidos da própria tela (com ou sem bot) ----------
        const string LerHuntera = @"(function(){var c=document.querySelector('.header-character-id'); if(!c) return null;
            var n=c.innerText.match(/LV\s*(\d+)/i), p=document.querySelector('.inventory-capacity strong'), m=p&&p.title.match(/([\d.]+) de ([\d.]+)/);
            var visivel=function(s){return [].slice.call(document.querySelectorAll(s)).filter(function(e){return e.getBoundingClientRect().width})[0]};
            var r=visivel('.hud-stamina-clock'), s=r&&r.innerText.match(/(\d+):(\d+)/);
            return {nivel:n?+n[1]:0, carga:m?m[1]/m[2]:-1, stamina:s?+s[1]+s[2]/60:-1, cacando:!!visivel('#nav-leave-hunt')};})()";
        const string LerMidgard = @"(function(){var lv=document.querySelector('.sg-lv'), chips=[].slice.call(document.querySelectorAll('.sg-hchip'));
            var n=function(x){return parseFloat(x.replace(/\./g,'').replace(',','.'));};
            if(lv||chips.length){
                var lt=lv?lv.innerText:'', b=lt.match(/\bBASE\s*(\d+)(?![\d,%])/i), c=lt.match(/\bCLASSE\s*(\d+)(?![\d,%])/i);
                var carga=-1, items=document.querySelectorAll('.sg-purse-item');
                for(var i=0;i<items.length;i++){var it=items[i].innerText; if(it.indexOf('/')>=0){var m=it.match(/([\d.,]+)\s*\/\s*([\d.,]+)/); if(m){var cur=n(m[1]), mx=n(m[2]); if(mx>0&&!isNaN(cur)){carga=cur/mx; break;}}}}
                var exp=-1, exps=document.querySelectorAll('.sg-exp');
                for(var i=0;i<exps.length;i++){var em=exps[i].innerText.match(/BASE\s*([\d.,]+)%/i); if(em){var ev=parseFloat(em[1].replace(',','.')); if(!isNaN(ev)){exp=ev; break;}}}
                var cacando=false, st=chips.concat([].slice.call(document.querySelectorAll('.mgmc-st')));
                for(var i=0;i<st.length;i++){if(st[i].innerText.toLowerCase().indexOf('caçando')>=0){cacando=true; break;}}
                var equipe=(chips.map(function(x){return x.innerText;}).join(' ').match(/\bNv\.\s*\d+/gi)||[]).map(function(x){return x.match(/\d+/)[0];}).join(' · ');
                return b||equipe||exp>=0||carga>=0||cacando?{nivel:b?+b[1]:0, classe:c?+c[1]:0, equipe:equipe, carga:carga, exp:exp, cacando:cacando}:null;
            }
            var t=document.body.innerText, b=t.match(/\bBASE\s*\n\s*(\d+)(?![\d,%])/i), c=t.match(/\bCLASSE\s*\n\s*(\d+)(?![\d,%])/i);
            var e=(t.match(/\bNv\.\s*\d+/g)||[]).map(function(x){return x.match(/\d+/)[0];}).join(' · '), p=t.match(/\b(?:PESO|CARGA)\b[^\d]{0,12}(\d[\d.]*(?:,\d+)?)\s*\/\s*(\d[\d.]*(?:,\d+)?)/i);
            return b||e?{nivel:b?+b[1]:0, classe:b&&c?+c[1]:0, equipe:e, carga:p&&n(p[2])?n(p[1])/n(p[2]):-1, exp:-1, cacando:false}:null;})()";

        static async System.Threading.Tasks.Task<string> ScriptComTimeout(WebView2 tela, string js, int ms = 2500)
        {
            var t = tela.CoreWebView2.ExecuteScriptAsync(js);
            if (await System.Threading.Tasks.Task.WhenAny(t, System.Threading.Tasks.Task.Delay(ms)) == t)
                return await t;
            return null;
        }

        async void LerContas()
        {
            if (lendoContas) return;
            lendoContas = true;
            try
            {
                var leitor = new JavaScriptSerializer();
                for (int i = 0; i < telas.Count; i++)
                {
                    var tela = telas[i];
                    if (tela.CoreWebView2 == null || tela.Source == null) continue;
                    var host = tela.Source.Host;
                    var js = host.EndsWith("huntera.com.br") ? LerHuntera : host.EndsWith("midgardidle.online") ? LerMidgard : null;
                    if (js == null) continue;
                    try
                    {
                        var bruto = await ScriptComTimeout(tela, js);
                        if (bruto == null) continue;
                        var dados = leitor.Deserialize<Dictionary<string, object>>(bruto);
                        if (!usos.ContainsKey(tela)) continue;
                        var antes = usos[tela].lido;
                        if (js == LerMidgard && Numero(dados, "nivel", 0) == 0 && Numero(antes, "nivel", 0) > 0 && dados != null)      // menu aberto esconde o principal
                        {
                            dados["nivel"] = antes["nivel"];
                            dados["classe"] = antes["classe"];
                            if (Numero(dados, "exp", -1) < 0 && antes.ContainsKey("exp")) dados["exp"] = antes["exp"];
                        }
                        usos[tela].lido = dados;      // null quando não está dentro do jogo
                        var uso = usos[tela];
                        if (dados != null)
                        {
                            uso.entrou = true;
                            uso.fora = 0;
                            if (uso.nivelInicial == 0) uso.nivelInicial = (int)Numero(dados, "nivel", 0);
                        }
                        else if (uso.entrou && ++uso.fora == 10)     // cerca de 1 min: recarga normal não avisa
                            Avisar("Conta fora do jogo", config.contas[i].nome + " saiu do jogo.");
                    }
                    catch (Exception) { }
                }
            }
            finally { lendoContas = false; }
        }

        static double Numero(Dictionary<string, object> d, string nome, double falta)
        {
            return d != null && d.ContainsKey(nome) ? Convert.ToDouble(d[nome]) : falta;
        }

        int AtualizarCartoes()
        {
            int cacando = 0;
            for (int i = 0; i < telas.Count; i++)
            {
                var url = telas[i].Source == null ? "" : telas[i].Source.AbsolutePath;
                bool huntera = telas[i].Source == null || telas[i].Source.Host.EndsWith("huntera.com.br");
                var uso = usos[telas[i]];
                if (uso.desativada)
                {
                    cartoes[i].Update("Desativada  ·  botão direito > Ativar", false, -1, "");
                    continue;
                }
                string status = !huntera ? "" : url.StartsWith("/game") ? "No jogo" : url.StartsWith("/login") ? "Faça o login" : url.StartsWith("/characters") ? "Escolha o personagem" : "Carregando";
                double carga = -1;
                string direita = "";
                var d = uso.lido;
                if (!huntera) status = Regras.EstadoMidgard(uso.entrou, d != null);
                if (d != null)
                {
                    double peso = Numero(d, "carga", -1), horas = Numero(d, "stamina", -1), classe = Numero(d, "classe", 0), exp = Numero(d, "exp", -1);
                    int nivel = (int)Numero(d, "nivel", 0);
                    if (huntera)
                    {
                        if (d.ContainsKey("cacando"))
                        {
                            bool caca = Convert.ToBoolean(d["cacando"]);
                            if (caca && config.contas[i].nome != "FARM") cacando++;
                            status = caca ? "Caçando" : "No jogo";
                        }
                        if (peso >= 0) { carga = peso; status += "  ·  carga " + Math.Round(peso * 100) + "%"; }
                    }
                    else
                    {
                        bool cacaMid = d.ContainsKey("cacando") && Convert.ToBoolean(d["cacando"]);
                        status = cacaMid ? "Caçando" : "No jogo";
                        if (classe > 0) status += "  ·  cl " + classe;
                        if (peso >= 0) { carga = peso; status += "  ·  carga " + Math.Round(peso * 100) + "%"; }
                    }
                    int ganhos = uso.nivelInicial > 0 ? nivel - uso.nivelInicial : 0;
                    if (ganhos > 0) status += (status.Length > 0 ? "  ·  " : "") + "+" + ganhos + " lv";
                    if (d.ContainsKey("equipe") && (string)d["equipe"] != "") status += (status.Length > 0 ? "  ·  " : "") + "Nv " + d["equipe"];
                    if (horas >= 0) { var h = TimeSpan.FromHours(horas); direita = (int)h.TotalHours + "h" + h.Minutes.ToString("00"); }
                    if (exp >= 0 && nivel > 0)
                    {
                        double prog = nivel + exp / 100.0;
                        if (uso.progInicial < 0 || prog < uso.progInicial)
                        {
                            uso.progInicial = prog;
                            uso.horaProg = DateTime.Now;
                        }
                        if ((DateTime.Now - uso.horaProg).TotalMinutes >= 2 && (prog - uso.progInicial) >= 0.002)
                        {
                            double horasRestantes = (1.0 - exp / 100.0) / ((prog - uso.progInicial) / (DateTime.Now - uso.horaProg).TotalHours);
                            string eta = Regras.FormatarEta(horasRestantes);
                            if (eta != "") direita = direita == "" ? eta : eta + "  ·  " + direita;
                        }
                    }
                }
                if (uso.megas > 0) direita = (uso.megas > config.limiteMB ? "! " : "") + (uso.megas / 1024).ToString("0.0") + " GB" + (direita == "" ? "" : "  ·  " + direita);
                if (uso.fps >= 0) status += (status.Length > 0 ? "  ·  " : "") + uso.fps + " fps";
                cartoes[i].Level = (int)Numero(d, "nivel", 0);
                cartoes[i].Update(status, url.Length > 0 && !url.StartsWith("/login"), carga, direita);
            }
            return cacando;
        }

        void LerMetricas()
        {
            try
            {
                string arq = Path.Combine(Dados, "conhecimento", "medicoes.jsonl");
                if (!File.Exists(arq)) { metricas.Visible = false; return; }
                DateTime mod = File.GetLastWriteTimeUtc(arq);
                if (mod == horaMetricas) return;
                horaMetricas = mod;
                string ultima = null;
                using (var fs = new FileStream(arq, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
                {
                    long len = Math.Min(4096, fs.Length);
                    if (len == 0) { metricas.Visible = false; return; }
                    fs.Seek(-len, SeekOrigin.End);
                    using (var sr = new StreamReader(fs, Encoding.UTF8))
                    {
                        string linha;
                        while ((linha = sr.ReadLine()) != null)
                            if (linha.Trim().Length > 0) ultima = linha.Trim();
                    }
                }
                if (ultima == null) { metricas.Visible = false; return; }
                var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(ultima);
                if (d == null) return;
                double xp = Numero(d, "xp_h", -1);
                double saldo = Numero(d, "saldo_h", 0);
                double dpsTotal = 0;
                if (d.ContainsKey("dps") && d["dps"] is Dictionary<string, object>)
                {
                    var dpsMap = (Dictionary<string, object>)d["dps"];
                    foreach (var kv in dpsMap) dpsTotal += Convert.ToDouble(kv.Value);
                }
                if (xp < 0) return;
                string txt = "XP " + (xp / 1000000.0).ToString("0.0", CultureInfo.InvariantCulture) + "kk/h"
                    + "  ·  Saldo " + (saldo >= 0 ? "+" : "") + (saldo / 1000000.0).ToString("0.0", CultureInfo.InvariantCulture) + "kk/h";
                if (dpsTotal > 0)
                    txt += "  ·  " + (dpsTotal / 1000.0).ToString("0.0", CultureInfo.InvariantCulture) + "k/s";
                metricas.Text = txt;
                metricas.Visible = true;
            }
            catch (Exception) { }
        }

        void LerRegistro()
        {
            try
            {
                string tudo;
                using (var f = new FileStream(Path.Combine(Dados, "hunt.log"), FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
                {
                    f.Seek(-Math.Min(8192, f.Length), SeekOrigin.End);
                    tudo = new StreamReader(f, Encoding.UTF8).ReadToEnd();
                }
                if (tudo == registroLido) return;
                registroLido = tudo;
                bool noTopo = atividade.TextLength == 0 || atividade.GetCharIndexFromPosition(new Point(1, 1)) < 40;
                var linhas = tudo.Split(new[] { '\n' }, StringSplitOptions.RemoveEmptyEntries);
                Redesenho.Parar(atividade);
                atividade.Clear();
                for (int i = linhas.Length - 1; i >= Math.Max(1, linhas.Length - 30); i--)    // o mais novo em cima
                {
                    var l = linhas[i].Trim();
                    if (l.Length < 17) continue;
                    var texto = l.Substring(16);
                    atividade.SelectionColor = Ouro;
                    atividade.AppendText(l.Substring(6, 5) + "  ");
                    string min = texto.ToLowerInvariant();
                    Color corLinha = Texto;
                    if (texto.StartsWith("ERRO") || texto.StartsWith("MORTE")) corLinha = Cor("#e65a5a");
                    else if (texto.StartsWith("AVISO") || texto.StartsWith("PARADO")) corLinha = Cor("#e0a050");
                    else if (min.Contains("despacho") || min.Contains("drop raro") || min.Contains("transferido")) corLinha = Cor("#55c58a");
                    atividade.SelectionColor = corLinha;
                    atividade.AppendText(texto + "\n\n");
                }
                if (noTopo)
                {
                    atividade.Select(0, 0);
                    atividade.ScrollToCaret();
                }
                Redesenho.Voltar(atividade);
            }
            catch (Exception) { }
        }

        void MedirUso(int cacando)
        {
            var envs = Ambientes();
            if (envs.Count == 0) return;
            long memoria = 0;
            double cpu = 0;
            var ids = new HashSet<int>();
            ids.Add(Process.GetCurrentProcess().Id);
            foreach (var env in envs)
                foreach (var p in env.GetProcessInfos()) ids.Add(p.ProcessId);
            foreach (var id in ids)
            {
                try
                {
                    using (var p = Process.GetProcessById(id))
                    {
                        memoria += p.PrivateMemorySize64;
                        cpu += p.TotalProcessorTime.TotalSeconds;
                    }
                }
                catch (Exception) { }
            }
            var agora = DateTime.Now;
            double uso = Math.Max(0, (cpu - cpuAntes) / (agora - horaAntes).TotalSeconds / Environment.ProcessorCount * 100);
            cpuAntes = cpu;
            horaAntes = agora;
            var naTela = usos[telas[atual]].fps;
            rodape.Text = (naTela >= 0 ? "Na tela " + naTela + " fps     " : "") + "Caçando " + cacando + "/4     Memória " + (memoria / 1073741824.0).ToString("0.0") + " GB     Processador " + Math.Round(uso) + "%     Limite por conta " + (config.limiteMB / 1024.0).ToString("0.0") + " GB";
        }

        // ---------- quadros por segundo ----------
        static readonly string Fps = File.ReadAllText(Path.Combine(Application.StartupPath, "fps.js"), Encoding.UTF8);

        void RotularEconomia()
        {
            botaoFps.Text = FpsDe(atual) == 0 ? "FPS: livre" : "FPS: " + FpsDe(atual);
            botaoEconomia.Text = config.economia ? "✔ Economia: sim" : "Economia: não";
            botaoEconomia.ForeColor = config.economia ? Cor("#46c882") : Fraco;
            if (botaoGrafico != null) botaoGrafico.Text = config.somenteAtiva ? "Gráf.: ativa" : "Gráf.: todas";
        }

        int FpsDe(int i) { return config.contas[i].fps >= 0 ? config.contas[i].fps : config.fpsTela; }

        void TrocarGrafico()
        {
            config.somenteAtiva = !config.somenteAtiva;
            config.Salvar(arquivoContas);
            RotularEconomia();
            Quadros();
        }

        void TrocarFps()      // livre -> 60 -> 30 -> 15 -> livre; vale para as contas do mesmo jogo
        {
            int f = FpsDe(atual), novo = f == 0 ? 60 : f == 60 ? 30 : f == 30 ? 15 : 0;
            foreach (var c in config.contas)
                if (Grupo(c) == Grupo(config.contas[atual])) c.fps = novo;
            config.Salvar(arquivoContas);
            RotularEconomia();
            Quadros();
        }

        void TrocarEconomia()
        {
            config.economia = !config.economia;
            config.Salvar(arquivoContas);
            RotularEconomia();
            Quadros();
        }

        async void Quadros()
        {
            if (atualizandoQuadros) return;
            atualizandoQuadros = true;
            try
            {
                for (int i = 0; i < telas.Count; i++)
                {
                    var tela = telas[i];
                    if (tela.CoreWebView2 == null) continue;
                    bool naFrente = WindowState != FormWindowState.Minimized && NaFrente(i);
                    bool pausar = !naFrente && config.somenteAtiva;
                    int limite = naFrente ? FpsDe(i) : (pausar ? 5 : (config.economia ? 5 : FpsDe(i)));
                    // Economia: tela de trás fica oculta de verdade (como o Hub minimizado).
                    // Pausar só o mapa não bastava: o resto da página redesenhava 30-75x/s.
                    bool ocultar = pausar && config.economia && grade == null;
                    try { if (tela.Visible == ocultar) tela.Visible = !ocultar; } catch (Exception) { }
                    try
                    {
                        // Economia: tela sem gráfico também pede pouca memória ao navegador (solta cache e texturas que dá)
                        tela.CoreWebView2.MemoryUsageTargetLevel = (pausar && config.economia)
                            ? CoreWebView2MemoryUsageTargetLevel.Low : CoreWebView2MemoryUsageTargetLevel.Normal;
                        // Twitch (dono, 21/12): página oculta pausa o vídeo e o bônus de stamina some. Até aqui só o bot
                        // mantinha as páginas "ativas" (e nunca a FARM). Agora o Hub faz isso para as contas do Huntera.
                        if (Grupo(config.contas[i]) == "HUNTERA" && usos.ContainsKey(tela) && (DateTime.Now - usos[tela].acordadoEm).TotalSeconds > 20)
                        {
                            usos[tela].acordadoEm = DateTime.Now;
                            try { await tela.CoreWebView2.CallDevToolsProtocolMethodAsync("Emulation.setFocusEmulationEnabled", "{\"enabled\":true}"); } catch (Exception) { }
                            try { await tela.CoreWebView2.CallDevToolsProtocolMethodAsync("Page.setWebLifecycleState", "{\"state\":\"active\"}"); } catch (Exception) { }
                        }
                        var r = await ScriptComTimeout(tela,
                            "window.__hub ? (window.__hub.definir ? window.__hub.definir(" + limite + ", " + (pausar ? "true" : "false") + ") : (window.__hub.pausarGrafico = " + (pausar ? "true" : "false") + ", window.__hub.limite = " + limite + ", window.__hub.fps)) : -1");
                        int fps;
                        if (r != null && usos.ContainsKey(tela) && int.TryParse(r, out fps)) usos[tela].fps = fps;
                    }
                    catch (Exception) { }
                }
            }
            finally { atualizandoQuadros = false; }
        }

        // ---------- memória por conta e proteção contra vazamento ----------
        async void MedirContas()
        {
            if (medindoContas) return;
            medindoContas = true;
            var renderers = new Dictionary<int, Process>();
            try
            {
                var envs = Ambientes();
                if (envs.Count == 0) return;
                foreach (var env in envs)
                    foreach (var info in env.GetProcessInfos())
                        if (info.Kind == CoreWebView2ProcessKind.Renderer && !renderers.ContainsKey(info.ProcessId))
                            try { renderers[info.ProcessId] = Process.GetProcessById(info.ProcessId); } catch (Exception) { }
                var livres = new List<Process>(renderers.Values);
                var semPid = new List<int>();
                for (int idx = 0; idx < telas.Count; idx++)
                {
                    var tela = telas[idx];
                    if (tela.CoreWebView2 == null || !usos.ContainsKey(tela)) continue;
                    var uso = usos[tela];
                    if (Grupo(config.contas[idx]) == "HUNTERA")
                    {
                        var luta = await ScriptComTimeout(tela, "!!(document.querySelector('#nav-leave-hunt') && document.querySelector('#nav-leave-hunt').getBoundingClientRect().width)");
                        if (luta != null) uso.cacando = luta != "false";
                    }
                    if (uso.pid > 0 && renderers.ContainsKey(uso.pid))
                    {
                        try
                        {
                            var p = renderers[uso.pid];
                            uso.megas = p.PrivateMemorySize64 / 1048576.0;
                            livres.Remove(p);
                            continue;
                        }
                        catch (Exception) { uso.pid = 0; }
                    }
                    else
                    {
                        uso.pid = 0;
                    }
                    semPid.Add(idx);
                }
                if (semPid.Count > 0)
                {
                    var tempos = new List<KeyValuePair<WebView2, double>>();
                    var leitor = new JavaScriptSerializer();
                    foreach (int idx in semPid)
                    {
                        var tela = telas[idx];
                        if (tela.CoreWebView2 == null) continue;
                        var te = tela.CoreWebView2.CallDevToolsProtocolMethodAsync("Performance.enable", "{}");
                        if (await System.Threading.Tasks.Task.WhenAny(te, System.Threading.Tasks.Task.Delay(2500)) != te) continue;
                        await te;
                        try
                        {
                            var tm = tela.CoreWebView2.CallDevToolsProtocolMethodAsync("Performance.getMetrics", "{}");
                            if (await System.Threading.Tasks.Task.WhenAny(tm, System.Threading.Tasks.Task.Delay(2500)) == tm)
                            {
                                var texto = await tm;
                                var dados = leitor.Deserialize<Dictionary<string, object>>(texto);
                                foreach (Dictionary<string, object> m in (System.Collections.ArrayList)dados["metrics"])
                                    if ((string)m["name"] == "ProcessTime") tempos.Add(new KeyValuePair<WebView2, double>(tela, Convert.ToDouble(m["value"])));
                            }
                        }
                        catch (Exception) { }
                        try
                        {
                            var td = tela.CoreWebView2.CallDevToolsProtocolMethodAsync("Performance.disable", "{}");
                            await System.Threading.Tasks.Task.WhenAny(td, System.Threading.Tasks.Task.Delay(1000));
                        }
                        catch (Exception) { }
                    }
                    // cada tela tem o seu processo; o tempo de processador dele diz qual é
                    tempos.Sort(delegate(KeyValuePair<WebView2, double> a, KeyValuePair<WebView2, double> b) { return b.Value.CompareTo(a.Value); });
                    foreach (var par in tempos)
                    {
                        Process melhor = null;
                        double melhorDiff = double.MaxValue;
                        foreach (var p in livres)
                        {
                            try
                            {
                                double diff = Math.Abs(p.TotalProcessorTime.TotalSeconds - par.Value);
                                if (melhor == null || diff < melhorDiff) { melhor = p; melhorDiff = diff; }
                            }
                            catch (Exception) { }
                        }
                        if (melhor == null || !usos.ContainsKey(par.Key)) continue;
                        livres.Remove(melhor);
                        usos[par.Key].pid = melhor.Id;
                        try { usos[par.Key].megas = melhor.PrivateMemorySize64 / 1048576.0; } catch (Exception) { }
                    }
                }
                Vigiar();
                bool precisaLimpar = false;
                foreach (var u in usos.Values)
                    if (u.megas > 1200) { precisaLimpar = true; break; }
                if (precisaLimpar && (DateTime.Now - ultimaLimpeza).TotalMinutes >= 3) LimparMemoria(true);
            }
            catch (Exception) { }     // tela recarregando: mede na próxima volta
            finally
            {
                foreach (var p in renderers.Values) try { p.Dispose(); } catch (Exception) { }
                medindoContas = false;
            }
        }

        double MedirPrivadaTotalMB()
        {
            long tot = 0;
            var ids = new HashSet<int>();
            ids.Add(Process.GetCurrentProcess().Id);
            foreach (var env in Ambientes())
                foreach (var info in env.GetProcessInfos()) ids.Add(info.ProcessId);
            foreach (int id in ids)
            {
                try { using (var p = Process.GetProcessById(id)) tot += p.PrivateMemorySize64; }
                catch (Exception) { }
            }
            return tot / 1048576.0;
        }

        double MedirWorkingSetTotalMB()
        {
            long ws = 0;
            var ids = new HashSet<int>();
            ids.Add(Process.GetCurrentProcess().Id);
            foreach (var env in Ambientes())
                foreach (var info in env.GetProcessInfos()) ids.Add(info.ProcessId);
            foreach (int id in ids)
            {
                try
                {
                    using (var p = Process.GetProcessById(id))
                        ws += p.WorkingSet64;
                }
                catch (Exception) { }
            }
            return ws / 1048576.0;
        }

        async void LimparMemoriaManual()
        {
            if (botaoLimparRam == null || !botaoLimparRam.Enabled) return;
            botaoLimparRam.Enabled = false;
            botaoLimparRam.Text = "Limpando...";
            try
            {
                double antesWs = MedirPrivadaTotalMB();
                ultimaLimpeza = DateTime.Now;

                GC.Collect();
                GC.WaitForPendingFinalizers();
                GC.Collect();

                for (int i = 0; i < telas.Count; i++)
                {
                    var tela = telas[i];
                    if (tela.CoreWebView2 == null) continue;
                    if (Grupo(config.contas[i]) == "HUNTERA")
                        await ScriptComTimeout(tela, "if (typeof window.gc === 'function') { try { window.gc(); } catch(e){} }", 1500);
                    try
                    {
                        var t = tela.CoreWebView2.CallDevToolsProtocolMethodAsync("HeapProfiler.collectGarbage", "{}");
                        await System.Threading.Tasks.Task.WhenAny(t, System.Threading.Tasks.Task.Delay(2000));
                    }
                    catch (Exception) { }
                }

                // Todas as abas (inclusive a da frente) descartam caches de imagem/GPU.
                // Nada de EmptyWorkingSet: ele só joga a memória no disco e o jogo puxa
                // de volta na hora (milhões de page faults = mais lento, não mais rápido).
                for (int i = 0; i < telas.Count; i++)
                {
                    var tela = telas[i];
                    if (tela.CoreWebView2 == null) continue;
                    try { tela.CoreWebView2.MemoryUsageTargetLevel = CoreWebView2MemoryUsageTargetLevel.Low; }
                    catch (Exception) { }
                }
                await System.Threading.Tasks.Task.Delay(3000);
                for (int i = 0; i < telas.Count; i++)
                {
                    var tela = telas[i];
                    if (tela.CoreWebView2 == null) continue;
                    bool economia = config.economia && (WindowState == FormWindowState.Minimized || !NaFrente(i));
                    try { tela.CoreWebView2.MemoryUsageTargetLevel = economia ? CoreWebView2MemoryUsageTargetLevel.Low : CoreWebView2MemoryUsageTargetLevel.Normal; }
                    catch (Exception) { }
                }

                MedirContas();
                double depoisWs = MedirPrivadaTotalMB();
                double liberado = Math.Max(0, antesWs - depoisWs);
                Anotar("Hubs Idle: limpeza manual de RAM liberou " + Math.Round(liberado) + " MB (memória das abas " + (depoisWs / 1024.0).ToString("0.0") + " GB)");

                // O grosso (imagens e vídeo que a página do jogo vai acumulando) só sai recarregando.
                // A caçada roda no servidor: recarregar não tira ninguém dela. Nunca com boss em andamento.
                var pesadas = new List<int>();
                double somaMB = 0;
                for (int i = 0; i < telas.Count; i++)
                {
                    var u = usos[telas[i]];
                    if (u.desativada || telas[i].CoreWebView2 == null || Grupo(config.contas[i]) != "HUNTERA") continue;
                    if (u.megas >= 1000) { pesadas.Add(i); somaMB += u.megas; }
                }
                if (pesadas.Count > 0 && !IsDisposed)
                {
                    bool bosses = File.Exists(Path.Combine(raiz, "conhecimento", "ocupado.flag"));
                    var nomes = string.Join(", ", pesadas.ConvertAll(i => config.contas[i].nome + " " + (usos[telas[i]].megas / 1024).ToString("0.0") + " GB").ToArray());
                    if (bosses)
                        Aviso.Show(this, "Boss em andamento: não recarrego agora.\n\nAbas pesadas: " + nomes, "Limpar RAM");
                    else if (Aviso.Show(this, "A limpeza leve liberou só " + Math.Round(liberado) + " MB. O resto só sai recarregando a aba.\n\n" +
                             "Recarregar agora, uma por vez? (" + nomes + ")\nA caçada continua no servidor; cada aba volta em uns 30 s.",
                             "Limpar RAM", MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes)
                    {
                        foreach (int i in pesadas)
                        {
                            if (IsDisposed || File.Exists(Path.Combine(raiz, "conhecimento", "ocupado.flag"))) break;
                            var u = usos[telas[i]];
                            botaoLimparRam.Text = "Recarregando " + config.contas[i].nome + "...";
                            Anotar("Hubs Idle: limpeza de RAM recarregou " + config.contas[i].nome + " (" + (u.megas / 1024).ToString("0.0") + " GB)");
                            u.recarregada = DateTime.Now;
                            u.entrarAte = DateTime.Now.AddSeconds(90);
                            u.acima = 0;
                            telas[i].Reload();
                            await System.Threading.Tasks.Task.Delay(30000);
                        }
                        MedirContas();
                        await System.Threading.Tasks.Task.Delay(3000);
                        depoisWs = MedirPrivadaTotalMB();
                        liberado = Math.Max(0, antesWs - depoisWs);
                    }
                }
                if (!IsDisposed)
                {
                    botaoLimparRam.Text = liberado >= 10 ? "- " + Math.Round(liberado) + " MB" : "RAM limpa!";
                    await System.Threading.Tasks.Task.Delay(3500);
                }
            }
            catch (Exception) { }
            finally
            {
                if (!IsDisposed && botaoLimparRam != null)
                {
                    botaoLimparRam.Text = "Limpar RAM";
                    botaoLimparRam.Enabled = true;
                }
            }
        }

        void LimparMemoria(bool trimSO = false)
        {
            ultimaLimpeza = DateTime.Now;
            try
            {
                for (int i = 0; i < telas.Count; i++)
                {
                    var tela = telas[i];
                    if (tela.CoreWebView2 != null && Grupo(config.contas[i]) == "HUNTERA")
                        tela.CoreWebView2.ExecuteScriptAsync("if (typeof window.gc === 'function') { try { window.gc(); } catch(e){} }");
                }
                // trimSO ignorado: EmptyWorkingSet piorava o desempenho (page faults).
            }
            catch (Exception) { }
        }

        void Vigiar()
        {
            bool bosses = Ligado && File.Exists(Path.Combine(raiz, "conhecimento", "ocupado.flag"));
            for (int i = 0; i < telas.Count; i++)
            {
                var uso = usos[telas[i]];
                if (uso.desativada) continue;
                if (uso.megas <= config.limiteMB) { uso.acima = 0; uso.avisou = false; continue; }
                if (++uso.acima < 3 || (DateTime.Now - uso.recarregada).TotalMinutes < 30) continue;
                var texto = "Hubs Idle: " + config.contas[i].nome + " está usando " + (uso.megas / 1024).ToString("0.0") + " GB";
                if (bosses || (uso.cacando && !config.recarregarCacando))
                {
                    if (!uso.avisou) Anotar("AVISO: " + texto + "; recarrego quando sair da caçada ou dos bosses");
                    uso.avisou = true;
                    continue;
                }
                Anotar(texto + ", recarreguei a tela");
                uso.recarregada = DateTime.Now;
                uso.entrarAte = DateTime.Now.AddSeconds(90);
                uso.acima = 0;
                telas[i].Reload();
            }
        }

        void Entrar()      // depois de recarregar, o jogo pode parar no botão "Jogar"
        {
            foreach (var tela in telas)
                if (tela.CoreWebView2 != null && Grupo(config.contas[telas.IndexOf(tela)]) == "HUNTERA" && DateTime.Now < usos[tela].entrarAte && (DateTime.Now - usos[tela].recarregada).TotalSeconds > 15)
                    tela.CoreWebView2.ExecuteScriptAsync("(function(){var b=[].slice.call(document.querySelectorAll('button')).filter(function(e){return /^jogar$/i.test(e.innerText.trim())&&e.getBoundingClientRect().width})[0]; if(b) b.click();})()");
        }

        void MostrarResumo()
        {
            using (var janela = new ResumoDialog(Dados)) janela.ShowDialog(this);
        }

        void TransferirGold()
        {
            string destino = destinoGold != null && destinoGold.SelectedItem != null ? destinoGold.SelectedItem.ToString() : "RP";
            botaoTransferir.Enabled = false;
            botaoTransferir.Text = "Transferindo...";
            System.Threading.Tasks.Task.Run(() =>
            {
                string saida;
                try
                {
                    string python = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Programs\Python\Python313\pythonw.exe");
                    if (!File.Exists(python)) python = "pythonw.exe";
                    var inicio = new ProcessStartInfo(python, "-X utf8 \"" + Path.Combine(raiz, "transferir_gold.py") + "\" \"" + destino + "\" 5000000");
                    inicio.WorkingDirectory = raiz;
                    inicio.UseShellExecute = false;
                    inicio.RedirectStandardOutput = true;
                    inicio.RedirectStandardError = true;
                    inicio.StandardOutputEncoding = Encoding.UTF8;
                    inicio.EnvironmentVariables["HUNTERA_PORTA"] = "9223";
                    using (var p = Process.Start(inicio))
                    {
                        saida = p.StandardOutput.ReadToEnd().Trim();
                        if (saida == "") saida = p.StandardError.ReadToEnd().Trim();
                        p.WaitForExit(30000);
                    }
                }
                catch (Exception erro) { saida = "Erro ao transferir: " + erro.Message; }
                BeginInvoke((Action)(() =>
                {
                    botaoTransferir.Enabled = true;
                    botaoTransferir.Text = "Transferir gold →";
                    ResumoDialog.MostrarTexto(this, "Transferir gold", "Reserva de 5.000.000 gp mantida por conta", saida == "" ? "Nenhuma transferência executada." : saida);
                }));
            });
        }

        void Anotar(string texto)
        {
            try { File.AppendAllText(Path.Combine(raiz, "hunt.log"), DateTime.Now.ToString("dd'/'MM HH:mm:ss") + "  " + texto + "\n", new UTF8Encoding(false)); }
            catch (Exception) { }
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (TratarFechamento(e)) return;
            base.OnFormClosing(e);
            if (bandeja != null) bandeja.Dispose();
        }

        [STAThread]
        static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Tema.Ligar();
            Application.Run(new HunteraHub());
        }
    }
}
