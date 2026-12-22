using System; using System.Collections.Generic; using System.Diagnostics; using System.Drawing; using System.Drawing.Drawing2D;
using System.IO; using System.Linq; using System.Text; using System.Text.RegularExpressions; using System.Threading.Tasks;
using System.Web.Script.Serialization; using System.Windows.Forms;
namespace HunteraHub
{
    // Escolher a caçada: lista com figura e monstros, detalhes lidos do jogo (perfil.py) e troca só com "Aplicar".
    public class CacadaDialog : Form
    {
        static readonly Color Fundo = Color.FromArgb(23, 30, 46), Campo = Color.FromArgb(15, 20, 32), Cartao = Color.FromArgb(29, 38, 58),
            Texto = Color.FromArgb(232, 236, 244), Fraco = Color.FromArgb(150, 160, 180), Ouro = Color.FromArgb(230, 180, 80),
            Verde = Color.FromArgb(85, 197, 138);
        static readonly Font FontForte = new Font("Segoe UI", 9.5f, FontStyle.Bold),
            FontFina = new Font("Segoe UI", 8.25f);

        class Hunt
        {
            public string nome, monstros, recorde; public int ordem; public Image figura; public double xp; public double saldo; public bool risco; public string[] nomes;

            public string Estimativa()
            {
                if (xp <= 0 && saldo == 0) return "";
                var partes = new List<string>();
                if (xp > 0)
                {
                    var v = xp >= 1e6 ? (xp / 1e6).ToString("0.0") + "kk" : (xp / 1e3).ToString("0") + "k";
                    partes.Add("XP/h: " + v);
                }
                if (saldo != 0)
                {
                    double abs = Math.Abs(saldo);
                    var s = abs >= 1e6 ? (abs / 1e6).ToString("0.0") + "kk/h" : (abs / 1e3).ToString("0") + "k/h";
                    partes.Add("Saldo: " + (saldo > 0 ? "+" : "-") + s);
                }
                return string.Join("   ·   ", partes.ToArray()) + (risco ? "   ⚠ arriscada" : "");
            }
        }

        readonly string raiz;
        readonly List<Hunt> todas = new List<Hunt>();
        readonly Dictionary<string, Tuple<bool, Dictionary<string, object>>> lidas = new Dictionary<string, Tuple<bool, Dictionary<string, object>>>();
        Dictionary<string, object> fichas = new Dictionary<string, object>();   // monstros já lidos antes: aparecem na hora
        TextBox procurar, proposta;
        ComboBox ordem;
        ListaSuave lista;
        Label titulo, resumo, contagemLista, dica;
        CabecalhoHub cabecalho;
        ToolTip dicas = new ToolTip();
        FlowLayoutPanel monstros;
        BotaoHub ver, aplicar, manual;
        public string AbrirChar;              // o Hub mostra a tela deste personagem depois de fechar
        string atual, mostrada = "";          // mostrada = a caçada cuja proposta pode ser aplicada

        public static string Atual(string raiz)
        {
            try
            {
                var m = Regex.Match(File.ReadAllText(Path.Combine(raiz, "config.json"), Encoding.UTF8), "\"hunt\"\\s*:\\s*\\{[^{}]*?\"local\"\\s*:\\s*\"([^\"]*)\"");
                return m.Success ? m.Groups[1].Value : "?";
            }
            catch (Exception) { return "?"; }
        }

        [System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)]
        static extern IntPtr SendMessage(IntPtr h, int msg, IntPtr w, string l);

