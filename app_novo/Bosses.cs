using System; using System.Collections.Generic; using System.Drawing; using System.Drawing.Drawing2D;
using System.IO; using System.Linq; using System.Windows.Forms;
namespace HunteraHub
{
    // Janela "Bosses": cada boss com o desenho, o que o bot sabe dele, o loot como no jogo (com preço e chance medida),
    // as estrelas do Bosstiary que o dono quer e quais o bot faz. Dados do bosses_painel.py.
    public class BossesDialog : Form
    {
        class Loot { public string nome, figura; public long preco; public int vezes, saques, vistos; public double pct; }
        class Boss
        {
            public string nome, melhor, pior, figura, motivo = ""; public bool testar; public Dictionary<string, string> bloqueio = new Dictionary<string, string>(); public List<string> liberado = new List<string>(); public Dictionary<string, Dictionary<string, int>> resMonstros = new Dictionary<string, Dictionary<string, int>>(); public Dictionary<string, int> liberadas = new Dictionary<string, int>(); public bool ir, novo, semMonstro, medido, semFraqueza, perigoso, sugerido, catalogo, morreu, mexeuEstrela;
            public int lutas, estrelas;
            public List<string> monstros = new List<string>(), chars = new List<string>(), opcoes = new List<string>();
            public Dictionary<string, string> figurasMonstros = new Dictionary<string, string>();
            public Dictionary<string, int> res = new Dictionary<string, int>();
            public List<Loot> loot = new List<Loot>();
        }

        class Tela : Panel
        {
            public Tela() { SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true); }
        }

        static readonly string[] Elementos = { "Físico", "Fogo", "Terra", "Energia", "Gelo", "Sagrado", "Morte" };
        readonly string[] Chars;
        readonly string raiz, arqEscolha, arqPainel, arqEstrelas;
        readonly List<Boss> bosses = new List<Boss>();
        const string TextoPerigo = "Perigoso: os quatro vestem might ring e stone skin amulet (gastam as peças). O bot só abandona a luta se o EK ou o ED morrer.";
        ListaSuave lista;
        Tela acesso; readonly Dictionary<Control, int> topos = new Dictionary<Control, int>();
        ToolTip dica; CheckBox testar; string apontado = "";
        Label explica;
        Panel rolagem;
        Tela topo, barras, monstros, loot;
        CheckBox perigo, ir, neutro;
        CheckBox[] quem;
        readonly BotaoHub[] estrelas = new BotaoHub[4];
        Label custo, rodape, rotEstrela, rotLoot;
        TextBox busca;
        Boss atual;
        bool carregando;
        List<string> ordem = new List<string>();          // ordem em que o bot faz os bosses

