using System; using System.Collections.Generic; using System.Diagnostics; using System.Drawing; using System.Drawing.Drawing2D;
using System.IO; using System.Linq; using System.Text; using System.Threading.Tasks;
using System.Web.Script.Serialization; using System.Windows.Forms;
namespace HunteraHub
{
    // ---------- Visual compartilhado pelas janelas secundárias (mesma paleta da lateral do Hub) ----------
    public static class Visual
    {
        public static readonly Color Fundo = Color.FromArgb(15, 20, 32), Painel = Color.FromArgb(23, 30, 46), Cartao = Color.FromArgb(29, 38, 58),
            CartaoHover = Color.FromArgb(38, 50, 76), Linha2 = Color.FromArgb(19, 26, 40), Borda = Color.FromArgb(46, 60, 88),
            Texto = Color.FromArgb(232, 236, 244), Fraco = Color.FromArgb(178, 188, 208), Ouro = Color.FromArgb(230, 180, 80),
            Verde = Color.FromArgb(85, 197, 138), Laranja = Color.FromArgb(232, 140, 90), Vermelho = Color.FromArgb(230, 90, 90),
            Azul = Color.FromArgb(110, 168, 254);

        static readonly Dictionary<string, Font> fontes = new Dictionary<string, Font>();

        public static Font F(float tamanho, FontStyle estilo)
        {
            return F("Segoe UI", tamanho, estilo);
        }

        public static Font F(string familia, float tamanho, FontStyle estilo)
        {
            string chave = familia + "|" + tamanho + "|" + (int)estilo;
            Font f;
            if (!fontes.TryGetValue(chave, out f)) { f = new Font(familia, tamanho, estilo); fontes[chave] = f; }
            return f;
        }

        public static Color Mix(Color a, Color b, double parteDeA)
        {
            return Color.FromArgb((int)(a.R * parteDeA + b.R * (1 - parteDeA)), (int)(a.G * parteDeA + b.G * (1 - parteDeA)), (int)(a.B * parteDeA + b.B * (1 - parteDeA)));
        }

        public static GraphicsPath Redondo(Rectangle r, int raio)
        {
            var p = new GraphicsPath();
            int d = raio * 2;
            if (d > r.Height) d = r.Height;
            if (d > r.Width) d = r.Width;
            if (d < 2) { p.AddRectangle(r); return p; }
            p.AddArc(r.X, r.Y, d, d, 180, 90);
            p.AddArc(r.Right - d, r.Y, d, d, 270, 90);
            p.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
            p.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
            p.CloseFigure();
            return p;
        }

        // etiqueta arredondada ("pílula") alinhada à direita em xDireita; devolve a largura usada
        public static int Selo(Graphics g, string texto, Font fonte, Color cor, int xDireita, int y, int altura)
        {
            Size t = TextRenderer.MeasureText(g, texto, fonte, new Size(600, 40), TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix);
            int largura = t.Width + 18;
            var r = new Rectangle(xDireita - largura, y, largura, altura);
            var modo = g.SmoothingMode;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (var caminho = Redondo(r, altura / 2))
            using (var fundo = new SolidBrush(Mix(cor, Painel, 0.16)))
            using (var borda = new Pen(Mix(cor, Painel, 0.45)))
            {
                g.FillPath(fundo, caminho);
                g.DrawPath(borda, caminho);
            }
            g.SmoothingMode = modo;
            TextRenderer.DrawText(g, texto, fonte, r, cor, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix);
            return largura;
        }

        public static void Limpar(Graphics g, Control c)
        {
            g.Clear(c.Parent != null ? c.Parent.BackColor : c.BackColor);
        }
    }

    // Lista sem tremida ao redesenhar
    public class ListaSuave : ListBox
    {
        public ListaSuave()
        {
            SetStyle(ControlStyles.OptimizedDoubleBuffer | ControlStyles.AllPaintingInWmPaint | ControlStyles.ResizeRedraw, true);
            DoubleBuffered = true;
        }