        public CacadaDialog(string raiz)
        {
            this.raiz = raiz;
            atual = Atual(raiz);
            Text = "Escolher a caçada";
            StartPosition = FormStartPosition.CenterParent;
            FormBorderStyle = FormBorderStyle.Sizable;
            MaximizeBox = true; MinimizeBox = false; ShowInTaskbar = false;
            ClientSize = new Size(1060, 720);
            MinimumSize = new Size(900, 600);
            BackColor = Visual.Painel; ForeColor = Texto;
            Font = new Font("Segoe UI", 9f);
            dicas.InitialDelay = 350;

            // lado direito (detalhes) — primeiro, para o encaixe funcionar
            var direita = new Panel { Dock = DockStyle.Fill, BackColor = Visual.Painel, Padding = new Padding(16, 10, 16, 6) };
            var tabela = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 6, BackColor = Visual.Painel };
            tabela.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            tabela.RowStyles.Add(new RowStyle(SizeType.Absolute, 36));
            tabela.RowStyles.Add(new RowStyle(SizeType.Absolute, 44));
            tabela.RowStyles.Add(new RowStyle(SizeType.Absolute, 24));
            tabela.RowStyles.Add(new RowStyle(SizeType.Percent, 56));
            tabela.RowStyles.Add(new RowStyle(SizeType.Absolute, 24));
            tabela.RowStyles.Add(new RowStyle(SizeType.Percent, 44));
            titulo = new Label { Text = "Selecione uma caçada", Dock = DockStyle.Fill, ForeColor = Ouro, Font = Visual.F(14f, FontStyle.Bold), UseMnemonic = false,
                AutoEllipsis = true, TextAlign = ContentAlignment.MiddleLeft };
            resumo = new Label { Text = "Escolha uma caçada na lista ao lado para ver os monstros, o XP e o que o bot usaria.", Dock = DockStyle.Fill, ForeColor = Fraco,
                UseMnemonic = false, AutoEllipsis = true };
            monstros = new FlowLayoutPanel { Dock = DockStyle.Fill, AutoScroll = true, FlowDirection = FlowDirection.TopDown, WrapContents = false,
                BackColor = Visual.Fundo, Padding = new Padding(6, 6, 0, 0), Margin = new Padding(0) };
            proposta = new TextBox { Dock = DockStyle.Fill, Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, BackColor = Visual.Fundo,
                ForeColor = Texto, BorderStyle = BorderStyle.None, Font = new Font("Consolas", 9f), Margin = new Padding(0) };
            tabela.Controls.Add(titulo, 0, 0);
            tabela.Controls.Add(resumo, 0, 1);
            tabela.Controls.Add(Secao("MONSTROS DA CAÇADA  ·  verde = fraco a esse elemento, laranja = resiste"), 0, 2);
            tabela.Controls.Add(monstros, 0, 3);
            tabela.Controls.Add(Secao("O QUE O BOT USARIA  ·  proposta de equipamento e magias"), 0, 4);
            tabela.Controls.Add(proposta, 0, 5);
            direita.Controls.Add(tabela);
            Controls.Add(direita);

            // lado esquerdo (lista)
            var esq = new Panel { Dock = DockStyle.Left, Width = 400, BackColor = Visual.Painel, Padding = new Padding(16, 10, 10, 6) };
            esq.Paint += delegate(object s, PaintEventArgs e) { using (var p = new Pen(Visual.Borda)) e.Graphics.DrawLine(p, esq.Width - 1, 0, esq.Width - 1, esq.Height); };
            lista = new ListaSuave { Dock = DockStyle.Fill, BackColor = Campo, ForeColor = Texto, BorderStyle = BorderStyle.None,
                DrawMode = DrawMode.OwnerDrawFixed, ItemHeight = 78, IntegralHeight = false };
            contagemLista = new Label { Dock = DockStyle.Bottom, Height = 22, ForeColor = Fraco, Text = "", TextAlign = ContentAlignment.MiddleLeft, UseMnemonic = false };
            var filtros = new Panel { Dock = DockStyle.Top, Height = 98, BackColor = Visual.Painel };
            var rotuloBusca = Secao("PROCURAR  ·  nome, número ou monstro");
            rotuloBusca.Dock = DockStyle.None;      // preenchendo o painel ele escondia a busca e a ordem
            rotuloBusca.Location = new Point(0, 0); rotuloBusca.Size = new Size(370, 20);
            filtros.Controls.Add(rotuloBusca);
            procurar = new TextBox { Location = new Point(0, 24), Width = 374, Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right,
                BackColor = Campo, ForeColor = Texto, BorderStyle = BorderStyle.FixedSingle, Font = Visual.F(10f, FontStyle.Regular) };
            ordem = new ComboBox { Location = new Point(0, 62), Size = new Size(374, 24), Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right,
                DropDownStyle = ComboBoxStyle.DropDownList, BackColor = Campo, ForeColor = Texto, FlatStyle = FlatStyle.Flat };
            ordem.Items.AddRange(new object[] { "Ordenar: ordem do jogo", "Ordenar: maior XP/h estimado", "Ordenar: maior saldo/h (lucro)" });
            ordem.SelectedIndex = 0;
            filtros.Controls.Add(procurar); filtros.Controls.Add(ordem);
            esq.Controls.Add(lista);
            esq.Controls.Add(contagemLista);
            esq.Controls.Add(filtros);
            Controls.Add(esq);
            HandleCreated += delegate { SendMessage(procurar.Handle, 0x1501, (IntPtr)1, "ex.: Demon, Library ou 83"); };

