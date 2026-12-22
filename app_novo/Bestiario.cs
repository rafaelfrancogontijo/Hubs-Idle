using System; using System.Collections.Generic; using System.Drawing; using System.Drawing.Drawing2D;
using System.IO; using System.Linq; using System.Text; using System.Windows.Forms;
using System.Web.Script.Serialization;
namespace HunteraHub
{
    // Modo Bestiário: escolhe várias caçadas e o nível de Bestiary de cada uma. O bot (bestiario_modo.py) caça uma depois da outra,
    // desbloqueia as fases (paga o gold) e só passa para a próxima quando os monstros chegam no nível nos quatro personagens.
    public class BestiarioDialog : Form
    {
        class Cacada
        {
            public string nome, monstros; public int ordem; public Image figura;
        }

        class Item
        {
            public string local; public int nivel;
        }

        static readonly Color Ouro = Visual.Ouro, Fraco = Visual.Fraco, Texto = Visual.Texto, Verde = Visual.Verde, Campo = Visual.Fundo;
        readonly string raiz, arqPlano, arqEstado;
        readonly List<Cacada> todas = new List<Cacada>();
        readonly List<Item> fila = new List<Item>();
        Dictionary<string, object> estado = new Dictionary<string, object>();
        ListaSuave lista, listaFila;
        TextBox procurar;
        Label contagem, aviso, nivelRotulo;
        NumericUpDown nivel, goldMax;
        CheckBox ligado;
        BotaoHub subir, descer, tirar, salvar, aplicarTodas;
        CabecalhoHub cabecalho;
        ToolTip dicas = new ToolTip();
        bool mudou;
        FlowLayoutPanel faixa; Label faixaTitulo;
        Dictionary<string, Image> figurasMonstro;
        string vista = "";          // caçada cujos monstros estão na faixa