        // o Windows apaga a lista inteira antes de redesenhar, e a animação fazia piscar:
        // só a sobra abaixo da última linha é apagada, cada linha já cobre o próprio fundo
        protected override void WndProc(ref Message m)
        {
            if (m.Msg == 0x14 && DrawMode != DrawMode.Normal)
            {
                int fim = Items.Count == 0 ? 0 : Math.Max(0, GetItemRectangle(Items.Count - 1).Bottom);
                if (fim < ClientSize.Height)
                    using (var g = Graphics.FromHdc(m.WParam))
                    using (var p = new SolidBrush(BackColor)) g.FillRectangle(p, 0, fim, ClientSize.Width, ClientSize.Height - fim);
                m.Result = (IntPtr)1;
                return;
            }
            base.WndProc(ref m);
        }
    }

    // Botão no estilo da lateral: ícone colorido + rótulo; "Primario" = preenchido; "Ativo" = botão de filtro ligado
    public class BotaoHub : Button
    {
        public string Icone = "";
        public Color Tom = Visual.Fraco;
        public bool Primario;
        bool ativo, sobre, preso;

        public bool Ativo { get { return ativo; } set { ativo = value; Invalidate(); } }

        public BotaoHub()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
            FlatStyle = FlatStyle.Flat;
            FlatAppearance.BorderSize = 0;
            Cursor = Cursors.Hand;
            Font = Visual.F(9f, FontStyle.Regular);
            Size = new Size(160, 34);
            BackColor = Visual.Cartao;
            ForeColor = Visual.Texto;
        }

        protected override void OnMouseEnter(EventArgs e) { sobre = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { sobre = false; preso = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnMouseDown(MouseEventArgs e) { preso = true; Invalidate(); base.OnMouseDown(e); }
        protected override void OnMouseUp(MouseEventArgs e) { preso = false; Invalidate(); base.OnMouseUp(e); }
        protected override void OnEnabledChanged(EventArgs e) { base.OnEnabledChanged(e); Invalidate(); }
        protected override void OnGotFocus(EventArgs e) { base.OnGotFocus(e); Invalidate(); }
        protected override void OnLostFocus(EventArgs e) { base.OnLostFocus(e); Invalidate(); }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            Visual.Limpar(g, this);
            Color fundo, borda, corTexto, corIcone;
            FontStyle estilo = FontStyle.Regular;
            if (!Enabled)
            {
                fundo = Color.FromArgb(22, 29, 44); borda = Color.FromArgb(34, 44, 66); corTexto = Color.FromArgb(98, 108, 128); corIcone = corTexto;
            }
            else if (Primario)
            {
                fundo = preso ? Visual.Mix(Tom, Color.Black, 0.75) : sobre ? Visual.Mix(Tom, Color.White, 0.85) : Tom;
                borda = fundo; corTexto = Color.FromArgb(15, 20, 32); corIcone = corTexto; estilo = FontStyle.Bold;
            }
            else if (ativo)
            {
                fundo = Visual.Mix(Tom, Visual.Cartao, 0.22); borda = Tom; corTexto = Tom; corIcone = Tom; estilo = FontStyle.Bold;
            }
            else
            {
                fundo = preso ? Visual.Fundo : sobre ? Visual.CartaoHover : Visual.Cartao;
                borda = sobre ? Tom : Visual.Borda; corTexto = Visual.Texto; corIcone = Tom;
            }
            if (Enabled && Focused && ShowFocusCues) borda = Visual.Ouro;
            var r = new Rectangle(0, 0, Width - 1, Height - 1);
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (var caminho = Visual.Redondo(r, 7))
            using (var pincel = new SolidBrush(fundo))
            using (var caneta = new Pen(borda))
            {
                g.FillPath(pincel, caminho);
                g.DrawPath(caneta, caminho);
            }
            g.SmoothingMode = SmoothingMode.Default;
            var fonteTexto = Visual.F(Font.FontFamily.Name, Font.Size, estilo);
            var fonteIcone = Visual.F("Segoe UI Symbol", Font.Size + 1f, FontStyle.Regular);
            const TextFormatFlags f = TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix | TextFormatFlags.SingleLine | TextFormatFlags.VerticalCenter;
            int wt = TextRenderer.MeasureText(g, Text, fonteTexto, new Size(2000, 40), f).Width;
            int wi = Icone.Length > 0 ? TextRenderer.MeasureText(g, Icone, fonteIcone, new Size(200, 40), f).Width + 7 : 0;
            int x = Math.Max(6, (Width - (wt + wi)) / 2);
            if (wi > 0) TextRenderer.DrawText(g, Icone, fonteIcone, new Rectangle(x, 0, wi, Height), corIcone, f);
            TextRenderer.DrawText(g, Text, fonteTexto, new Rectangle(x + wi, 0, Math.Max(10, Width - x - wi - 4), Height), corTexto, f | TextFormatFlags.EndEllipsis);
        }
    }