        public BossesDialog(string raiz)
        {
            this.raiz = raiz; Chars = Bot.Time(raiz); quem = new CheckBox[Chars.Length];
            arqEscolha = Path.Combine(raiz, "conhecimento", "bosses_escolha.json");
            arqPainel = Path.Combine(raiz, "conhecimento", "bosses_painel.json");
            arqEstrelas = Path.Combine(raiz, "conhecimento", "estrelas.json");
            Text = "Bosses";
            StartPosition = FormStartPosition.CenterParent; MaximizeBox = true; MinimizeBox = false; ShowInTaskbar = false;
            ClientSize = new Size(1180, 800); MinimumSize = new Size(1040, 640);
            BackColor = Visual.Painel; ForeColor = Visual.Texto; Font = Visual.F(10f, FontStyle.Regular);

            var cab = new CabecalhoHub { Icone = "⚔", Titulo = "Bosses", Sub = "Escolha o boss: o que ele é, o que dropa, quanto vale e as estrelas que você quer." };
            var esquerda = new Panel { Dock = DockStyle.Left, Width = 330 };
            lista = new ListaSuave { Dock = DockStyle.Fill, BackColor = Visual.Fundo, BorderStyle = BorderStyle.None, DrawMode = DrawMode.OwnerDrawFixed, ItemHeight = 62, IntegralHeight = false };
            lista.DrawItem += DesenharLinha;
            lista.SelectedIndexChanged += delegate { Mostrar(lista.SelectedItem as Boss); };
            var baixoEsq = new Panel { Dock = DockStyle.Bottom, Height = 104 };
            var todos = new BotaoHub { Text = "Marcar todos", Location = new Point(10, 8), Size = new Size(150, 30), Tom = Visual.Azul };
            var nenhum = new BotaoHub { Text = "Desmarcar todos", Location = new Point(168, 8), Size = new Size(150, 30), Tom = Visual.Azul };
            todos.Click += delegate { Marcar(true); }; nenhum.Click += delegate { Marcar(false); };
            var botaoOrdem = new BotaoHub { Text = "Ordem de execução...", Location = new Point(10, 46), Size = new Size(308, 32), Tom = Visual.Ouro };
            botaoOrdem.Click += delegate { AbrirOrdem(); };
            baixoEsq.Controls.AddRange(new Control[] { todos, nenhum, botaoOrdem });
            baixoEsq.Height = 86;
            var cimaEsq = new Panel { Dock = DockStyle.Top, Height = 58 };
            var rotBusca = new Label { Text = "Procurar boss:", Location = new Point(10, 6), Size = new Size(300, 18), ForeColor = Visual.Fraco };
            busca = new TextBox { Location = new Point(10, 26), Size = new Size(308, 26), BackColor = Visual.Cartao, ForeColor = Visual.Texto, BorderStyle = BorderStyle.FixedSingle, Font = Visual.F(11f, FontStyle.Regular) };
            busca.TextChanged += delegate { Filtrar(); };
            cimaEsq.Controls.AddRange(new Control[] { rotBusca, busca });
            esquerda.Controls.Add(lista); esquerda.Controls.Add(cimaEsq); esquerda.Controls.Add(baixoEsq);

            rolagem = new Panel { Dock = DockStyle.Fill, AutoScroll = true };
            topo = new Tela { Location = new Point(16, 8), Height = 136 }; topo.Paint += PintarTopo;
            ir = new CheckBox { Text = "O bot faz este boss", AutoSize = true, Location = new Point(16, 150) };
            perigo = new CheckBox { Text = "Boss perigoso", AutoSize = true, Location = new Point(200, 150) };
            perigo.CheckedChanged += delegate { if (atual != null && !carregando) { atual.perigoso = perigo.Checked; lista.Invalidate(); topo.Invalidate(); } };
            explica = new Label { Location = new Point(16, 174), Size = new Size(820, 38), ForeColor = Visual.Fraco, UseMnemonic = false,
                Text = TextoPerigo };
            neutro = new CheckBox { Text = "Entrar mesmo sem monstro anotado", AutoSize = true, Location = new Point(520, 150) };
            testar = new CheckBox { Text = "Testar elementos", AutoSize = true, Location = new Point(360, 150) };
            testar.CheckedChanged += delegate { if (atual != null && !carregando) { atual.testar = testar.Checked; if (testar.Checked) ir.Checked = true; Explicar(atual); } };
            ir.CheckedChanged += delegate { if (atual != null && !carregando) { atual.ir = ir.Checked; lista.Invalidate(); } };
            neutro.CheckedChanged += delegate { if (atual != null && !carregando) atual.semFraqueza = neutro.Checked; };

            rotEstrela = Titulo("ESTRELAS DO BOSSTIARY  ·  mais chance de drop; cobram pontos e gold a cada luta, por personagem", 408);
            for (int i = 0; i < 4; i++)       // 0 a 3 estrelas; os nomes abaixo são só os chars da party
            {
                int n = i;
                estrelas[i] = new BotaoHub { Text = i == 0 ? "Nenhuma" : new string('★', i), Tom = Visual.Ouro, Location = new Point(16 + i * 92, 428), Size = new Size(86, 30) };
                estrelas[i].Click += delegate { Estrela(n); };
                if (i >= Chars.Length) continue;
                quem[i] = new CheckBox { Text = Chars[i], AutoSize = true, Location = new Point(400 + i * 58, 434) };
                quem[i].CheckedChanged += delegate { if (atual != null && !carregando) { atual.chars = Chars.Where((c, k) => quem[k].Checked).ToList(); atual.mexeuEstrela = true; Custo(); lista.Invalidate(); } };
            }
            custo = new Label { Location = new Point(16, 464), Height = 36, ForeColor = Visual.Fraco, UseMnemonic = false };

            monstros = new Tela { Location = new Point(16, 506), Height = 112 }; monstros.Paint += PintarMonstros;
            rotLoot = Titulo("LOOT  ·  preço no mercado e chance medida (só conta as lutas que o bot fez)", 624);
            loot = new Tela { Location = new Point(16, 646) }; loot.Paint += PintarLoot;
            barras = new Tela { Location = new Point(16, 218), Height = 180 }; barras.Paint += PintarBarras;
            acesso = new Tela { Location = new Point(16, 218), Height = 44 }; acesso.Paint += PintarAcesso;
            foreach (var c in new Control[] { barras, rotEstrela, custo, monstros, rotLoot, loot }.Concat(estrelas).Concat(quem)) topos[c] = c.Top;
            rolagem.Controls.Add(acesso);
            rolagem.Controls.AddRange(new Control[] { topo, ir, perigo, testar, explica, neutro, rotEstrela, custo, barras, monstros, rotLoot, loot });
            rolagem.Controls.AddRange(estrelas); rolagem.Controls.AddRange(quem);
            rolagem.Resize += delegate { Ajustar(); };

            var baixo = new Panel { Dock = DockStyle.Bottom, Height = 54 };
            rodape = new Label { Location = new Point(16, 8), Size = new Size(510, 40), ForeColor = Visual.Fraco, UseMnemonic = false };
            var salvar = new BotaoHub { Text = "Salvar", Icone = "✔", Primario = true, Tom = Visual.Verde, Size = new Size(130, 36), Anchor = AnchorStyles.Right | AnchorStyles.Top };
            var fechar = new BotaoHub { Text = "Fechar", Size = new Size(110, 36), Anchor = AnchorStyles.Right | AnchorStyles.Top };
            baixo.Width = ClientSize.Width;
            salvar.Location = new Point(baixo.Width - 260, 9); fechar.Location = new Point(baixo.Width - 120, 9);
            salvar.Click += delegate { Salvar(); }; fechar.Click += delegate { Close(); };
            var meus = new BotaoHub { Text = "Itens à mão neste boss", Icone = "⚙", Tom = Visual.Azul, Size = new Size(220, 36), Anchor = AnchorStyles.Right | AnchorStyles.Top };
            meus.Location = new Point(baixo.Width - 492, 9);
            meus.Click += delegate { if (atual != null) using (var f = new ManualDialog(this.raiz, atual.nome, true)) f.ShowDialog(this); };
            baixo.Controls.AddRange(new Control[] { rodape, meus, salvar, fechar });

            Controls.Add(rolagem); Controls.Add(esquerda); Controls.Add(baixo); Controls.Add(cab);
            dica = new ToolTip { OwnerDraw = true, InitialDelay = 100, ReshowDelay = 50, AutoPopDelay = 30000, UseAnimation = false, UseFading = false };
            dica.Popup += delegate(object o, PopupEventArgs ev) { ev.ToolTipSize = new Size(300, 196); };
            dica.Draw += PintarDica;
            monstros.MouseMove += delegate(object o, MouseEventArgs ev) { Apontar(ev.Location); };
            monstros.MouseLeave += delegate { apontado = ""; dica.Hide(monstros); };
            Figuras.Animar(lista); Figuras.Animar(topo); Figuras.Animar(monstros); Figuras.Animar(loot);
            Shown += delegate
            {
                Carregar();
                // o que está liberado é de cada personagem: lê a party desta janela
                System.Threading.ThreadPool.QueueUserWorkItem(delegate
                {
                    Bot.Python(raiz, "-X utf8 \"" + Path.Combine(raiz, "ler_bosses.py") + "\"", 900000);
                    if (!IsDisposed) try { BeginInvoke((Action)delegate { rodape.Text += "  Liberações lidas do jogo: feche e abra para ver as novas."; }); } catch (Exception) { }
                });
            };
        }