        public BestiarioDialog(string raiz)
        {
            this.raiz = raiz;
            arqPlano = Path.Combine(raiz, "conhecimento", "bestiario_plano.json");
            arqEstado = Path.Combine(raiz, "conhecimento", "bestiario_estado.json");
            Text = "Modo bestiário";
            StartPosition = FormStartPosition.CenterParent;
            FormBorderStyle = FormBorderStyle.Sizable;
            MaximizeBox = true; MinimizeBox = false; ShowInTaskbar = false;
            ClientSize = new Size(1100, 720);
            MinimumSize = new Size(960, 600);
            BackColor = Visual.Painel; ForeColor = Texto;
            Font = new Font("Segoe UI", 9f);
            dicas.InitialDelay = 350;

            // ---------- direita: a fila ----------
            var direita = new Panel { Dock = DockStyle.Fill, BackColor = Visual.Painel, Padding = new Padding(16, 10, 16, 6) };
            var topoFila = new Label { Dock = DockStyle.Top, Height = 24, ForeColor = Fraco, Font = Visual.F(8f, FontStyle.Bold), UseMnemonic = false,
                Text = "FILA  ·  o bot faz de cima para baixo; cada caçada acaba quando os monstros chegam no nível", TextAlign = ContentAlignment.BottomLeft };
            listaFila = new ListaSuave { Dock = DockStyle.Fill, BackColor = Campo, ForeColor = Texto, BorderStyle = BorderStyle.None,
                DrawMode = DrawMode.OwnerDrawFixed, ItemHeight = 84, IntegralHeight = false };
            var painelBaixo = new Panel { Dock = DockStyle.Bottom, Height = 176, BackColor = Visual.Painel };
            nivelRotulo = new Label { Location = new Point(0, 10), Size = new Size(430, 20), ForeColor = Texto, Font = Visual.F(9.5f, FontStyle.Bold), UseMnemonic = false, AutoEllipsis = true,
                Text = "Nível do Bestiary da caçada selecionada na fila:" };
            nivel = new NumericUpDown { Location = new Point(436, 7), Width = 64, Minimum = 1, Maximum = 20, Value = 3, BackColor = Campo, ForeColor = Texto, BorderStyle = BorderStyle.FixedSingle };
            aplicarTodas = new BotaoHub { Text = "Mesmo nível em todas", Icone = "≡", Tom = Visual.Azul, Location = new Point(362, 44), Size = new Size(200, 32) };
            subir = new BotaoHub { Text = "Subir", Icone = "▲", Tom = Visual.Azul, Location = new Point(0, 44), Size = new Size(100, 32) };
            descer = new BotaoHub { Text = "Descer", Icone = "▼", Tom = Visual.Azul, Location = new Point(106, 44), Size = new Size(100, 32) };
            tirar = new BotaoHub { Text = "Tirar da fila", Icone = "✕", Tom = Visual.Laranja, Location = new Point(212, 44), Size = new Size(140, 32) };
            var goldRotulo = new Label { Location = new Point(0, 90), Size = new Size(330, 22), ForeColor = Texto, UseMnemonic = false,
                Text = "Não pagar mais que (em milhões de gold) por desbloqueio:" };
            goldMax = new NumericUpDown { Location = new Point(336, 87), Width = 64, Minimum = 0, Maximum = 1000, DecimalPlaces = 1, Increment = 0.5M, Value = 5,
                BackColor = Campo, ForeColor = Texto, BorderStyle = BorderStyle.FixedSingle };
            ligado = new CheckBox { Location = new Point(0, 122), Size = new Size(560, 24), Text = "Modo bestiário LIGADO (o bot segue esta fila no lugar da caçada fixa)",
                ForeColor = Ouro, Font = Visual.F(9.5f, FontStyle.Bold), FlatStyle = FlatStyle.Flat };
            aviso = new Label { Location = new Point(0, 148), Size = new Size(640, 24), ForeColor = Fraco, UseMnemonic = false, AutoEllipsis = true, Text = "" };
            painelBaixo.Controls.AddRange(new Control[] { nivelRotulo, nivel, aplicarTodas, subir, descer, tirar, goldRotulo, goldMax, ligado, aviso });
            direita.Controls.Add(listaFila);
            direita.Controls.Add(painelBaixo);
            var painelMonstros = new Panel { Dock = DockStyle.Bottom, Height = 176, BackColor = Visual.Painel };
            faixaTitulo = new Label { Dock = DockStyle.Top, Height = 24, ForeColor = Fraco, Font = Visual.F(8f, FontStyle.Bold), UseMnemonic = false, AutoEllipsis = true,
                Text = "MONSTROS  ·  selecione uma caçada para ver quem você vai matar", TextAlign = ContentAlignment.BottomLeft };
            faixa = new FlowLayoutPanel { Dock = DockStyle.Fill, AutoScroll = true, FlowDirection = FlowDirection.LeftToRight, WrapContents = false,
                BackColor = Campo, Padding = new Padding(6, 6, 0, 0) };
            painelMonstros.Controls.Add(faixa);
            painelMonstros.Controls.Add(faixaTitulo);
            direita.Controls.Add(painelMonstros);
            direita.Controls.Add(topoFila);
            Controls.Add(direita);

            // ---------- esquerda: todas as caçadas ----------
            var esq = new Panel { Dock = DockStyle.Left, Width = 470, BackColor = Visual.Painel, Padding = new Padding(16, 10, 10, 6) };
            esq.Paint += delegate(object s, PaintEventArgs e) { using (var p = new Pen(Visual.Borda)) e.Graphics.DrawLine(p, esq.Width - 1, 0, esq.Width - 1, esq.Height); };
            lista = new ListaSuave { Dock = DockStyle.Fill, BackColor = Campo, ForeColor = Texto, BorderStyle = BorderStyle.None,
                DrawMode = DrawMode.OwnerDrawFixed, ItemHeight = 78, IntegralHeight = false };
            contagem = new Label { Dock = DockStyle.Bottom, Height = 22, ForeColor = Fraco, TextAlign = ContentAlignment.MiddleLeft, UseMnemonic = false };
            var filtro = new Panel { Dock = DockStyle.Top, Height = 62, BackColor = Visual.Painel };
            var rotuloBusca = new Label { Location = new Point(0, 0), Size = new Size(430, 20), ForeColor = Fraco, Font = Visual.F(8f, FontStyle.Bold), UseMnemonic = false,
                Text = "CAÇADAS  ·  marque as que quer (clique no quadrado ou dê duplo clique)" };
            procurar = new TextBox { Location = new Point(0, 26), Width = 440, Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right,
                BackColor = Campo, ForeColor = Texto, BorderStyle = BorderStyle.FixedSingle, Font = Visual.F(10f, FontStyle.Regular) };
            filtro.Controls.Add(rotuloBusca); filtro.Controls.Add(procurar);
            esq.Controls.Add(lista); esq.Controls.Add(contagem); esq.Controls.Add(filtro);
            Controls.Add(esq);

            // ---------- barra de baixo ----------
            var barra = new Panel { Dock = DockStyle.Bottom, Height = 60, BackColor = Visual.Painel };
            barra.Paint += delegate(object s, PaintEventArgs e) { using (var p = new Pen(Visual.Borda)) e.Graphics.DrawLine(p, 0, 0, barra.Width, 0); };
            var botoes = new FlowLayoutPanel { Dock = DockStyle.Right, Width = 330, FlowDirection = FlowDirection.RightToLeft, WrapContents = false,
                Padding = new Padding(0, 11, 12, 0), BackColor = Visual.Painel };
            var fechar = new BotaoHub { Text = "Fechar", Icone = "✕", Tom = Fraco, Size = new Size(110, 38), Margin = new Padding(6, 0, 0, 0) };
            salvar = new BotaoHub { Text = "Salvar", Icone = "✔", Tom = Ouro, Primario = true, Size = new Size(150, 38), Margin = new Padding(6, 0, 0, 0) };
            botoes.Controls.Add(fechar); botoes.Controls.Add(salvar);
            var dica = new Label { Dock = DockStyle.Fill, ForeColor = Fraco, TextAlign = ContentAlignment.MiddleLeft, UseMnemonic = false, Padding = new Padding(16, 0, 0, 0),
                Text = "Nada muda no bot antes de Salvar. Ele lê a fila sozinho (em até 30 s com o grupo caçando)." };
            barra.Controls.Add(dica); barra.Controls.Add(botoes);
            Controls.Add(barra);

            cabecalho = new CabecalhoHub { Icone = "☠", Titulo = "Modo bestiário",
                Sub = "Escolha várias caçadas e o nível do Bestiary de cada uma: o bot caça uma, desbloqueia as fases, e vai para a próxima.",
                Selo = "desligado", CorSelo = Fraco };
            Controls.Add(cabecalho);

            dicas.SetToolTip(nivel, "Nível 1 = 1ª fase (2.500 ou 5.000 abates, de graça). Nível 2 = 2ª fase (o dobro de abates) e o jogo cobra gold para desbloquear; e assim por diante.");
            dicas.SetToolTip(goldMax, "Se um desbloqueio custar mais que isso, o bot não paga e avisa no registro.");
            dicas.SetToolTip(ligado, "Desligado: o bot volta para a caçada que estava antes. A fila fica guardada.");
            dicas.SetToolTip(aplicarTodas, "Põe o nível ao lado em todas as caçadas da fila");

            lista.DrawItem += DesenharLista;
            listaFila.DrawItem += DesenharFila;
            lista.MouseDown += CliqueLista;
            lista.DoubleClick += delegate { Alternar(lista.SelectedItem as Cacada); };
            listaFila.SelectedIndexChanged += delegate { SelecionouFila(); var i = listaFila.SelectedItem as Item; if (i != null) MostrarMonstros(i.local); };
            lista.SelectedIndexChanged += delegate { var c = lista.SelectedItem as Cacada; if (c != null) MostrarMonstros(c.nome); };
            procurar.TextChanged += delegate { Filtrar(); };
            nivel.ValueChanged += delegate { var i = listaFila.SelectedItem as Item; if (i != null && !carregandoNivel) { i.nivel = (int)nivel.Value; Marcar(); listaFila.Invalidate(); lista.Invalidate(); } };
            aplicarTodas.Click += delegate { foreach (var i in fila) i.nivel = (int)nivel.Value; Marcar(); listaFila.Invalidate(); lista.Invalidate(); };
            subir.Click += delegate { Mover(-1); };
            descer.Click += delegate { Mover(1); };
            tirar.Click += delegate { var i = listaFila.SelectedItem as Item; if (i != null) Alternar(todas.FirstOrDefault(c => c.nome == i.local)); };
            ligado.CheckedChanged += delegate { Marcar(); AtualizarSelo(); };
            goldMax.ValueChanged += delegate { Marcar(); };
            salvar.Click += delegate { Salvar(); };
            fechar.Click += delegate { Close(); };
            FormClosing += delegate(object s, FormClosingEventArgs e)
            {
                if (mudou && Aviso.Show(this, "Há mudanças que não foram salvas. Fechar mesmo assim?", "Hubs Idle", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes)
                    e.Cancel = true;
            };
            CancelButton = fechar;
            Load += delegate { Carregar(); };
        }

        bool carregandoNivel;

        void Marcar()
        {
            mudou = true; salvar.Enabled = true;
            if (vista.Length > 0) { var v = vista; vista = ""; MostrarMonstros(v); }
        }

        // ---------- dados ----------
        static Dictionary<string, object> Json(string caminho)
        {
            try { return new JavaScriptSerializer { MaxJsonLength = int.MaxValue }.DeserializeObject(File.ReadAllText(caminho, Encoding.UTF8)) as Dictionary<string, object>; }
            catch (Exception) { return null; }
        }

        static Image Figura(object base64)
        {
            var s = base64 as string;
            if (string.IsNullOrEmpty(s)) return null;
            try { return Image.FromStream(new MemoryStream(Convert.FromBase64String(s))); }
            catch (Exception) { return null; }
        }

        static void Pintar(Graphics g, Image figura, Rectangle onde)
        {
            if (figura == null) return;
            g.InterpolationMode = InterpolationMode.NearestNeighbor;
            g.PixelOffsetMode = PixelOffsetMode.Half;
            int lado = Math.Min(figura.Width, figura.Height);
            if (lado > 0) g.DrawImage(figura, onde, new Rectangle(0, 0, lado, lado), GraphicsUnit.Pixel);
        }

        void Carregar()
        {
            var cat = Json(Path.Combine(raiz, "conhecimento", "catalogo.json"));
            if (cat == null)
            {
                aviso.Text = "Não achei a lista de caçadas. Abra \"Caçada\" uma vez (ela lê o jogo) e volte aqui.";
                salvar.Enabled = false;
                return;
            }
            foreach (var par in cat)
            {
                var d = par.Value as Dictionary<string, object>;
                if (d == null) continue;
                var ms = d.ContainsKey("monstros") ? d["monstros"] as object[] : null;
                todas.Add(new Cacada { nome = par.Key, ordem = d.ContainsKey("ordem") ? Convert.ToInt32(d["ordem"]) : 0,
                    figura = Figuras.DaCacada(raiz, d.ContainsKey("figura") ? d["figura"] : null, ms == null || ms.Length == 0 ? null : ms[0] as string), monstros = ms == null ? "" : string.Join(", ", ms.Cast<string>().ToArray()) });
            }
            todas.Sort((a, b) => a.ordem.CompareTo(b.ordem));
            var plano = Json(arqPlano);
            if (plano != null)
            {
                if (plano.ContainsKey("ativo")) ligado.Checked = Convert.ToBoolean(plano["ativo"]);
                if (plano.ContainsKey("gold_max")) goldMax.Value = (decimal)Math.Max(0, Math.Min(1000, Convert.ToDouble(plano["gold_max"]) / 1e6));
                var cs = plano.ContainsKey("cacadas") ? plano["cacadas"] as object[] : null;
                if (cs != null)
                    foreach (Dictionary<string, object> c in cs)
                        if (todas.Any(t => t.nome == (string)c["local"]))
                            fila.Add(new Item { local = (string)c["local"], nivel = Math.Max(1, Convert.ToInt32(c["nivel"])) });
            }
            LerEstado();
            Filtrar();
            RecarregarFila();
            mudou = false; salvar.Enabled = false;
            AtualizarSelo();
            var relogio = new Timer { Interval = 15000 };
            relogio.Tick += delegate { LerEstado(); lista.Invalidate(); listaFila.Invalidate(); AtualizarSelo(); if (vista.Length > 0) { var v = vista; vista = ""; MostrarMonstros(v); } };
            relogio.Start();
            // lê na hora a caçada desta party, e cada outra que for aberta nesta janela
            Shown += delegate { var agora = CacadaDialog.Atual(raiz); var c = todas.FirstOrDefault(q => q.nome == agora); if (c != null) { if (lista.Items.Contains(c)) lista.SelectedItem = c; MostrarMonstros(c.nome); LerNoJogo(c.nome); } };
            Disposed += delegate { relogio.Stop(); relogio.Dispose(); };
        }

        readonly HashSet<string> jaLidos = new HashSet<string>();
        void LerNoJogo(string local)
        {
            if (!IsHandleCreated || !jaLidos.Add(local)) return;
            System.Threading.ThreadPool.QueueUserWorkItem(delegate
            {
                // um de cada vez: duas leituras juntas brigariam pela mesma tela
                lock (jaLidos) Bot.Python(raiz, "-X utf8 \"" + Path.Combine(raiz, "ler_bestiario.py") + "\" \"" + local.Replace("\"", "") + "\"", 90000);
                if (!IsDisposed) try { BeginInvoke((Action)delegate { LerEstado(); lista.Invalidate(); listaFila.Invalidate(); if (vista.Length > 0) { var v = vista; vista = ""; MostrarMonstros(v); } }); } catch (Exception) { }
            });
        }

        void LerEstado()
        {
            estado = Json(arqEstado) ?? new Dictionary<string, object>();
        }

        // "3/6 monstros no nível" lido do que o bot gravou; "" se ainda não leu
        string Progresso(Item i)
        {
            try
            {
                var cs = estado.ContainsKey("cacadas") ? estado["cacadas"] as Dictionary<string, object> : null;
                if (cs == null || !cs.ContainsKey(i.local)) return "";
                var c = (Dictionary<string, object>)cs[i.local];
                var ms = (Dictionary<string, object>)c["monstros"];
                int total = ms.Count, certos = 0, menor = int.MaxValue;
                foreach (var m in ms)
                {
                    var d = (Dictionary<string, object>)m.Value;
                    if (d["nivel"] != null && Convert.ToInt32(d["nivel"]) >= i.nivel) certos++;
                    if (d["nivel"] != null) menor = Math.Min(menor, Convert.ToInt32(d["nivel"]));
                }
                var conc = estado.ContainsKey("concluidas") ? estado["concluidas"] as Dictionary<string, object> : null;
                if (conc != null && conc.ContainsKey(i.local + "|" + i.nivel)) return "✓ concluída (nível " + i.nivel + " nos quatro)";
                if (Convert.ToInt32(c["nivel_alvo"]) != i.nivel) return "";
                return certos + "/" + total + " monstros no nível " + i.nivel + (menor != int.MaxValue ? "  ·  o mais atrasado está no nível " + menor : "");
            }
            catch (Exception) { return ""; }
        }

        bool Atual(string local)
        {
            return estado.ContainsKey("atual") && (estado["atual"] as string) == local;
        }

        void AtualizarSelo()
        {
            if (!ligado.Checked) cabecalho.Atualizar(cabecalho.Titulo, cabecalho.Sub, "desligado", Fraco);
            else if (fila.Count == 0) cabecalho.Atualizar(cabecalho.Titulo, cabecalho.Sub, "fila vazia", Visual.Laranja);
            else cabecalho.Atualizar(cabecalho.Titulo, cabecalho.Sub, "ligado · " + fila.Count + (fila.Count == 1 ? " caçada" : " caçadas"), Verde);
        }

        // ---------- lista de caçadas ----------
        void Filtrar()
        {
            var t = procurar.Text.Trim().ToLowerInvariant();
            lista.BeginUpdate();
            lista.Items.Clear();
            foreach (var c in todas)
                if (t.Length == 0 || c.nome.ToLowerInvariant().Contains(t) || c.monstros.ToLowerInvariant().Contains(t)) lista.Items.Add(c);
            lista.EndUpdate();
            contagem.Text = lista.Items.Count == todas.Count ? todas.Count + " caçadas" : lista.Items.Count + " de " + todas.Count + " caçadas";
        }

        void CliqueLista(object s, MouseEventArgs e)
        {
            int i = lista.IndexFromPoint(e.Location);
            if (i < 0 || e.X > 44) return;
            Alternar(lista.Items[i] as Cacada);
        }

        void Alternar(Cacada c)
        {
            if (c == null) return;
            var i = fila.FirstOrDefault(q => q.local == c.nome);
            if (i != null) fila.Remove(i);
            else fila.Add(new Item { local = c.nome, nivel = (int)nivel.Value });
            Marcar();
            lista.Invalidate();
            RecarregarFila(i == null ? fila.Count - 1 : -1);
            AtualizarSelo();
        }

        void DesenharLista(object sender, DrawItemEventArgs e)
        {
            if (e.Index < 0) return;
            var g = e.Graphics;
            var c = (Cacada)lista.Items[e.Index];
            var item = fila.FirstOrDefault(q => q.local == c.nome);
            bool marcada = item != null;
            bool sel = (e.State & DrawItemState.Selected) != 0;
            using (var pincel = new SolidBrush(sel ? Visual.CartaoHover : (e.Index % 2 == 0 ? Campo : Visual.Linha2))) g.FillRectangle(pincel, e.Bounds);
            using (var linha = new Pen(Color.FromArgb(28, 37, 56))) g.DrawLine(linha, e.Bounds.X, e.Bounds.Bottom - 1, e.Bounds.Right, e.Bounds.Bottom - 1);
            g.SmoothingMode = SmoothingMode.AntiAlias;
            var quadrado = new Rectangle(e.Bounds.X + 12, e.Bounds.Y + 27, 22, 22);
            using (var caminho = Visual.Redondo(quadrado, 4))
            using (var fundo = new SolidBrush(marcada ? Visual.Mix(Ouro, Campo, 0.25) : Color.FromArgb(12, 17, 28)))
            using (var borda = new Pen(marcada ? Ouro : Visual.Borda, 1.5f)) { g.FillPath(fundo, caminho); g.DrawPath(borda, caminho); }
            g.SmoothingMode = SmoothingMode.Default;
            if (marcada) TextRenderer.DrawText(g, "✔", Visual.F("Segoe UI Symbol", 10f, FontStyle.Bold), quadrado, Ouro, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPadding);
            var caixa = new Rectangle(e.Bounds.X + 44, e.Bounds.Y + 12, 54, 54);
            using (var caminho = Visual.Redondo(caixa, 6))
            using (var fundo = new SolidBrush(Color.FromArgb(12, 17, 28)))
            using (var borda = new Pen(marcada ? Ouro : Visual.Borda)) { g.SmoothingMode = SmoothingMode.AntiAlias; g.FillPath(fundo, caminho); g.DrawPath(borda, caminho); g.SmoothingMode = SmoothingMode.Default; }
            Pintar(g, c.figura, new Rectangle(caixa.X + 3, caixa.Y + 3, 48, 48));
            const TextFormatFlags corta = TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding | TextFormatFlags.SingleLine;
            int x = e.Bounds.X + 108, dir = e.Bounds.Right - 12;
            int reservado = 0;
            if (marcada) reservado = Visual.Selo(g, "nº " + (fila.IndexOf(item) + 1) + " · nível " + item.nivel, Visual.F(7.75f, FontStyle.Bold), Ouro, dir, e.Bounds.Y + 8, 18) + 6;
            TextRenderer.DrawText(g, c.ordem + ".  " + c.nome, Visual.F(9.5f, FontStyle.Bold), new Rectangle(x, e.Bounds.Y + 8, Math.Max(60, dir - x - reservado), 18), marcada ? Ouro : Texto, corta);
            TextRenderer.DrawText(g, c.monstros, Visual.F(8.25f, FontStyle.Regular), new Rectangle(x, e.Bounds.Y + 30, dir - x, 16), Fraco, corta);
            if (marcada)
            {
                var p = Progresso(item);
                TextRenderer.DrawText(g, p.Length > 0 ? p : "ainda não lido pelo bot", Visual.F(8.5f, FontStyle.Regular), new Rectangle(x, e.Bounds.Y + 50, dir - x, 16),
                    p.StartsWith("✓") ? Verde : Fraco, corta);
            }
        }

        // ---------- a fila ----------
        void RecarregarFila(int selecionar = -2)
        {
            int atual = selecionar != -2 ? selecionar : listaFila.SelectedIndex;
            listaFila.BeginUpdate();
            listaFila.Items.Clear();
            foreach (var i in fila) listaFila.Items.Add(i);
            listaFila.EndUpdate();
            if (listaFila.Items.Count > 0) listaFila.SelectedIndex = Math.Max(0, Math.Min(atual, listaFila.Items.Count - 1));
            SelecionouFila();
        }

        void SelecionouFila()
        {
            var i = listaFila.SelectedItem as Item;
            subir.Enabled = i != null && listaFila.SelectedIndex > 0;
            descer.Enabled = i != null && listaFila.SelectedIndex < listaFila.Items.Count - 1;
            tirar.Enabled = i != null;
            if (i == null) { nivelRotulo.Text = "Nível do Bestiary da caçada selecionada na fila:"; return; }
            nivelRotulo.Text = "Nível do Bestiary de \"" + i.local + "\":";
            carregandoNivel = true; nivel.Value = Math.Max(nivel.Minimum, Math.Min(nivel.Maximum, i.nivel)); carregandoNivel = false;
        }

        void Mover(int d)
        {
            int k = listaFila.SelectedIndex, n = k + d;
            if (k < 0 || n < 0 || n >= fila.Count) return;
            var i = fila[k]; fila.RemoveAt(k); fila.Insert(n, i);
            Marcar(); lista.Invalidate();
            RecarregarFila(n);
        }

        void DesenharFila(object sender, DrawItemEventArgs e)
        {
            if (e.Index < 0) return;
            var g = e.Graphics;
            var i = (Item)listaFila.Items[e.Index];
            var c = todas.FirstOrDefault(q => q.nome == i.local);
            bool sel = (e.State & DrawItemState.Selected) != 0, agora = Atual(i.local);
            using (var pincel = new SolidBrush(sel ? Visual.CartaoHover : (e.Index % 2 == 0 ? Campo : Visual.Linha2))) g.FillRectangle(pincel, e.Bounds);
            using (var linha = new Pen(Color.FromArgb(28, 37, 56))) g.DrawLine(linha, e.Bounds.X, e.Bounds.Bottom - 1, e.Bounds.Right, e.Bounds.Bottom - 1);
            if (sel || agora) using (var pincel = new SolidBrush(sel ? Ouro : Visual.Mix(Verde, Campo, 0.5))) g.FillRectangle(pincel, e.Bounds.X, e.Bounds.Y, 4, e.Bounds.Height);
            TextRenderer.DrawText(g, (e.Index + 1).ToString(), Visual.F(16f, FontStyle.Bold), new Rectangle(e.Bounds.X + 10, e.Bounds.Y, 34, e.Bounds.Height), Ouro,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPadding);
            var caixa = new Rectangle(e.Bounds.X + 50, e.Bounds.Y + 11, 62, 62);
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (var caminho = Visual.Redondo(caixa, 6))
            using (var fundo = new SolidBrush(Color.FromArgb(12, 17, 28)))
            using (var borda = new Pen(agora ? Verde : Visual.Borda)) { g.FillPath(fundo, caminho); g.DrawPath(borda, caminho); }
            g.SmoothingMode = SmoothingMode.Default;
            if (c != null) Pintar(g, c.figura, new Rectangle(caixa.X + 3, caixa.Y + 3, 56, 56));
            const TextFormatFlags corta = TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding | TextFormatFlags.SingleLine;
            int x = e.Bounds.X + 124, dir = e.Bounds.Right - 12, reservado = 0;
            if (agora) reservado = Visual.Selo(g, "FAZENDO AGORA", Visual.F(7.75f, FontStyle.Bold), Verde, dir, e.Bounds.Y + 8, 18) + 6;
            TextRenderer.DrawText(g, i.local, Visual.F(10f, FontStyle.Bold), new Rectangle(x, e.Bounds.Y + 8, Math.Max(60, dir - x - reservado), 20), Texto, corta);
            TextRenderer.DrawText(g, c != null ? c.monstros : "", Visual.F(8.25f, FontStyle.Regular), new Rectangle(x, e.Bounds.Y + 30, dir - x, 16), Fraco, corta);
            var p = Progresso(i);
            TextRenderer.DrawText(g, "Meta: nível " + i.nivel + (p.Length > 0 ? "   ·   " + p : ""), Visual.F(8.75f, FontStyle.Bold),
                new Rectangle(x, e.Bounds.Y + 52, dir - x, 16), p.StartsWith("✓") ? Verde : Ouro, corta);
        }

        // ---------- monstros da caçada ----------
        void CarregarFiguras()
        {
            if (figurasMonstro != null) return;
            figurasMonstro = new Dictionary<string, Image>();
            var fichas = Json(Path.Combine(raiz, "conhecimento", "monstros.json"));
            if (fichas == null) return;
            foreach (var par in fichas)
            {
                var d = par.Value as Dictionary<string, object>;
                if (d != null && d.ContainsKey("figura")) { var f = Figura(d["figura"]); if (f != null) figurasMonstro[par.Key] = f; }
            }
        }

        // nível e abates de um monstro (o menor entre os quatro) como o bot gravou; null = ainda não lido
        Dictionary<string, object> LidoDe(string local, string monstro)
        {
            try
            {
                var cs = estado.ContainsKey("cacadas") ? estado["cacadas"] as Dictionary<string, object> : null;
                if (cs == null || !cs.ContainsKey(local)) return null;
                var ms = (Dictionary<string, object>)((Dictionary<string, object>)cs[local])["monstros"];
                return ms.ContainsKey(monstro) ? ms[monstro] as Dictionary<string, object> : null;
            }
            catch (Exception) { return null; }
        }

        void MostrarMonstros(string local)
        {
            if (local == vista) return;
            vista = local;
            LerNoJogo(local);
            CarregarFiguras();
            var c = todas.FirstOrDefault(q => q.nome == local);
            var item = fila.FirstOrDefault(q => q.local == local);
            int meta = item != null ? item.nivel : (int)nivel.Value;
            faixa.SuspendLayout();
            foreach (Control k in faixa.Controls.Cast<Control>().ToList()) { faixa.Controls.Remove(k); k.Dispose(); }
            if (c != null)
            {
                var nomes = c.monstros.Split(new[] { ", " }, StringSplitOptions.RemoveEmptyEntries);
                faixaTitulo.Text = "MONSTROS DE " + c.nome.ToUpperInvariant() + "  ·  " + nomes.Length + (nomes.Length == 1 ? " espécie" : " espécies")
                    + (item != null ? "  ·  meta: nível " + meta : "  ·  fora da fila");
                foreach (var n in nomes) faixa.Controls.Add(Bloco(local, n, meta, item != null));
            }
            faixa.ResumeLayout();
        }

        Panel Bloco(string local, string nome, int meta, bool naFila)
        {
            var lido = LidoDe(local, nome);
            int? nv = lido != null && lido.ContainsKey("nivel") && lido["nivel"] != null ? (int?)Convert.ToInt32(lido["nivel"]) : null;
            long ab = lido != null && lido.ContainsKey("abates") && lido["abates"] != null ? Convert.ToInt64(lido["abates"]) : -1;
            Image fig; figurasMonstro.TryGetValue(nome, out fig);
            Color cor = nv == null ? Fraco : nv.Value >= meta ? Verde : Ouro;
            string linha1 = nv == null ? "ainda não lido" : "nível " + nv.Value + (naFila ? " de " + meta : "");
            string linha2 = ab >= 0 ? ab.ToString("N0", new System.Globalization.CultureInfo("pt-BR")) + " abates" : "";
            var b = new Panel { Size = new Size(132, 128), Margin = new Padding(0, 0, 8, 0), BackColor = Visual.Cartao };
            var vivo = Figuras.Monstro(raiz, nome);
            if (vivo != null && vivo.Animado) Figuras.Animar(b);
            b.Paint += delegate(object s, PaintEventArgs e)
            {
                var g = e.Graphics;
                using (var barra = new SolidBrush(cor)) g.FillRectangle(barra, 0, 0, b.Width, 3);
                var caixa = new Rectangle((b.Width - 62) / 2, 10, 62, 62);
                g.SmoothingMode = SmoothingMode.AntiAlias;
                using (var caminho = Visual.Redondo(caixa, 6))
                using (var fundo = new SolidBrush(Color.FromArgb(12, 17, 28))) g.FillPath(fundo, caminho);
                g.SmoothingMode = SmoothingMode.Default;
                if (vivo != null) vivo.Desenhar(g, new Rectangle(caixa.X + 3, caixa.Y + 3, 56, 56));
                else Pintar(g, fig, new Rectangle(caixa.X + 3, caixa.Y + 3, 56, 56));
                const TextFormatFlags f = TextFormatFlags.HorizontalCenter | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding | TextFormatFlags.SingleLine;
                TextRenderer.DrawText(g, nome, Visual.F(9f, FontStyle.Bold), new Rectangle(4, 78, b.Width - 8, 16), Texto, f);
                TextRenderer.DrawText(g, linha1, Visual.F(8.5f, FontStyle.Bold), new Rectangle(4, 95, b.Width - 8, 15), cor, f);
                if (linha2.Length > 0) TextRenderer.DrawText(g, linha2, Visual.F(8f, FontStyle.Regular), new Rectangle(4, 110, b.Width - 8, 14), Fraco, f);
            };
            dicas.SetToolTip(b, nome + (nv == null ? ": o bot ainda não leu o bestiário desta caçada." : ": nível " + nv.Value + " (o mais atrasado dos quatro)."));
            return b;
        }

        // ---------- salvar ----------
        void Salvar()
        {
            if (ligado.Checked && fila.Count == 0)
            {
                Aviso.Show(this, "A fila está vazia. Marque ao menos uma caçada ou desligue o modo.", "Hubs Idle");
                return;
            }
            var cacadas = new List<object>();
            foreach (var i in fila)
                cacadas.Add(new Dictionary<string, object> { { "local", i.local }, { "nivel", i.nivel } });
            var plano = new Dictionary<string, object> { { "ativo", ligado.Checked }, { "gold_max", (long)((double)goldMax.Value * 1e6) }, { "cacadas", cacadas } };
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(arqPlano));
                var texto = new JavaScriptSerializer().Serialize(plano);
                var tmp = arqPlano + ".tmp";
                File.WriteAllText(tmp, texto, new UTF8Encoding(false));
                if (File.Exists(arqPlano)) File.Delete(arqPlano);
                File.Move(tmp, arqPlano);
            }
            catch (Exception ex)
            {
                Aviso.Show(this, "Não consegui salvar: " + ex.Message, "Hubs Idle");
                return;
            }
            mudou = false; salvar.Enabled = false;
            aviso.Text = ligado.Checked ? "Salvo às " + DateTime.Now.ToString("HH:mm:ss") + ". O bot vai seguir a fila."
                : "Salvo às " + DateTime.Now.ToString("HH:mm:ss") + ". Modo desligado: o bot volta para a caçada de antes.";
        }
    }
}