    // Faixa de título da janela: ícone + título + explicação curta; selo opcional à direita
    public class CabecalhoHub : Panel
    {
        public string Icone = "", Titulo = "", Sub = "", Selo = "";
        public Color CorSelo = Visual.Ouro;

        public CabecalhoHub()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
            Dock = DockStyle.Top;
            Height = 66;
            BackColor = Visual.Painel;
        }

        public void Atualizar(string titulo, string sub, string selo, Color corSelo)
        {
            Titulo = titulo; Sub = sub; Selo = selo; CorSelo = corSelo; Invalidate();
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.Clear(Visual.Painel);
            using (var barra = new SolidBrush(Visual.Ouro)) g.FillRectangle(barra, 0, 0, 4, Height);
            using (var linha = new Pen(Visual.Borda)) g.DrawLine(linha, 0, Height - 1, Width, Height - 1);
            const TextFormatFlags f = TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix | TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis;
            int x = 20;
            if (Icone.Length > 0)
            {
                TextRenderer.DrawText(g, Icone, Visual.F("Segoe UI Symbol", 16f, FontStyle.Regular), new Rectangle(x, 9, 34, 30), Visual.Ouro, f);
                x += 36;
            }
            int direita = Width - 18;
            if (Selo.Length > 0) direita -= Visual.Selo(g, Selo, Visual.F(9f, FontStyle.Bold), CorSelo, direita, 17, 26) + 10;
            TextRenderer.DrawText(g, Titulo, Visual.F(14f, FontStyle.Bold), new Rectangle(x, 8, Math.Max(40, direita - x), 28), Visual.Ouro, f);
            TextRenderer.DrawText(g, Sub, Visual.F(9f, FontStyle.Regular), new Rectangle(20, 38, Math.Max(40, Width - 40), 20), Visual.Fraco, f);
        }
    }

    // Itens que o bot anotou como raros. O dono diz o que é raro (guardar) e o que não é (vender); vale para os quatro (raros.py).
    public class RarosDialog : Form
    {
        static readonly Color Fundo = Visual.Painel, Campo = Visual.Fundo, Cartao = Visual.Cartao,
            Texto = Visual.Texto, Fraco = Visual.Fraco, Ouro = Visual.Ouro,
            Verde = Visual.Verde, Laranja = Visual.Laranja, Azul = Visual.Azul;

        class Item
        {
            public string nome, valor, detalhe, marca; public bool uso, favorito; public int qtd; public double horas; public Image figura;
        }

        readonly string raiz;
        List<Item> todos = new List<Item>();
        ListaSuave lista;
        Label recado, vazio, contagem;
        BotaoHub chipDecidir, chipFavoritos, chipTodos;
        BotaoHub raro, vender, bolsa, mercado, limpar, favorito, depot;
        ToolTip dicas = new ToolTip();
        Timer animacao;
        int quadro;
        int modo;               // 0 = para decidir, 1 = favoritos (24 h), 2 = todos (24 h)
        bool carregado;

        public RarosDialog(string raiz)
        {
            this.raiz = raiz;
            Text = "Itens raros";
            StartPosition = FormStartPosition.CenterParent;
            FormBorderStyle = FormBorderStyle.Sizable;
            MaximizeBox = true; MinimizeBox = false; ShowInTaskbar = false;
            ClientSize = new Size(760, 760);
            MinimumSize = new Size(660, 600);
            BackColor = Fundo; ForeColor = Texto;
            Font = new Font("Segoe UI", 9f);
            dicas.InitialDelay = 350;

            // corpo (preenche) — vai primeiro para o encaixe (dock) funcionar
            var corpo = new Panel { Dock = DockStyle.Fill, BackColor = Campo, Padding = new Padding(0) };
            lista = new ListaSuave { Dock = DockStyle.Fill, BackColor = Campo, ForeColor = Texto, BorderStyle = BorderStyle.None,
                DrawMode = DrawMode.OwnerDrawFixed, ItemHeight = 68, IntegralHeight = false, SelectionMode = SelectionMode.MultiExtended };
            vazio = new Label { Dock = DockStyle.Fill, BackColor = Campo, ForeColor = Fraco, TextAlign = ContentAlignment.MiddleCenter,
                Font = Visual.F(10.5f, FontStyle.Regular), UseMnemonic = false, Text = "Lendo a lista..." };
            corpo.Controls.Add(lista);
            corpo.Controls.Add(vazio);
            vazio.BringToFront();
            Controls.Add(corpo);

            // barra de ações (embaixo)
            var acoes = new TableLayoutPanel { Dock = DockStyle.Bottom, Height = 230, BackColor = Fundo, Padding = new Padding(16, 6, 16, 8),
                ColumnCount = 3, RowCount = 5 };
            acoes.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 33.33f));
            acoes.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 33.33f));
            acoes.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 33.34f));
            acoes.RowStyles.Add(new RowStyle(SizeType.Absolute, 28));
            for (int linha = 0; linha < 4; linha++) acoes.RowStyles.Add(new RowStyle(SizeType.Absolute, 46));

            var titAcoes = new Label { Text = "O QUE FAZER COM OS ITENS MARCADOS", Dock = DockStyle.Fill, ForeColor = Fraco, Font = Visual.F(8f, FontStyle.Bold),
                TextAlign = ContentAlignment.BottomLeft, UseMnemonic = false };
            contagem = new Label { Text = "nenhum item marcado", Dock = DockStyle.Fill, ForeColor = Ouro, Font = Visual.F(8.5f, FontStyle.Bold),
                TextAlign = ContentAlignment.BottomRight, UseMnemonic = false };
            acoes.Controls.Add(titAcoes, 0, 0); acoes.SetColumnSpan(titAcoes, 2);
            acoes.Controls.Add(contagem, 2, 0);

            raro = Acao("✔", "É raro · guardar no depot", Verde, "Guarda no depot. O bot não vende este item.");
            bolsa = Acao("◈", "Consumível · Bolsa", Ouro, "Fica na Bolsa (poção, runa, munição...). Não vai para o depot.");
            mercado = Acao("⚖", "Vender no mercado", Ouro, "O bot anuncia no mercado/leilão em vez de vender para o NPC.");
            vender = Acao("✖", "Vender na loja (NPC)", Laranja, "Vende para o NPC na próxima ida à cidade. Pede confirmação: não tem volta.");
            limpar = Acao("↺", "Tirar minha marca", Fraco, "Remove a sua marca e o item volta para \"Para decidir\".");
            favorito = Acao("★", "Favoritar / tirar", Ouro, "Favoritos ficam numa lista própria para acompanhar o que caiu.");
            acoes.Controls.Add(raro, 0, 1); acoes.Controls.Add(bolsa, 1, 1); acoes.Controls.Add(mercado, 2, 1);
            acoes.Controls.Add(vender, 0, 2); acoes.Controls.Add(limpar, 1, 2); acoes.Controls.Add(favorito, 2, 2);

            depot = Acao("▣", "Guardar no depot sem avisar (imbuement e afins)", Azul, "Não é raro: vai sempre para o depot e não aparece mais em \"Para decidir\". Materiais de imbuement já vêm assim.");
            acoes.Controls.Add(depot, 0, 3); acoes.SetColumnSpan(depot, 3);

            recado = new Label { Dock = DockStyle.Fill, ForeColor = Ouro, UseMnemonic = false, AutoEllipsis = true, TextAlign = ContentAlignment.MiddleLeft,
                Text = "Lendo a lista...", Font = Visual.F(9f, FontStyle.Regular) };
            var fechar = new BotaoHub { Text = "Fechar", Icone = "✕", Tom = Fraco, Dock = DockStyle.Fill, Margin = new Padding(6, 0, 0, 8) };
            dicas.SetToolTip(fechar, "Fecha a janela (Esc)");
            acoes.Controls.Add(recado, 0, 4); acoes.SetColumnSpan(recado, 2);
            acoes.Controls.Add(fechar, 2, 4);
            Controls.Add(acoes);

            // filtros (agrupados e rotulados)
            var filtros = new Panel { Dock = DockStyle.Top, Height = 54, BackColor = Fundo };
            filtros.Paint += delegate(object s, PaintEventArgs e)
            {
                TextRenderer.DrawText(e.Graphics, "MOSTRAR", Visual.F(8f, FontStyle.Bold), new Rectangle(16, 4, 120, 14), Fraco, TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix);
                TextRenderer.DrawText(e.Graphics, "Ctrl ou Shift marca vários itens", Visual.F(8.25f, FontStyle.Regular),
                    new Rectangle(filtros.Width - 250, 4, 234, 14), Fraco, TextFormatFlags.NoPadding | TextFormatFlags.Right);
            };
            chipDecidir = Chip("Para decidir", Ouro, "Itens que caíram e ainda não têm a sua marca", 16, 0);
            chipFavoritos = Chip("Favoritos", Ouro, "Só os itens favoritos que caíram nas últimas 24 h", 192, 1);
            chipTodos = Chip("Todos (24 h)", Azul, "Tudo que o bot anotou nas últimas 24 h, com ou sem marca", 368, 2);
            filtros.Controls.Add(chipDecidir); filtros.Controls.Add(chipFavoritos); filtros.Controls.Add(chipTodos);
            Controls.Add(filtros);

            var cab = new CabecalhoHub { Icone = "★", Titulo = "Itens raros",
                Sub = "O que os quatro personagens droparam nas últimas 24 h. Diga o que guardar, o que vender e o que acompanhar." };
            Controls.Add(cab);

            lista.DrawItem += Desenhar;
            lista.SelectedIndexChanged += delegate { Ajustar(); };
            favorito.Click += delegate { Favoritar(); };
            raro.Click += delegate { Marcar("raro"); };
            bolsa.Click += delegate { Marcar("bolsa"); };
            mercado.Click += delegate { Marcar("mercado"); };
            vender.Click += delegate { Marcar("vender"); };
            limpar.Click += delegate { Marcar("limpar"); };
            depot.Click += delegate { Marcar("depot"); };
            fechar.Click += delegate { Close(); };
            CancelButton = fechar;
            Load += delegate { recado.Text = "Lendo a lista..."; Carregar(""); };
            animacao = new Timer { Interval = 100 };
            animacao.Tick += delegate
            {
                quadro++;
                for (int idx = lista.TopIndex; idx < lista.Items.Count; idx++)
                {
                    var item = (Item)lista.Items[idx];
                    var d = Figuras.Item(raiz, item.nome);
                    if ((d == null || !d.Animado) && (item.figura == null || item.figura.Width <= item.figura.Height)) continue;
                    var r = lista.GetItemRectangle(idx);
                    if (r.Top >= lista.ClientSize.Height) break;
                    lista.Invalidate(new Rectangle(r.X + 12, r.Y + 9, 50, 50));
                }
            };
            FormClosed += delegate { animacao.Stop(); animacao.Dispose(); };
            Ajustar();
            AtualizarChips();
        }

        BotaoHub Acao(string icone, string texto, Color tom, string dica)
        {
            var b = new BotaoHub { Text = texto, Icone = icone, Tom = tom, Dock = DockStyle.Fill, Margin = new Padding(0, 0, 8, 8) };
            dicas.SetToolTip(b, dica);
            return b;
        }

        BotaoHub Chip(string texto, Color tom, string dica, int x, int destino)
        {
            var b = new BotaoHub { Text = texto, Tom = tom, Location = new Point(x, 20), Size = new Size(168, 30) };
            dicas.SetToolTip(b, dica);
            b.Click += delegate { modo = destino; AtualizarChips(); Filtrar(); };
            return b;
        }

        void AtualizarChips()
        {
            int d = todos.Count(i => i.marca == "" && !i.uso), f = todos.Count(i => i.favorito);
            chipDecidir.Text = "Para decidir  " + d; chipFavoritos.Text = "Favoritos  " + f; chipTodos.Text = "Todos (24 h)  " + todos.Count;
            chipDecidir.Ativo = modo == 0; chipFavoritos.Ativo = modo == 1; chipTodos.Ativo = modo == 2;
            chipDecidir.Icone = "●"; chipFavoritos.Icone = "★"; chipTodos.Icone = "☰";
        }

        void Desenhar(object sender, DrawItemEventArgs e)
        {
            if (e.Index < 0) return;
            var g = e.Graphics;
            var i = (Item)lista.Items[e.Index];
            bool marcada = (e.State & DrawItemState.Selected) != 0;
            using (var pincel = new SolidBrush(marcada ? Visual.CartaoHover : (e.Index % 2 == 0 ? Campo : Visual.Linha2))) g.FillRectangle(pincel, e.Bounds);
            using (var linha = new Pen(Color.FromArgb(28, 37, 56))) g.DrawLine(linha, e.Bounds.X, e.Bounds.Bottom - 1, e.Bounds.Right, e.Bounds.Bottom - 1);
            if (marcada) using (var pincel = new SolidBrush(Ouro)) g.FillRectangle(pincel, e.Bounds.X, e.Bounds.Y, 4, e.Bounds.Height);

            // moldura da figura
            var caixa = new Rectangle(e.Bounds.X + 12, e.Bounds.Y + 9, 50, 50);
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (var caminho = Visual.Redondo(caixa, 6))
            using (var fundo = new SolidBrush(Color.FromArgb(12, 17, 28)))
            using (var borda = new Pen(i.favorito ? Ouro : Visual.Borda)) { g.FillPath(fundo, caminho); g.DrawPath(borda, caminho); }
            g.SmoothingMode = SmoothingMode.Default;
            var animado = Figuras.Item(raiz, i.nome);
            if (animado != null) animado.Desenhar(g, Rectangle.Inflate(caixa, -1, -1));
            else if (i.figura != null)
            {
                g.InterpolationMode = InterpolationMode.NearestNeighbor;
                g.PixelOffsetMode = PixelOffsetMode.Half;
                int lado = Math.Min(i.figura.Width, i.figura.Height);
                int quadros = lado > 0 ? Math.Max(1, i.figura.Width / lado) : 1;
                int xQuadro = (quadro % quadros) * lado;
                g.DrawImage(i.figura, new Rectangle(caixa.X + 1, caixa.Y + 1, 48, 48), new Rectangle(xQuadro, 0, lado, lado), GraphicsUnit.Pixel);
            }

            string situacao = i.marca == "depot" ? "▣ Depot (sem aviso)" : i.marca == "bolsa" ? "◈ Consumível: Bolsa" : i.marca == "mercado" ? "⚖ Vender no mercado" : i.uso ? "◆ Em uso (não vende)"
                : i.marca == "raro" ? "✔ Raro: guardar" : i.marca == "vender" ? "✖ Vender na loja" : "● Decidir";
            Color cor = i.marca == "depot" ? Azul : i.marca == "bolsa" || i.marca == "mercado" ? Ouro : i.uso ? Fraco : i.marca == "raro" ? Verde : i.marca == "vender" ? Laranja : Azul;
            const TextFormatFlags corta = TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding | TextFormatFlags.SingleLine;
            int x = e.Bounds.X + 76, direita = e.Bounds.Right - 14;
            var fSelo = Visual.F("Segoe UI Symbol", 8.5f, FontStyle.Bold);
            int wSelo = Visual.Selo(g, situacao, fSelo, cor, direita, e.Bounds.Y + 11, 22);
            int largura = Math.Max(60, direita - wSelo - 16 - x);
            string textoHoras = "há " + i.horas.ToString("0.#", System.Globalization.CultureInfo.InvariantCulture) + " h";
            Color corHoras = i.horas < 2 ? Verde : i.horas < 12 ? Texto : Fraco;
            TextRenderer.DrawText(g, textoHoras, Visual.F(9f, FontStyle.Bold), new Rectangle(direita - 150, e.Bounds.Y + 40, 150, 18), corHoras, corta | TextFormatFlags.Right);

            // linha 1: ★ nome ×qtd
            int xNome = x;
            if (i.favorito)
            {
                TextRenderer.DrawText(g, "★", Visual.F("Segoe UI Symbol", 10.5f, FontStyle.Regular), new Rectangle(xNome, e.Bounds.Y + 8, 20, 22), Ouro, corta);
                xNome += 20;
            }
            var fNome = Visual.F(10.5f, FontStyle.Bold);
            int wNome = Math.Min(TextRenderer.MeasureText(g, i.nome, fNome, new Size(2000, 30), TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix).Width, Math.Max(40, largura - (xNome - x) - 44));
            TextRenderer.DrawText(g, i.nome, fNome, new Rectangle(xNome, e.Bounds.Y + 9, wNome + 2, 20), Texto, corta);
            TextRenderer.DrawText(g, "×" + i.qtd, Visual.F(9.5f, FontStyle.Bold), new Rectangle(xNome + wNome + 8, e.Bounds.Y + 10, 60, 18), Fraco, corta);

            // linha 2: preço em destaque
            if (i.valor.Length > 0)
            {
                string preco = i.valor + " gp";
                var fPreco = Visual.F(10f, FontStyle.Bold);
                int wPreco = TextRenderer.MeasureText(g, preco, fPreco, new Size(400, 24), TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix).Width;
                TextRenderer.DrawText(g, preco, fPreco, new Rectangle(x, e.Bounds.Y + 29, wPreco + 4, 18), Ouro, corta);
                TextRenderer.DrawText(g, "no leilão", Visual.F(8.25f, FontStyle.Regular), new Rectangle(x + wPreco + 8, e.Bounds.Y + 31, 100, 16), Fraco, corta);
            }
            else
                TextRenderer.DrawText(g, "sem preço no leilão", Visual.F(8.75f, FontStyle.Italic), new Rectangle(x, e.Bounds.Y + 30, largura, 16), Fraco, corta);

            // linha 3: quem pegou e de onde
            TextRenderer.DrawText(g, i.detalhe, Visual.F(8.25f, FontStyle.Regular), new Rectangle(x, e.Bounds.Y + 47, Math.Max(60, largura - 60), 16), Fraco, corta);
        }

        // roda o raros.py sem travar a janela
        Task<Tuple<int, string>> Rodar(string argumentos)
        {
            return Task.Factory.StartNew(() =>
            {
                string python = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Programs\Python\Python313\pythonw.exe");
                if (!File.Exists(python)) python = "pythonw.exe";
                var inicio = new ProcessStartInfo(python, "\"" + Path.Combine(raiz, "raros.py") + "\" " + argumentos);
                inicio.WorkingDirectory = raiz;
                inicio.UseShellExecute = false;
                inicio.CreateNoWindow = true;
                inicio.RedirectStandardOutput = true;
                inicio.StandardOutputEncoding = Encoding.UTF8;
                inicio.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
                using (var p = Process.Start(inicio))
                {
                    string saida = p.StandardOutput.ReadToEnd();
                    p.WaitForExit();
                    return Tuple.Create(p.ExitCode, saida.Trim());
                }
            });
        }

        async void Carregar(string depois)
        {
            var r = await Rodar("lista");
            if (IsDisposed) return;
            object[] dados = null;
            try { dados = new JavaScriptSerializer { MaxJsonLength = int.MaxValue }.DeserializeObject(r.Item2) as object[]; }
            catch (Exception) { }
            if (dados == null)
            {
                recado.Text = "Não consegui ler a lista de itens.";
                vazio.Text = "Não consegui ler a lista de itens.\r\nConfira se o bot já rodou ao menos uma vez e tente abrir de novo.";
                vazio.Visible = true;
                return;
            }
            todos = dados.Cast<Dictionary<string, object>>().Select(d =>
            {
                Image figura = null;
                var s = (string)d["figura"];
                if (s.Length > 0) try { figura = Image.FromStream(new MemoryStream(Convert.FromBase64String(s))); } catch (Exception) { }
                return new Item { nome = (string)d["nome"], valor = (string)d["valor"], marca = (string)d["marca"], uso = (bool)d["uso"],
                    qtd = Convert.ToInt32(d["qtd"]), figura = figura,
                    detalhe = string.Join(", ", ((object[])d["chars"]).Cast<string>()) + "  ·  " + string.Join(", ", ((object[])d["origens"]).Cast<string>()),
                    favorito = (bool)d["favorito"], horas = Convert.ToDouble(d["horas"], System.Globalization.CultureInfo.InvariantCulture) };
            }).ToList();
            carregado = true;
            AtualizarChips();
            Filtrar();
            recado.Text = depois;
            animacao.Start();
        }

        void Filtrar()
        {
            int topo = lista.TopIndex;
            lista.BeginUpdate();
            lista.Items.Clear();
            foreach (var i in todos)
                if (modo == 2 || (modo == 1 ? i.favorito : (i.marca == "" && !i.uso))) lista.Items.Add(i);
            if (lista.Items.Count > 0) lista.TopIndex = Math.Min(Math.Max(0, topo), lista.Items.Count - 1);
            lista.EndUpdate();
            vazio.Visible = carregado && lista.Items.Count == 0;
            lista.Visible = !vazio.Visible;
            if (vazio.Visible)
            {
                recado.Text = modo == 0 ? "Nada para decidir nas últimas 24 h." : modo == 1 ? "Nenhum favorito caiu nas últimas 24 h." : "Nada caiu nas últimas 24 h.";
                vazio.Text = modo == 0 ? "Nada para decidir nas últimas 24 h\r\n\r\nTodo drop raro já tem a sua marca. Veja \"Todos (24 h)\" para revisar."
                    : modo == 1 ? "Nenhum favorito caiu nas últimas 24 h\r\n\r\nMarque ★ nos itens de \"Todos (24 h)\" para acompanhá-los aqui."
                    : "Nenhum item raro nas últimas 24 h\r\n\r\nQuando o bot anotar um drop raro, ele aparece aqui.";
            }
            Ajustar();
        }

        void Ajustar()
        {
            int n = lista.SelectedItems.Count;
            raro.Enabled = vender.Enabled = bolsa.Enabled = mercado.Enabled = limpar.Enabled = favorito.Enabled = depot.Enabled = n > 0;
            contagem.Text = n == 0 ? "selecione um ou mais itens" : n == 1 ? "1 item marcado" : n + " itens marcados";
            contagem.ForeColor = n == 0 ? Fraco : Ouro;
        }

        async void Favoritar()
        {
            var escolhidos = lista.SelectedItems.Cast<Item>().ToList();
            favorito.Enabled = false;
            foreach (var i in escolhidos)
                await Rodar("favoritar \"" + i.nome.Replace("\"", "") + "\" " + (i.favorito ? "nao" : "sim"));
            if (!IsDisposed) Carregar(escolhidos.Count + " item(ns) atualizados nos favoritos.");
        }

        async void Marcar(string marca)
        {
            var escolhidos = lista.SelectedItems.Cast<Item>().ToList();
            if (marca == "vender")
            {
                escolhidos = escolhidos.Where(i => !i.uso || i.marca == "mercado").ToList();
                if (escolhidos.Count == 0) { recado.Text = "São peças em uso ou consumíveis: não vendo na loja."; return; }
                var nomes = string.Join("\n", escolhidos.Take(12).Select(i => "  " + i.nome)) + (escolhidos.Count > 12 ? "\n  e mais " + (escolhidos.Count - 12) : "");
                if (Aviso.Show(this, "O bot vai VENDER NA LOJA (NPC) na próxima ida à cidade, nos quatro personagens (inclusive o que já está na Bolsa):\n\n" + nomes +
                    "\n\nVenda não tem volta. O que já foi para o depot não é tirado de lá. Confirma?",
                    "Hubs Idle", MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
            }
            raro.Enabled = vender.Enabled = bolsa.Enabled = mercado.Enabled = limpar.Enabled = favorito.Enabled = depot.Enabled = false;
            int feitos = 0;
            foreach (var i in escolhidos)
                if ((await Rodar("marcar \"" + i.nome.Replace("\"", "") + "\" " + marca)).Item1 == 0) feitos++;
            if (!IsDisposed) Carregar(feitos + " item(ns) marcados.");
        }
    }
}