            // barra de baixo: explicação + botões
            var barra = new Panel { Dock = DockStyle.Bottom, Height = 60, BackColor = Visual.Painel };
            barra.Paint += delegate(object s, PaintEventArgs e) { using (var p = new Pen(Visual.Borda)) e.Graphics.DrawLine(p, 0, 0, barra.Width, 0); };
            var botoes = new FlowLayoutPanel { Dock = DockStyle.Right, Width = 470, FlowDirection = FlowDirection.RightToLeft, WrapContents = false,
                Padding = new Padding(0, 11, 12, 0), BackColor = Visual.Painel };
            var fechar = new BotaoHub { Text = "Fechar", Icone = "✕", Tom = Fraco, Size = new Size(110, 38), Margin = new Padding(6, 0, 0, 0) };
            aplicar = new BotaoHub { Text = "Aplicar esta caçada", Icone = "✔", Tom = Ouro, Primario = true, Size = new Size(190, 38), Margin = new Padding(6, 0, 0, 0) };
            ver = new BotaoHub { Text = "Ver detalhes", Icone = "👁", Tom = Visual.Azul, Size = new Size(140, 38), Margin = new Padding(6, 0, 0, 0) };
            ver.Icone = "◉";
            manual = new BotaoHub { Text = "Itens e skills à mão", Icone = "⚙", Tom = Visual.Verde, Size = new Size(220, 38), Margin = new Padding(6, 0, 0, 0), Enabled = false };
            botoes.Controls.Add(fechar); botoes.Controls.Add(aplicar); botoes.Controls.Add(ver); botoes.Controls.Add(manual);
            botoes.Width = 700;
            manual.Click += delegate
            {
                var h = lista.SelectedItem as Hunt;
                if (h == null) return;
                using (var janela = new ManualDialog(raiz, h.nome))
                {
                    janela.ShowDialog(this);
                    if (janela.AbrirChar != null) { AbrirChar = janela.AbrirChar; Close(); }
                }
            };
            dica = new Label { Dock = DockStyle.Fill, ForeColor = Fraco, TextAlign = ContentAlignment.MiddleLeft, UseMnemonic = false, Padding = new Padding(16, 0, 0, 0),
                Text = "1) escolha na lista   2) Ver detalhes (ou duplo clique)   3) Aplicar. Nada muda antes do passo 3." };
            barra.Controls.Add(dica);
            barra.Controls.Add(botoes);
            Controls.Add(barra);

            cabecalho = new CabecalhoHub { Icone = "◎", Titulo = "Escolher a caçada",
                Sub = "Veja os monstros, o XP e o lucro estimado de cada caçada e o que o bot usaria, antes de trocar os quatro personagens.",
                Selo = "Atual: " + atual, CorSelo = Ouro };
            Controls.Add(cabecalho);

            dicas.SetToolTip(ver, "Lê no jogo a vida, o XP e as resistências dos monstros desta caçada (alguns segundos)");
            dicas.SetToolTip(aplicar, "Troca a caçada dos quatro personagens para a que está na tela (pede confirmação)");
            dicas.SetToolTip(fechar, "Fecha sem mudar nada (Esc)");
            dicas.SetToolTip(procurar, "Digite parte do nome da caçada ou de um monstro, ou o número dela");
            dicas.SetToolTip(ordem, "XP/h e saldo/h são estimativas por personagem, sem bônus");
            ver.Enabled = false; aplicar.Enabled = false;
            monstros.SizeChanged += delegate { AjustarCartoes(); };