        static Label Titulo(string t, int y) { return new Label { Text = t, Location = new Point(16, y), AutoSize = true, ForeColor = Visual.Fraco, Font = Visual.F(9.5f, FontStyle.Bold), UseMnemonic = false }; }

        static long Longo(Dictionary<string, object> d, string k) { object o; return d.TryGetValue(k, out o) && o != null ? Convert.ToInt64(o) : 0; }
        static bool Sim(Dictionary<string, object> d, string k) { object o; return d.TryGetValue(k, out o) && o is bool && (bool)o; }

        void Carregar()
        {
            rodape.Text = "Lendo..."; rodape.Refresh();
            Bot.Python(raiz, "\"" + Path.Combine(raiz, "bosses_painel.py") + "\"", 15000);
            bosses.Clear(); lista.Items.Clear();
            var dados = Bot.Ler(arqPainel);
            ordem = Bot.Lista(Bot.Ler(arqEscolha), "ordem").Select(x => x.ToString()).ToList();
            foreach (object o in Bot.Lista(dados, "bosses"))
            {
                var d = (Dictionary<string, object>)o;
                var b = new Boss { nome = Bot.Txt(d, "nome"), ir = Sim(d, "ir"), novo = Sim(d, "novo"), semMonstro = !Sim(d, "tem_monstro"), medido = Sim(d, "medido"),
                    melhor = Bot.Txt(d, "melhor"), pior = Bot.Txt(d, "pior"), semFraqueza = Sim(d, "sem_fraqueza"), perigoso = Sim(d, "perigoso"), sugerido = Sim(d, "perigoso_sugerido"), motivo = Bot.Txt(d, "perigoso_motivo"), catalogo = Sim(d, "catalogo"), morreu = Sim(d, "morreu_hoje"),
                    figura = Bot.Txt(d, "figura"), lutas = (int)Longo(d, "lutas"), estrelas = (int)Math.Max(0, Math.Min(3, Longo(d, "estrelas"))) };
                foreach (object m in Bot.Lista(d, "monstros")) b.monstros.Add(m.ToString());
                foreach (object m in Bot.Lista(d, "chars")) b.chars.Add(m.ToString());
                foreach (object m in Bot.Lista(d, "opcoes")) b.opcoes.Add(m.ToString());
                foreach (var kv in Bot.Dic(d, "figuras_monstros")) b.figurasMonstros[kv.Key] = Convert.ToString(kv.Value);
                b.testar = Sim(d, "testar");
                foreach (var kv in Bot.Dic(d, "acesso"))
                {
                    var a = kv.Value as Dictionary<string, object>; if (a == null) continue;
                    if (Sim(a, "liberado")) b.liberado.Add(kv.Key);
                    else b.bloqueio[kv.Key] = string.Join("; ", Bot.Lista(a, "faltas").Select(x => x.ToString()).ToArray());
                }
                foreach (var kv in Bot.Dic(d, "res_monstros"))
                {
                    var r = new Dictionary<string, int>(); var origem = kv.Value as Dictionary<string, object>;
                    if (origem != null) foreach (var e in origem) if (e.Value != null) r[e.Key] = Convert.ToInt32(e.Value);
                    b.resMonstros[kv.Key] = r;
                }
                foreach (var kv in Bot.Dic(d, "liberadas")) b.liberadas[kv.Key] = Convert.ToInt32(kv.Value);
                foreach (var kv in Bot.Dic(d, "res")) if (kv.Value != null) b.res[kv.Key] = Convert.ToInt32(kv.Value);
                foreach (object x in Bot.Lista(d, "loot"))
                {
                    var e = (Dictionary<string, object>)x;
                    b.loot.Add(new Loot { nome = Bot.Txt(e, "nome"), figura = Bot.Txt(e, "figura"), preco = Longo(e, "preco"),
                        vezes = (int)Longo(e, "vezes"), saques = (int)Longo(e, "saques"), vistos = (int)Longo(e, "vistos"),
                        pct = Bot.Txt(e, "pct").Length == 0 ? -1 : Convert.ToDouble(e["pct"]) });
                }
                b.loot = b.loot.OrderByDescending(l => l.preco).ThenBy(l => l.nome).ToList();
                bosses.Add(b);
                lista.Items.Add(b);
            }
            Filtrar();
            rodape.Text = bosses.Count == 0 ? "Não consegui ler os bosses." : "Dados de " + Bot.Txt(dados, "gerado") + ". O bot usa a escolha salva na próxima rodada de bosses.";
            if (lista.Items.Count > 0) lista.SelectedIndex = 0;
        }

        static string Situacao(Boss b)
        {
            if (b.bloqueio.Count > 0 && b.liberado.Count == 0) return "bloqueado no jogo";
            if (!b.ir) return b.catalogo ? "o bot ainda não faz" : "desligado";
            if (b.morreu) return "morreu hoje";
            if (b.novo) return "novo";
            if (b.semMonstro && !b.semFraqueza) return "sem fraqueza anotada";
            if (b.perigoso) return "perigoso";
            return b.lutas > 0 ? b.lutas + (b.lutas == 1 ? " luta contada" : " lutas contadas") : "pronto";
        }

        const TextFormatFlags Corta = TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix | TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis;

        static void Moldura(Graphics g, Rectangle r, Color borda)
        {
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (var c = Visual.Redondo(r, 8))
            using (var p = new SolidBrush(Color.FromArgb(12, 17, 28)))
            using (var l = new Pen(borda)) { g.FillPath(p, c); g.DrawPath(l, c); }
            g.SmoothingMode = SmoothingMode.Default;
        }

        // desenho do bicho; sem ele, a inicial do nome (o bot grava o desenho quando passa pela tela do jogo)
        static void Bicho(Graphics g, string caminho, string nome, Rectangle r)
        {
            var d = Figuras.De(caminho);
            if (d != null) d.Desenhar(g, Rectangle.Inflate(r, -3, -3));
            else if (nome.Length > 0) TextRenderer.DrawText(g, nome.Substring(0, 1), Visual.F(r.Height / 3f, FontStyle.Bold), r, Visual.Borda, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
        }

        void DesenharLinha(object s, DrawItemEventArgs e)
        {
            if (e.Index < 0) return;
            // desenhada numa imagem e copiada de uma vez: não pisca, e o texto cai no lugar certo
            var linha = new Rectangle(0, 0, e.Bounds.Width, e.Bounds.Height);
            using (var imagem = new Bitmap(Math.Max(1, linha.Width), Math.Max(1, linha.Height)))
            using (var g = Graphics.FromImage(imagem))
            {
            var b = (Boss)lista.Items[e.Index];
            bool sel = (e.State & DrawItemState.Selected) != 0;
            using (var p = new SolidBrush(sel ? Visual.CartaoHover : (e.Index % 2 == 0 ? Visual.Fundo : Visual.Linha2))) g.FillRectangle(p, linha);
            if (sel) using (var p = new SolidBrush(Visual.Ouro)) g.FillRectangle(p, linha.X, linha.Y, 4, linha.Height);
            var caixa = new Rectangle(linha.X + 10, linha.Y + 6, 50, 50);
            Moldura(g, caixa, Visual.Borda);
            Bicho(g, b.figura, b.nome, caixa);
            int x = caixa.Right + 10, w = linha.Right - x - 8;
            TextRenderer.DrawText(g, b.nome, Visual.F(10f, FontStyle.Bold), new Rectangle(x, linha.Y + 12, w, 20), b.ir ? Visual.Texto : Visual.Fraco, Corta);
            string est = b.estrelas > 0 && b.chars.Count > 0 ? "   " + new string('★', b.estrelas) + " em " + b.chars.Count : "";
            TextRenderer.DrawText(g, Situacao(b) + est, Visual.F(9.5f, FontStyle.Regular), new Rectangle(x, linha.Y + 33, w, 20),
                b.perigoso && b.ir ? Visual.Laranja : Visual.Fraco, Corta);
            e.Graphics.DrawImageUnscaled(imagem, e.Bounds.Location);
            }
        }

        void PintarTopo(object s, PaintEventArgs e)
        {
            if (atual == null) return;
            var g = e.Graphics;
            var caixa = new Rectangle(0, 4, 128, 128);
            Moldura(g, caixa, Visual.Ouro);
            Bicho(g, atual.figura, atual.nome, caixa);
            int x = 146, w = Math.Max(100, topo.Width - x - Fraquezas(g));
            TextRenderer.DrawText(g, atual.nome, Visual.F(17f, FontStyle.Bold), new Rectangle(x, 10, w, 34), Visual.Ouro, Corta);
            string t = atual.novo ? "Boss novo: o bot ainda não conhece os monstros dele." :
                atual.semMonstro ? "Sem monstro anotado: não há fraqueza calculada." :
                "Melhor elemento: " + atual.melhor + "   ·   pior: " + atual.pior + (atual.medido ? "  (medido em luta)" : "  (média dos monstros do caminho)");
            TextRenderer.DrawText(g, t, Visual.F(9.5f, FontStyle.Regular), new Rectangle(x, 52, w, 20), Visual.Texto, Corta);
            TextRenderer.DrawText(g, atual.lutas == 0 ? "Nenhuma luta contada ainda." : atual.lutas + (atual.lutas == 1 ? " luta contada" : " lutas contadas"),
                Visual.F(9.5f, FontStyle.Regular), new Rectangle(x, 76, w, 20), Visual.Fraco, Corta);
            string alerta = atual.morreu ? "Alguém morreu nele hoje: o bot só volta amanhã." : atual.perigoso ? "Perigoso: o bot veste proteção antes." : "";
            TextRenderer.DrawText(g, alerta, Visual.F(9.5f, FontStyle.Regular), new Rectangle(x, 100, w, 20), Visual.Laranja, Corta);
        }

        static readonly Dictionary<string, string> Simbolo = new Dictionary<string, string> {
            { "Físico", "\u2694" }, { "Fogo", "\u2668" }, { "Terra", "\u2618" }, { "Energia", "\u26A1" }, { "Gelo", "\u2744" }, { "Sagrado", "\u2726" }, { "Morte", "\u2620" } };
        static readonly Dictionary<string, Color> CorElemento = new Dictionary<string, Color> {
            { "Físico", Color.FromArgb(170, 178, 190) }, { "Fogo", Color.FromArgb(240, 120, 60) }, { "Terra", Color.FromArgb(110, 190, 90) },
            { "Energia", Color.FromArgb(180, 130, 245) }, { "Gelo", Color.FromArgb(110, 200, 245) }, { "Sagrado", Color.FromArgb(245, 210, 90) }, { "Morte", Color.FromArgb(200, 90, 110) } };

        // canto de cima: os elementos em que ele é fraco (mais de 100% de dano), com símbolo e nome. Devolve a largura usada
        int Fraquezas(Graphics g)
        {
            var fracos = atual.res.Where(p => p.Value > 100 && Simbolo.ContainsKey(p.Key)).OrderByDescending(p => p.Value).Take(4).Select(p => p.Key).ToList();
            if (fracos.Count == 0 && atual.melhor.Length > 0 && Simbolo.ContainsKey(atual.melhor)) fracos.Add(atual.melhor);
            if (fracos.Count == 0 || topo.Width < 600) return 0;
            const int celula = 74;
            int largura = Math.Max(150, fracos.Count * celula), x0 = topo.Width - largura - 4;
            TextRenderer.DrawText(g, "FRACO CONTRA", Visual.F(9.5f, FontStyle.Bold), new Rectangle(x0, 8, largura, 20), Visual.Fraco, TextFormatFlags.HorizontalCenter | TextFormatFlags.NoPrefix);
            int x = x0 + (largura - fracos.Count * celula) / 2;
            foreach (var el in fracos)
            {
                var circulo = new Rectangle(x + (celula - 46) / 2, 34, 46, 46);
                g.SmoothingMode = SmoothingMode.AntiAlias;
                using (var f = new SolidBrush(Color.FromArgb(12, 17, 28))) g.FillEllipse(f, circulo);
                using (var l = new Pen(CorElemento[el], 2f)) g.DrawEllipse(l, circulo);
                g.SmoothingMode = SmoothingMode.Default;
                using (var fonte = new Font("Segoe UI Symbol", 18f))
                    TextRenderer.DrawText(g, Simbolo[el], fonte, circulo, CorElemento[el], TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPadding);
                TextRenderer.DrawText(g, el, Visual.F(9.5f, FontStyle.Bold), new Rectangle(x, 86, celula, 20), CorElemento[el], TextFormatFlags.HorizontalCenter | TextFormatFlags.NoPrefix);
                x += celula;
            }
            return largura + 10;
        }

        void Explicar(Boss b)
        {
            explica.Text = b.testar
                ? "Teste: os quatro entram com todos os elementos e o bot calcula as resistências pelos golpes (boss e monstros). Desmarca sozinho depois de uma luta; marque de novo para testar outra vez."
                : TextoPerigo + (b.motivo.Length > 0 ? " " + b.motivo : "");
        }

        // mouse em cima de um monstro do caminho: as resistências dele, como no detalhe da caçada
        void Apontar(Point onde)
        {
            string m = "";
            if (atual != null && atual.monstros.Count > 0 && onde.Y >= 20 && onde.Y <= 112)
            {
                int i = onde.X / Math.Min(150, Math.Max(80, monstros.Width / atual.monstros.Count));
                if (i >= 0 && i < atual.monstros.Count) m = atual.monstros[i];
            }
            if (m == apontado) return;
            apontado = m;
            if (m.Length == 0) dica.Hide(monstros); else dica.Show(m, monstros, onde.X + 16, onde.Y - 210);
        }

        void PintarDica(object s, DrawToolTipEventArgs e)
        {
            var g = e.Graphics;
            using (var f = new SolidBrush(Color.FromArgb(18, 24, 38))) g.FillRectangle(f, e.Bounds);
            using (var p = new Pen(Visual.Ouro)) g.DrawRectangle(p, 0, 0, e.Bounds.Width - 1, e.Bounds.Height - 1);
            TextRenderer.DrawText(g, apontado, Visual.F(10.5f, FontStyle.Bold), new Point(10, 8), Visual.Ouro, TextFormatFlags.NoPrefix);
            Dictionary<string, int> r;
            if (atual == null || !atual.resMonstros.TryGetValue(apontado, out r) || r.Count == 0)
            {
                TextRenderer.DrawText(g, "Ainda sem resistências.", Visual.F(9.5f, FontStyle.Regular), new Point(10, 34), Visual.Fraco); return;
            }
            int y = 34;
            foreach (var el in Simbolo.Keys)
            {
                int v; if (!r.TryGetValue(el, out v)) v = 100;
                using (var fonte = new Font("Segoe UI Symbol", 10f)) TextRenderer.DrawText(g, Simbolo[el], fonte, new Point(8, y - 2), CorElemento[el]);
                TextRenderer.DrawText(g, el, Visual.F(9.5f, FontStyle.Regular), new Point(34, y), Visual.Texto);
                // barrinha como a das resistências do boss (150% enche) e o número na frente dela
                var cor = v > 100 ? Visual.Verde : v < 100 ? Visual.Laranja : Color.FromArgb(110, 170, 250);
                using (var f = new SolidBrush(Color.FromArgb(11, 16, 28))) g.FillRectangle(f, 100, y + 3, 140, 11);
                int cheio = Math.Max(0, Math.Min(140, v * 140 / 150));
                if (cheio > 0) using (var f = new SolidBrush(cor)) g.FillRectangle(f, 100, y + 3, cheio, 11);
                TextRenderer.DrawText(g, v + "%", Visual.F(9.5f, FontStyle.Bold), new Point(246, y), cor);
                y += 22;
            }
        }

        // liberado ou não, e por quê (bestiário, chave, boss antes, level), juntando quem está na mesma situação
        List<KeyValuePair<string, Color>> LinhasDeAcesso()
        {
            var saida = new List<KeyValuePair<string, Color>>();
            if (atual == null) return saida;
            if (atual.liberado.Count > 0) saida.Add(new KeyValuePair<string, Color>("✔  Liberado para " + string.Join(", ", atual.liberado.ToArray()), Visual.Verde));
            foreach (var g in atual.bloqueio.GroupBy(p => p.Value))
                saida.Add(new KeyValuePair<string, Color>("✖  Bloqueado para " + string.Join(", ", g.Select(p => p.Key).ToArray()) + (g.Key.Length > 0 ? ". " + g.Key : " (o jogo não diz o motivo)"), Visual.Laranja));
            if (saida.Count == 0) saida.Add(new KeyValuePair<string, Color>("Ainda não li este boss no jogo.", Visual.Fraco));
            return saida;
        }

        void PintarAcesso(object s, PaintEventArgs e)
        {
            var g = e.Graphics;
            TextRenderer.DrawText(g, "ACESSO", Visual.F(9.5f, FontStyle.Bold), new Point(0, 0), Visual.Fraco);
            int y = 22, w = acesso.Width - 8;
            var modo = TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix;
            foreach (var l in LinhasDeAcesso())
            {
                var fonte = Visual.F(9.5f, FontStyle.Regular);
                int h = TextRenderer.MeasureText(l.Key, fonte, new Size(w, 0), modo).Height;
                TextRenderer.DrawText(g, l.Key, fonte, new Rectangle(0, y, w, h), l.Value, modo);
                y += h + 2;
            }
        }

        void PintarBarras(object s, PaintEventArgs e)
        {
            var g = e.Graphics;
            TextRenderer.DrawText(g, "RESISTÊNCIAS  ·  dano que ele recebe (100% é o normal; mais que isso é fraqueza)", Visual.F(9.5f, FontStyle.Bold), new Point(0, 0), Visual.Fraco);
            if (atual == null) return;
            int y = 24, maxW = Math.Max(120, Math.Min(560, barras.Width - 200));
            foreach (string el in Elementos)
            {
                int v; bool tem = atual.res.TryGetValue(el, out v);
                TextRenderer.DrawText(g, el, Font, new Point(0, y), Visual.Texto);
                using (var p = new SolidBrush(Visual.Fundo)) g.FillRectangle(p, 78, y + 2, maxW, 13);
                if (tem)
                {
                    Color c = v >= 105 ? Visual.Verde : v < 70 ? Visual.Vermelho : v < 95 ? Visual.Laranja : Visual.Azul;
                    using (var p = new SolidBrush(c)) g.FillRectangle(p, 78, y + 2, (int)(maxW * Math.Min(v, 150) / 150.0), 13);
                }
                TextRenderer.DrawText(g, tem ? v + "%" + (el == atual.melhor ? "  melhor" : el == atual.pior ? "  pior" : "") : "?", Font, new Point(78 + maxW + 8, y), Visual.Texto);
                y += 21;
            }
        }

        void PintarMonstros(object s, PaintEventArgs e)
        {
            var g = e.Graphics;
            TextRenderer.DrawText(g, "MONSTROS DO CAMINHO", Visual.F(9.5f, FontStyle.Bold), new Point(0, 0), Visual.Fraco);
            if (atual == null) return;
            if (atual.monstros.Count == 0) { TextRenderer.DrawText(g, "Nenhum anotado.", Font, new Point(0, 26), Visual.Fraco); return; }
            int passo = Math.Min(150, Math.Max(80, monstros.Width / atual.monstros.Count)), x = 0;
            foreach (var m in atual.monstros)
            {
                var caixa = new Rectangle(x + (passo - 72) / 2, 20, 72, 70);
                Moldura(g, caixa, Visual.Borda);
                string f; atual.figurasMonstros.TryGetValue(m, out f);
                Bicho(g, f, m, caixa);
                TextRenderer.DrawText(g, m, Visual.F(9.25f, FontStyle.Regular), new Rectangle(x, 93, passo - 4, 18), Visual.Texto, Corta | TextFormatFlags.HorizontalCenter);
                x += passo;
            }
        }

        const int CelulaW = 172, CelulaH = 140;

        static string Gold(long v) { return v >= 1000000 ? (v / 1000000.0).ToString("0.##") + "kk" : v >= 1000 ? (v / 1000.0).ToString("0.#") + "k" : v.ToString(); }

        void PintarLoot(object s, PaintEventArgs e)
        {
            var g = e.Graphics;
            if (atual == null) return;
            if (atual.loot.Count == 0)
            {
                TextRenderer.DrawText(g, "O loot aparece aqui depois que o bot passar pela tela deste boss no jogo.", Font, new Point(0, 6), Visual.Fraco);
                return;
            }
            int colunas = Math.Max(1, loot.Width / CelulaW);
            var centro = Corta | TextFormatFlags.HorizontalCenter;
            for (int i = 0; i < atual.loot.Count; i++)
            {
                var it = atual.loot[i];
                var r = new Rectangle((i % colunas) * CelulaW, (i / colunas) * CelulaH, CelulaW - 8, CelulaH - 8);
                if (!e.ClipRectangle.IntersectsWith(r)) continue;
                Moldura(g, r, it.vezes > 0 || it.vistos > 0 ? Visual.Verde : Visual.Borda);
                var d = Figuras.De(it.figura) ?? Figuras.Item(raiz, it.nome);
                if (d != null) d.Desenhar(g, new Rectangle(r.X + (r.Width - 48) / 2, r.Y + 8, 48, 48));
                TextRenderer.DrawText(g, it.nome, Visual.F(9.5f, FontStyle.Bold), new Rectangle(r.X + 4, r.Y + 62, r.Width - 8, 20), Visual.Texto, centro);
                TextRenderer.DrawText(g, it.preco > 0 ? Gold(it.preco) + " gp" : "sem preço", Visual.F(10f, FontStyle.Regular), new Rectangle(r.X + 4, r.Y + 85, r.Width - 8, 20), it.preco > 0 ? Visual.Ouro : Visual.Fraco, centro);
                string chance = it.pct < 0 ? (it.vistos > 0 ? "já caiu " + it.vistos + "x" : "sem contagem")
                    : it.pct.ToString("0.#") + "%  (" + it.vezes + " de " + it.saques + ")";
                TextRenderer.DrawText(g, chance, Visual.F(9.5f, FontStyle.Regular), new Rectangle(r.X + 4, r.Y + 107, r.Width - 8, 20), it.vezes > 0 ? Visual.Verde : Visual.Fraco, centro);
            }
        }

        void Ajustar()
        {
            int w = Math.Max(600, rolagem.ClientSize.Width - 36);
            topo.Width = barras.Width = monstros.Width = loot.Width = custo.Width = acesso.Width = w;
            // o quadro de acesso cresce com o motivo do bloqueio; o que vem depois desce junto
            int alto = 24; foreach (var l in LinhasDeAcesso()) alto += TextRenderer.MeasureText(l.Key, Visual.F(9.5f, FontStyle.Regular), new Size(w - 8, 0), TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix).Height + 2;
            acesso.Height = alto; acesso.Top = 218 + rolagem.AutoScrollPosition.Y;
            foreach (var par in topos) par.Key.Top = par.Value + alto + 6 + rolagem.AutoScrollPosition.Y;
            int colunas = Math.Max(1, w / CelulaW), n = atual == null ? 0 : atual.loot.Count;
            loot.Height = Math.Max(40, (int)Math.Ceiling(n / (double)colunas) * CelulaH);
            explica.Width = w - 8;
            rolagem.Invalidate(true);
        }

        void Mostrar(Boss b)
        {
            if (b == null) return;
            atual = b; carregando = true;
            rolagem.AutoScrollPosition = new Point(0, 0);
            ir.Checked = b.ir; perigo.Checked = b.perigoso; testar.Checked = b.testar; Explicar(b); neutro.Checked = b.semFraqueza; neutro.Visible = b.semMonstro;
            Estrelas(b);
            carregando = false;
            Custo(); Ajustar();
        }

        static int Liberada(Boss b, string c) { int v; return b.liberadas.TryGetValue(c, out v) ? v : 0; }
        int Maxima(Boss b) { return Chars.Max(c => Liberada(b, c)); }

        // só dá para marcar a estrela que o jogo liberou, e só nos personagens que a têm
        void Estrelas(Boss b)
        {
            if (b.estrelas > Maxima(b)) b.estrelas = 0;
            b.chars = b.chars.Where(c => Liberada(b, c) >= b.estrelas).ToList();
            for (int i = 0; i < 4; i++)
            {
                estrelas[i].Ativo = b.estrelas == i; estrelas[i].Enabled = i <= Maxima(b);
                if (i >= Chars.Length) continue;
                bool pode = b.estrelas > 0 && Liberada(b, Chars[i]) >= b.estrelas;
                quem[i].Checked = pode && b.chars.Contains(Chars[i]); quem[i].Visible = b.estrelas > 0; quem[i].Enabled = pode;
            }
        }

        void Estrela(int n)
        {
            if (atual == null) return;
            if (n > Maxima(atual)) return;
            atual.estrelas = n; atual.mexeuEstrela = true;
            if (n > 0 && atual.chars.Count == 0) atual.chars = Chars.ToList();
            Mostrar(atual); lista.Invalidate();
        }

        void Custo()
        {
            if (atual == null) return;
            if (atual.estrelas == 0) { custo.Text = Maxima(atual) == 0 ? "Nenhuma estrela liberada neste boss para os seus personagens." : "Sem estrela: o bot não liga nada neste boss."; return; }
            string fator = atual.estrelas == 1 ? "1,7x" : atual.estrelas == 2 ? "2,5x" : "3,3x";
            string preco = atual.opcoes.Count > atual.estrelas ? "No jogo: " + atual.opcoes[atual.estrelas]
                : "Preço deste boss ainda não lido (no Oberon: ★ 5 pts + 150k, ★★ 10 pts + 400k, ★★★ 15 pts + 750k).";
            custo.Text = "Drop " + fator + ". " + preco + "\nEm " + atual.chars.Count + " personagem(ns), cobrado a cada luta. O bot liga antes e desliga depois.";
        }

        void Marcar(bool v) { foreach (var b in bosses.Where(x => !x.catalogo)) b.ir = v; if (atual != null) Mostrar(atual); lista.Invalidate(); }

        // os ligados, na ordem salva; o que ainda não tem posição vai depois, com o Jaul (onde já houve morte) no fim
        List<Boss> Fila()
        {
            return bosses.Where(b => b.ir)
                .OrderBy(b => ordem.Contains(b.nome) ? ordem.IndexOf(b.nome) : b.nome == "Jaul" ? 100000 : 10000).ToList();
        }

        void AbrirOrdem()
        {
            var fila = Fila();
            if (fila.Count == 0) { Aviso.Show(this, "Nenhum boss ligado.", "Bosses"); return; }
            using (var f = new Form { Text = "Ordem dos bosses", StartPosition = FormStartPosition.CenterParent, ClientSize = new Size(520, 620),
                MinimumSize = new Size(480, 420), MinimizeBox = false, MaximizeBox = false, ShowInTaskbar = false, BackColor = Visual.Painel, ForeColor = Visual.Texto, Font = Font })
            {
                var explicacao = new Label { Dock = DockStyle.Top, Height = 46, Padding = new Padding(10, 6, 10, 0), ForeColor = Visual.Fraco,
                    Text = "O bot faz de cima para baixo os que estiverem liberados no dia. Escolha um boss e mova." };
                var caixa = new ListaSuave { Dock = DockStyle.Fill, BackColor = Visual.Fundo, BorderStyle = BorderStyle.None, DrawMode = DrawMode.OwnerDrawFixed, ItemHeight = 54, IntegralHeight = false };
                caixa.DrawItem += delegate(object s, DrawItemEventArgs e)
                {
                    if (e.Index < 0) return;
                    var b = (Boss)caixa.Items[e.Index]; var r = e.Bounds;
                    using (var p = new SolidBrush((e.State & DrawItemState.Selected) != 0 ? Color.FromArgb(34, 48, 76) : Visual.Fundo)) e.Graphics.FillRectangle(p, r);
                    TextRenderer.DrawText(e.Graphics, (e.Index + 1) + "º", Visual.F(12f, FontStyle.Bold), new Rectangle(r.X + 8, r.Y + 16, 46, 22), Visual.Fraco, Corta);
                    var quadro = new Rectangle(r.X + 58, r.Y + 4, 46, 46);
                    Moldura(e.Graphics, quadro, b.perigoso ? Visual.Ouro : Color.FromArgb(45, 60, 90));
                    Bicho(e.Graphics, b.figura, b.nome, quadro);
                    TextRenderer.DrawText(e.Graphics, b.nome, Visual.F(11.5f, FontStyle.Bold), new Rectangle(r.X + 116, r.Y + 7, r.Width - 124, 22), Visual.Texto, Corta);
                    TextRenderer.DrawText(e.Graphics, Situacao(b), Visual.F(9.5f, FontStyle.Regular), new Rectangle(r.X + 116, r.Y + 30, r.Width - 124, 18), Visual.Fraco, Corta);
                };
                foreach (var b in fila) caixa.Items.Add(b);
                Figuras.Animar(caixa);
                Action<int> mover = destino =>
                {
                    int i = caixa.SelectedIndex;
                    if (i < 0) return;
                    destino = Math.Max(0, Math.Min(caixa.Items.Count - 1, destino));
                    var item = caixa.Items[i];
                    caixa.Items.RemoveAt(i); caixa.Items.Insert(destino, item); caixa.SelectedIndex = destino;
                };
                var pe = new Panel { Dock = DockStyle.Bottom, Height = 96 };
                string[] nomes = { "Primeiro", "▲ Subir", "▼ Descer", "Último" };
                for (int k = 0; k < 4; k++)
                {
                    int qual = k;
                    var m = new BotaoHub { Text = nomes[k], Tom = Visual.Azul, Location = new Point(10 + k * 126, 8), Size = new Size(120, 34) };
                    m.Click += delegate { int i = caixa.SelectedIndex; mover(qual == 0 ? 0 : qual == 1 ? i - 1 : qual == 2 ? i + 1 : caixa.Items.Count - 1); };
                    pe.Controls.Add(m);
                }
                var gravar = new BotaoHub { Text = "Salvar ordem", Icone = "✔", Primario = true, Tom = Visual.Verde, Location = new Point(246, 52), Size = new Size(140, 34) };
                var sair = new BotaoHub { Text = "Cancelar", Location = new Point(394, 52), Size = new Size(116, 34) };
                gravar.Click += delegate
                {
                    try
                    {
                        var nova = caixa.Items.Cast<Boss>().Select(b => b.nome).ToList();
                        var escolha = Bot.Ler(arqEscolha);                 // só a ordem muda; o resto fica como está
                        escolha["ordem"] = nova.ToArray();
                        Bot.Gravar(arqEscolha, escolha);
                        ordem = nova;
                        rodape.Text = "Ordem salva. O bot usa na próxima rodada de bosses.";
                        f.Close();
                    }
                    catch (Exception ex) { Aviso.Show(f, "Não salvei: " + ex.Message, "Bosses"); }
                };
                sair.Click += delegate { f.Close(); };
                pe.Controls.Add(gravar); pe.Controls.Add(sair);
                f.Controls.Add(caixa); f.Controls.Add(explicacao); f.Controls.Add(pe);
                caixa.SelectedIndex = 0;
                f.ShowDialog(this);
            }
        }

        void Filtrar()
        {
            string t = busca.Text.Trim();
            lista.BeginUpdate(); lista.Items.Clear();
            foreach (var b in bosses.Where(x => t.Length == 0 || x.nome.IndexOf(t, StringComparison.OrdinalIgnoreCase) >= 0)) lista.Items.Add(b);
            lista.EndUpdate();
            if (lista.Items.Count > 0) lista.SelectedIndex = 0;
        }

        void Salvar()
        {
            try
            {
                Bot.Gravar(arqEscolha, new Dictionary<string, object> {
                    { "pular", bosses.Where(b => !b.ir).Select(b => b.nome).ToArray() },
                    { "ordem", ordem.ToArray() },
                    { "novos", bosses.Where(b => b.novo || (b.catalogo && b.ir)).Select(b => b.nome).ToArray() },
                    { "perigosos", bosses.Where(b => b.perigoso && !b.sugerido).Select(b => b.nome).ToArray() },
                    { "tranquilos", bosses.Where(b => !b.perigoso && b.sugerido).Select(b => b.nome).ToArray() },
                    { "testar", bosses.Where(b => b.testar).Select(b => b.nome).ToArray() },
                    { "sem_fraqueza", bosses.Where(b => b.semFraqueza && b.semMonstro).Select(b => b.nome).ToArray() } });
                if (bosses.Any(b => b.mexeuEstrela))
                {
                    var tudo = Bot.Ler(arqEstrelas);                 // relê: o bot também grava neste arquivo
                    var escolha = Bot.Dic(tudo, "escolha");
                    foreach (var b in bosses.Where(x => x.mexeuEstrela))
                        if (b.estrelas > 0 && b.chars.Count > 0) escolha[b.nome] = new Dictionary<string, object> { { "estrelas", b.estrelas }, { "chars", b.chars.ToArray() } };
                        else escolha.Remove(b.nome);
                    tudo["escolha"] = escolha;
                    Bot.Gravar(arqEstrelas, tudo);
                }
                rodape.Text = "Salvo: " + bosses.Count(b => b.ir) + " de " + bosses.Count + " bosses ligados, " + bosses.Count(b => b.estrelas > 0 && b.chars.Count > 0) + " com estrela.";
            }
            catch (Exception ex) { Aviso.Show(this, "Não salvei: " + ex.Message, "Bosses"); }
        }
    }
}