            ordem.SelectedIndexChanged += delegate { Filtrar(); };
            lista.DrawItem += Desenhar;
            lista.SelectedIndexChanged += delegate { Escolheu(); };
            lista.DoubleClick += delegate { if (ver.Enabled) Ver(); };
            procurar.TextChanged += delegate { Filtrar(); };
            ver.Click += delegate { Ver(); };
            aplicar.Click += delegate { Aplicar(); };
            fechar.Click += delegate { Close(); };
            AcceptButton = ver;
            CancelButton = fechar;
            Load += delegate { Carregar(); };
        }

        Label Secao(string texto)
        {
            return new Label { Text = texto, Dock = DockStyle.Fill, ForeColor = Fraco, Font = Visual.F(8f, FontStyle.Bold), UseMnemonic = false,
                TextAlign = ContentAlignment.BottomLeft, Padding = new Padding(0, 0, 0, 3), Margin = new Padding(0) };
        }

        void AjustarCartoes()
        {
            int largura = Math.Max(200, monstros.Width - monstros.Padding.Left - SystemInformation.VerticalScrollBarWidth - 6);   // sem barra de rolar de lado
            foreach (Control c in monstros.Controls) c.Width = largura;
        }

        Label Rotulo(string texto, int x, int y, int largura, int altura, Color cor, float tamanho, FontStyle estilo, Control onde = null)
        {
            var l = new Label { Text = texto, Location = new Point(x, y), Size = new Size(largura, altura), ForeColor = cor,
                Font = Visual.F(tamanho, estilo), UseMnemonic = false, AutoEllipsis = true };
            if (onde != null) l.Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right;
            (onde ?? this).Controls.Add(l);
            return l;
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
            g.InterpolationMode = InterpolationMode.NearestNeighbor;          // arte em pixel: sem borrar
            g.PixelOffsetMode = PixelOffsetMode.Half;
            int lado = Math.Min(figura.Width, figura.Height);
            if (lado <= 0) return;
            g.DrawImage(figura, onde, new Rectangle(0, 0, lado, lado), GraphicsUnit.Pixel);
        }

        void Desenhar(object sender, DrawItemEventArgs e)
        {
            if (e.Index < 0) return;
            var g = e.Graphics;
            var h = (Hunt)lista.Items[e.Index];
            bool marcada = (e.State & DrawItemState.Selected) != 0;
            bool ehAtual = h.nome == atual;
            using (var pincel = new SolidBrush(marcada ? Visual.CartaoHover : (e.Index % 2 == 0 ? Campo : Visual.Linha2))) g.FillRectangle(pincel, e.Bounds);
            using (var linha = new Pen(Color.FromArgb(28, 37, 56))) g.DrawLine(linha, e.Bounds.X, e.Bounds.Bottom - 1, e.Bounds.Right, e.Bounds.Bottom - 1);
            if (marcada || ehAtual) using (var pincel = new SolidBrush(marcada ? Ouro : Visual.Mix(Ouro, Campo, 0.4))) g.FillRectangle(pincel, e.Bounds.X, e.Bounds.Y, 4, e.Bounds.Height);
            var caixa = new Rectangle(e.Bounds.X + 12, e.Bounds.Y + 12, 54, 54);
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (var caminho = Visual.Redondo(caixa, 6))
            using (var fundo = new SolidBrush(Color.FromArgb(12, 17, 28)))
            using (var borda = new Pen(ehAtual ? Ouro : Visual.Borda)) { g.FillPath(fundo, caminho); g.DrawPath(borda, caminho); }
            g.SmoothingMode = SmoothingMode.Default;
            Pintar(g, h.figura, new Rectangle(caixa.X + 3, caixa.Y + 3, 48, 48));
            const TextFormatFlags corta = TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding | TextFormatFlags.SingleLine;
            int x = e.Bounds.X + 78, direita = e.Bounds.Right - 12;
            int reservado = 0;
            if (ehAtual) reservado = Visual.Selo(g, "ATUAL", Visual.F(7.75f, FontStyle.Bold), Ouro, direita, e.Bounds.Y + 8, 18) + 6;
            int largura = Math.Max(60, direita - x - reservado);
            TextRenderer.DrawText(g, h.ordem + ".  " + h.nome, FontForte, new Rectangle(x, e.Bounds.Y + 8, largura, 18), ehAtual ? Ouro : Texto, corta);
            TextRenderer.DrawText(g, h.monstros, FontFina, new Rectangle(x, e.Bounds.Y + 28, direita - x, 16), Fraco, corta);
            string est = h.Estimativa();
            TextRenderer.DrawText(g, est.Length > 0 ? est : "sem estimativa de XP", est.Length > 0 ? Visual.F(8.75f, FontStyle.Bold) : FontFina,
                new Rectangle(x, e.Bounds.Y + 44, direita - x, 16), est.Length == 0 ? Fraco : h.risco ? Visual.Laranja : Ouro, corta);
            if (h.recorde.Length > 0)
                TextRenderer.DrawText(g, "★ seu recorde: " + h.recorde.Replace("Party ", ""), Visual.F("Segoe UI Symbol", 8.25f, FontStyle.Regular), new Rectangle(x, e.Bounds.Y + 60, direita - x, 16), Verde, corta);
        }

        // roda o perfil.py sem travar a janela
        Task<Tuple<int, string>> Rodar(string argumentos)
        {
            return Task.Factory.StartNew(() =>
            {
                string python = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Programs\Python\Python313\pythonw.exe");
                if (!File.Exists(python)) python = "pythonw.exe";
                var inicio = new ProcessStartInfo(python, "\"" + Path.Combine(raiz, "perfil.py") + "\" " + argumentos);
                inicio.WorkingDirectory = raiz;
                inicio.UseShellExecute = false;
                inicio.CreateNoWindow = true;
                inicio.RedirectStandardOutput = true;
                inicio.RedirectStandardError = true;
                inicio.StandardOutputEncoding = Encoding.UTF8;
                inicio.StandardErrorEncoding = Encoding.UTF8;
                inicio.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
                inicio.EnvironmentVariables["HUNTERA_PORTA"] = "9223";
                using (var p = Process.Start(inicio))
                {
                    var erro = p.StandardError.ReadToEndAsync();
                    string saida = p.StandardOutput.ReadToEnd();
                    p.WaitForExit();
                    if (saida.Trim().Length == 0 && erro.Result.Trim().Length > 0)
                    {
                        var linhas = erro.Result.Trim().Split('\n');
                        saida = "Não deu certo: " + linhas[linhas.Length - 1].Trim();
                    }
                    return Tuple.Create(p.ExitCode, saida.Trim());
                }
            });
        }

        static Dictionary<string, object> Json(string texto)
        {
            try { return new JavaScriptSerializer { MaxJsonLength = int.MaxValue }.DeserializeObject(texto) as Dictionary<string, object>; }
            catch (Exception) { return null; }
        }

        static string Campos(Dictionary<string, object> d, string chave)
        {
            object v;
            return d.TryGetValue(chave, out v) && v != null ? v.ToString() : "";
        }

        async void Carregar()
        {
            titulo.Text = "Lendo as caçadas no jogo...";
            contagemLista.Text = "carregando...";
            var r = await Rodar("lista");
            if (IsDisposed) return;
            var dados = Json(r.Item2);
            if (dados == null) { titulo.Text = "Não consegui ler as caçadas"; proposta.Text = "O EK está logado?\r\n\r\n" + r.Item2; return; }
            foreach (Dictionary<string, object> c in (object[])dados["cacadas"])
                todas.Add(new Hunt { nome = (string)c["nome"], ordem = Convert.ToInt32(c["ordem"]), figura = Figuras.DaCacada(raiz, c["figura"], ((object[])c["monstros"]).Cast<string>().FirstOrDefault()),
                    recorde = Campos(c, "recorde"), xp = c.ContainsKey("xp") && c["xp"] != null ? Convert.ToDouble(c["xp"]) : 0,
                    saldo = c.ContainsKey("saldo") && c["saldo"] != null ? Convert.ToDouble(c["saldo"]) : 0,
                    risco = c.ContainsKey("risco") && c["risco"] != null && Convert.ToBoolean(c["risco"]), monstros = string.Join(", ", ((object[])c["monstros"]).Cast<string>()),
                    nomes = ((object[])c["monstros"]).Cast<string>().ToArray() });
            if (dados.ContainsKey("fichas")) fichas = (Dictionary<string, object>)dados["fichas"];
            Filtrar();
            var achada = todas.FirstOrDefault(h => h.nome == atual);
            if (achada != null) { lista.SelectedItem = achada; lista.TopIndex = Math.Max(0, lista.SelectedIndex - 3); }
        }

        void Filtrar()
        {
            var t = procurar.Text.Trim().ToLowerInvariant();
            lista.BeginUpdate();
            lista.Items.Clear();
            IEnumerable<Hunt> fonte = todas;
            if (ordem.SelectedIndex == 1) fonte = todas.OrderByDescending(x => x.xp);
            else if (ordem.SelectedIndex == 2) fonte = todas.OrderByDescending(x => x.saldo);
            foreach (var h in fonte)
                if (t.Length == 0 || h.ordem.ToString() == t.TrimStart('0') || h.nome.ToLowerInvariant().Contains(t) || h.monstros.ToLowerInvariant().Contains(t)) lista.Items.Add(h);
            lista.EndUpdate();
            contagemLista.Text = lista.Items.Count == 0 ? (todas.Count == 0 ? "" : "Nenhuma caçada com esse filtro. Limpe a busca.")
                : (lista.Items.Count == todas.Count ? todas.Count + " caçadas" : lista.Items.Count + " de " + todas.Count + " caçadas");
        }

        void Escolheu()
        {
            var h = lista.SelectedItem as Hunt;
            ver.Enabled = h != null; manual.Enabled = h != null;
            aplicar.Enabled = h != null && h.nome == mostrada;
            if (h == null) return;
            if (lidas.ContainsKey(h.nome)) { Mostrar(h); return; }
            titulo.Text = h.ordem + ".  " + h.nome;
            resumo.Text = h.monstros + (h.recorde.Length > 0 ? "\nSeu recorde: " + h.recorde : "");
            MostrarMonstros(h.nomes.Where(fichas.ContainsKey).Select(n => (Dictionary<string, object>)fichas[n]));
            cabecalho.Atualizar(cabecalho.Titulo, cabecalho.Sub, "Atual: " + atual, Ouro);
            proposta.Text = "Clique em \"Ver detalhes\" (ou dê duplo clique na caçada) para ver o que o bot usaria " +
                "e para ler no jogo os monstros que ainda não apareceram aqui.\r\n\r\nO XP/h estimado é por personagem e sem bônus, como o recorde do jogo. É uma conta aproximada: não prevê morte e não calcula lucro.\r\n\r\nNada muda até você clicar em \"Aplicar\".\r\n\r\nO número na lista vai das primeiras caçadas do jogo (1) às últimas (" + todas.Count + ").";
        }

        async void Ver()
        {
            var h = lista.SelectedItem as Hunt;
            if (h == null) return;
            ver.Enabled = false; lista.Enabled = false; aplicar.Enabled = false;
            proposta.Text = "Lendo " + h.nome + " no jogo... (alguns segundos)";
            var r = await Rodar("mostrar \"" + h.nome.Replace("\"", "") + "\"");
            if (IsDisposed) return;
            ver.Enabled = true; lista.Enabled = true;
            var dados = Json(r.Item2);
            if (dados == null) { proposta.Text = r.Item2; return; }
            lidas[h.nome] = Tuple.Create(r.Item1 == 0, dados);
            Mostrar(h);
        }

        void Mostrar(Hunt h)
        {
            var lida = lidas[h.nome];
            var dados = lida.Item2;
            titulo.Text = h.ordem + ".  " + h.nome;
            var recorde = Campos(dados, "recorde");
            resumo.Text = Campos(dados, "descricao") + (recorde.Length > 0 ? "\nSeu recorde: " + recorde : "");
            MostrarMonstros(((object[])dados["monstros"]).Cast<Dictionary<string, object>>());
            proposta.Text = Campos(dados, "texto").Replace("\n", "\r\n");
            // só dá para aplicar o que está na tela e passou na conferência
            mostrada = lida.Item1 ? h.nome : "";
            aplicar.Enabled = mostrada == h.nome;
        }

        void MostrarMonstros(IEnumerable<Dictionary<string, object>> quais)
        {
            monstros.SuspendLayout();
            monstros.Controls.Clear();
            foreach (var m in quais) monstros.Controls.Add(CartaoDeMonstro(m));
            AjustarCartoes();
            monstros.ResumeLayout();
        }

        Panel CartaoDeMonstro(Dictionary<string, object> m)
        {
            var cartao = new Panel { Size = new Size(536, 92), BackColor = Cartao, Margin = new Padding(0, 0, 0, 5) };
            var figura = Figura(m["figura"]);
            var quadro = new Panel { Location = new Point(10, 8), Size = new Size(64, 64), BackColor = Color.FromArgb(12, 17, 28) };
            var vivo = Figuras.Monstro(raiz, Campos(m, "nome"));
            quadro.Paint += (s, e) => { var area = new Rectangle(2, 2, quadro.Width - 4, quadro.Height - 4); if (vivo != null) vivo.Desenhar(e.Graphics, area); else Pintar(e.Graphics, figura, area); };
            if (vivo != null && vivo.Animado) Figuras.Animar(quadro);
            cartao.Controls.Add(quadro);
            Rotulo(Campos(m, "nome"), 84, 6, 440, 20, Texto, 10.5f, FontStyle.Bold, cartao);
            Rotulo("Vida " + Campos(m, "vida") + "   ·   XP " + Campos(m, "xp") + "   ·   Golpe " + Campos(m, "golpe"), 84, 28, 440, 17, Fraco, 8.75f, FontStyle.Regular, cartao);
            var res = (Dictionary<string, object>)m["res"];
            var fraco = new List<string>(); var resiste = new List<string>();
            foreach (var par in res)
            {
                if (par.Key == "Life Drain") continue;
                int v = Convert.ToInt32(par.Value);
                if (v > 100) fraco.Add(par.Key + " " + v + "%");
                else if (v < 100) resiste.Add(v == 0 ? par.Key + " (imune)" : par.Key + " " + v + "%");
            }
            Rotulo(fraco.Count > 0 ? "▲ Fraco: " + string.Join(", ", fraco) : "Sem fraqueza", 84, 48, 440, 17, fraco.Count > 0 ? Verde : Fraco, 8.75f, FontStyle.Bold, cartao);
            Rotulo(resiste.Count > 0 ? "▼ Resiste: " + string.Join(", ", resiste) : "", 84, 67, 442, 17, Visual.Laranja, 8.5f, FontStyle.Regular, cartao);
            cartao.Paint += (s, e) =>
            {
                using (var b = new SolidBrush(fraco.Count > 0 ? Verde : Visual.Borda)) e.Graphics.FillRectangle(b, 0, 0, 3, cartao.Height);
            };
            return cartao;
        }

        async void Aplicar()
        {
            var nome = mostrada;
            if (nome == "") return;
            if (Aviso.Show(this, "Trocar a caçada para " + nome + "?\n\nSe o bot estiver ligado, ele tira os quatro da caçada atual e começa a nova.",
                "Hubs Idle", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
            aplicar.Enabled = false;
            // a proposta gravada é a da última caçada vista: monta de novo a desta antes de aplicar
            var antes = await Rodar("mostrar \"" + nome.Replace("\"", "") + "\"");
            var r = antes.Item1 == 0 ? await Rodar("aplicar \"" + nome.Replace("\"", "") + "\"") : antes;
            if (IsDisposed) return;
            Aviso.Show(this, antes.Item1 == 0 ? r.Item2 : "Não apliquei: a conferência da proposta falhou.", "Hubs Idle");
            if (r.Item1 == 0) Close();
            else aplicar.Enabled = true;
        }
    }
}
