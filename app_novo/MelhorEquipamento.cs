using System; using System.Collections.Generic; using System.Drawing; using System.IO; using System.Linq; using System.Windows.Forms;
namespace HunteraHub
{
    // "Melhor equipamento": o que o bot usa em cada boss e caçada, pelo banco de resistências (melhor.py). Só mostra.
    public class MelhorDialog : Form
    {
        class Linha { public string nome, tipo; public Dictionary<string, object> dados; public override string ToString() { return nome; } }

        readonly string[] Chars;
        static readonly string[] Elementos = { "Físico", "Fogo", "Terra", "Energia", "Gelo", "Sagrado", "Morte" };
        readonly string raiz;
        readonly List<Linha> todas = new List<Linha>();
        ListaSuave lista; TextBox busca; Panel tela; Label recado;
        string atual = "";
        Dictionary<string, object> otimo = new Dictionary<string, object>();       // o que foi lido DESTA party (otimizar.py)
        readonly HashSet<string> jaLidos = new HashSet<string>();
        bool OutraParty { get { return File.Exists(Path.Combine(raiz, "party.json")); } }
        // a arma que o personagem está segurando (equipamentos.json, lido do inventário)
        string ArmaEmUso(string c)
        {
            var eq = Bot.Ler(Path.Combine(raiz, "conhecimento", "equipamentos.json"));
            foreach (var o in Bot.Lista(Bot.Dic(eq, "chars"), c))
            {
                var item = o as Dictionary<string, object>;
                if (item != null && Bot.Lista(item, "slots").OfType<Dictionary<string, object>>().Any(x => Bot.Txt(x, "slot").StartsWith("weapon")))
                    return Bot.Txt(item, "nome");
            }
            return "";
        }
        // as skills da rotação desenhadas agora (para o balão de informações) e o que o jogo diz de cada uma
        readonly List<KeyValuePair<Rectangle, string>> quadros = new List<KeyValuePair<Rectangle, string>>();
        readonly ToolTip balao = new ToolTip { InitialDelay = 100, ReshowDelay = 50, AutoPopDelay = 30000 };
        Dictionary<string, object> infos = new Dictionary<string, object>();
        string noBalao = "";

        void Apontar(object s, MouseEventArgs e)
        {
            string texto = quadros.Where(q => q.Key.Contains(e.Location)).Select(q => q.Value).FirstOrDefault() ?? "";
            if (texto == noBalao) return;
            noBalao = texto;
            if (texto.Length == 0) balao.Hide(tela);
            else balao.Show(texto, tela, e.X + 16, e.Y + 18, 30000);
        }

        void LerOtimo()
        {
            otimo = Bot.Ler(Path.Combine(raiz, "conhecimento", "otimo.json"));
            infos = Bot.Ler(Path.Combine(raiz, "conhecimento", "magias_info.json"));
        }

        void Rodar(string acao)
        {
            var l = lista.SelectedItem as Linha;
            if (l == null) return;
            string nome = l.nome;
            recado.Text = acao == "aplicar" ? "Otimizando " + nome + ": criando o conjunto e vestindo a arma..." : "Lendo o que esta party tem...";
            System.Threading.ThreadPool.QueueUserWorkItem(delegate
            {
                string saida;
                // uma de cada vez: duas juntas brigariam pela mesma tela
                lock (jaLidos) saida = Bot.Python(raiz, "-X utf8 \"" + Path.Combine(raiz, "otimizar.py") + "\" " + acao + " \"" + nome.Replace("\"", "") + "\"", 600000);
                if (!IsDisposed) try { BeginInvoke((Action)delegate
                {
                    LerOtimo(); tela.Invalidate();
                    var recados = Bot.Lista(Bot.Dic(otimo, nome), "recados").Select(x => x.ToString()).ToArray();
                    recado.Text = !string.IsNullOrEmpty(saida) ? "Não deu: " + saida.Trim()
                        : acao != "aplicar" ? "Lido agora do jogo. Otimizar cria o conjunto e veste a arma."
                        : recados.Length > 0 ? string.Join("; ", recados) : "Pronto: conjunto criado e arma vestida. O bot passa a usar em " + nome + ".";
                }); } catch (Exception) { }
            });
        }

        public MelhorDialog(string raiz)
        {
            this.raiz = raiz; Chars = Bot.Time(raiz);
            Text = "Melhor equipamento"; StartPosition = FormStartPosition.CenterParent; MinimizeBox = false; ShowInTaskbar = false;
            ClientSize = new Size(1080, 700); MinimumSize = new Size(900, 560);
            BackColor = Visual.Painel; ForeColor = Visual.Texto; Font = Visual.F(10f, FontStyle.Regular);
            var cab = new CabecalhoHub { Icone = "⚙", Titulo = "Melhor equipamento", Sub = "O que o bot veste e usa em cada boss e caçada. Ele aplica sozinho antes de entrar." };
            var lateral = new Panel { Dock = DockStyle.Left, Width = 290 };
            busca = new TextBox { Dock = DockStyle.Top, BackColor = Visual.Cartao, ForeColor = Visual.Texto, BorderStyle = BorderStyle.FixedSingle, Font = Visual.F(11f, FontStyle.Regular) };
            lista = new ListaSuave { Dock = DockStyle.Fill, BackColor = Visual.Painel, ForeColor = Visual.Texto, BorderStyle = BorderStyle.None, DrawMode = DrawMode.OwnerDrawFixed, ItemHeight = 62, IntegralHeight = false };
            Figuras.Animar(lista);
            lista.DrawItem += DesenharItem;
            lista.SelectedIndexChanged += delegate
            {
                tela.AutoScrollPosition = Point.Empty; tela.Invalidate();
                var l = lista.SelectedItem as Linha;        // outra party: lê sozinho o que ela tem para este lugar
                if (l != null && IsHandleCreated && OutraParty && jaLidos.Add(l.nome)) Rodar("ler");
            };
            busca.TextChanged += delegate { Filtrar(); };
            var rotulo = new Label { Dock = DockStyle.Top, Height = 24, Text = "Procurar boss ou caçada:", ForeColor = Visual.Fraco, Padding = new Padding(4, 4, 0, 0) };
            lateral.Controls.Add(lista); lateral.Controls.Add(busca); lateral.Controls.Add(rotulo);
            tela = new Tela { Dock = DockStyle.Fill, BackColor = Visual.Fundo, AutoScroll = true };
            tela.Paint += Pintar;
            tela.MouseMove += Apontar;
            tela.MouseLeave += delegate { noBalao = ""; balao.Hide(tela); };
            tela.Scroll += delegate { tela.Invalidate(); };
            var baixo = new Panel { Dock = DockStyle.Bottom, Height = 52 };
            recado = new Label { Location = new Point(16, 8), Size = new Size(560, 40), ForeColor = Visual.Fraco, UseMnemonic = false };
            var fechar = new BotaoHub { Text = "Fechar", Size = new Size(110, 34), Anchor = AnchorStyles.Top | AnchorStyles.Right };
            baixo.Width = ClientSize.Width; fechar.Location = new Point(baixo.Width - 126, 9);
            fechar.Click += delegate { Close(); };
            var otimizar = new BotaoHub { Text = "Otimizar", Icone = "✔", Primario = true, Tom = Visual.Verde, Size = new Size(140, 34), Anchor = AnchorStyles.Top | AnchorStyles.Right };
            var reler = new BotaoHub { Text = "Ler de novo", Tom = Visual.Azul, Size = new Size(120, 34), Anchor = AnchorStyles.Top | AnchorStyles.Right };
            otimizar.Location = new Point(baixo.Width - 274, 9); reler.Location = new Point(baixo.Width - 402, 9);
            otimizar.Click += delegate { Rodar("aplicar"); };
            reler.Click += delegate { Rodar("ler"); };
            baixo.Controls.AddRange(new Control[] { recado, reler, otimizar, fechar });
            Controls.Add(tela); Controls.Add(lateral); Controls.Add(baixo); Controls.Add(cab);
            Shown += delegate { Carregar(); };
        }

        class Tela : Panel { public Tela() { DoubleBuffered = true; ResizeRedraw = true; } }

        void Carregar()
        {
            string erro = Bot.Python(raiz, "\"" + Path.Combine(raiz, "melhor.py") + "\"", 30000);
            var d = Bot.Ler(Path.Combine(raiz, "conhecimento", "melhor_painel.json"));
            if (d == null || d.Count == 0) { recado.Text = "Não consegui calcular: " + erro; return; }
            atual = Bot.Txt(d, "atual");
            foreach (Dictionary<string, object> x in Bot.Lista(d, "itens"))
                todas.Add(new Linha { nome = Bot.Txt(x, "nome"), tipo = Bot.Txt(x, "tipo"), dados = x });
            recado.Text = "Armas e magias seguem as fraquezas anotadas. Anéis e colares ainda não entram nesta tela.";
            LerOtimo();
            Filtrar();
            var sel = lista.SelectedItem as Linha;
            if (sel != null && jaLidos.Add(sel.nome)) Rodar("ler");       // sempre que abre, lê de novo
        }

        void Filtrar()
        {
            string t = busca.Text.Trim();
            lista.BeginUpdate(); lista.Items.Clear();
            foreach (var l in todas.Where(l => t.Length == 0 || l.nome.IndexOf(t, StringComparison.OrdinalIgnoreCase) >= 0)
                                   .OrderBy(l => l.nome == atual ? 0 : l.tipo == "boss" ? 1 : 2))
                lista.Items.Add(l);
            lista.EndUpdate();
            if (lista.Items.Count > 0) lista.SelectedIndex = 0;
            tela.Invalidate();
        }

        void DesenharItem(object s, DrawItemEventArgs e)
        {
            if (e.Index < 0) return;
            var l = (Linha)lista.Items[e.Index];
            bool sel = (e.State & DrawItemState.Selected) != 0;
            // desenhada numa imagem e copiada de uma vez: não pisca
            using (var imagem = new Bitmap(Math.Max(1, e.Bounds.Width), Math.Max(1, e.Bounds.Height)))
            using (var g = Graphics.FromImage(imagem))
            {
                g.Clear(sel ? Visual.Cartao : Visual.Painel);
                var caixa = new Rectangle(8, 6, 50, 50);
                using (var f = new SolidBrush(Color.FromArgb(12, 17, 28))) g.FillRectangle(f, caixa);
                var d = Figuras.De(Bot.Txt(l.dados, "figura"));
                if (d != null) d.Desenhar(g, Rectangle.Inflate(caixa, -3, -3));
                int x = caixa.Right + 10, w = e.Bounds.Width - x - 6;
                Escrever(g, l.nome, 10.5f, FontStyle.Bold, Visual.Texto, new Rectangle(x, 11, w, 22));
                string sub = l.nome == atual ? "caçada atual" : l.tipo;
                Escrever(g, sub, 9.5f, FontStyle.Regular, l.nome == atual ? Visual.Verde : Visual.Fraco, new Rectangle(x, 33, w, 20));
                e.Graphics.DrawImageUnscaled(imagem, e.Bounds.Location);
            }
        }

        static void Escrever(Graphics g, string texto, float tamanho, FontStyle estilo, Color cor, Rectangle r)
        {
            TextRenderer.DrawText(g, texto, Visual.F(tamanho, estilo), r, cor, TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
        }

        void Pintar(object s, PaintEventArgs e)
        {
            var l = lista.SelectedItem as Linha;
            if (l == null) return;
            var g = e.Graphics;
            // TextRenderer ignora transformações do Graphics: a rolagem é somada à mão
            int dy = tela.AutoScrollPosition.Y, x = 18, y = 14 + dy, w = tela.ClientSize.Width - 36;
            Escrever(g, l.nome, 15f, FontStyle.Bold, Visual.Ouro, new Rectangle(x, y, w, 32)); y += 40;

            var res = Bot.Dic(l.dados, "res");
            Escrever(g, "Quanto de dano " + (l.tipo == "boss" ? "o boss" : "os bichos") + " recebem (acima de 100% é fraqueza)", 10f, FontStyle.Regular, Visual.Fraco, new Rectangle(x, y, w, 22)); y += 26;
            int cx = x;
            foreach (string el in Elementos)
            {
                int v = Convert.ToInt32(res[el]);
                if (cx + 92 > x + w) { cx = x; y += 54; }
                var r = new Rectangle(cx, y, 86, 48);
                using (var f = new SolidBrush(Visual.Cartao)) g.FillRectangle(f, r);
                Escrever(g, el, 9.5f, FontStyle.Regular, Visual.Fraco, new Rectangle(r.X + 6, r.Y + 4, 78, 20));
                Escrever(g, v + "%", 11f, FontStyle.Bold, v > 100 ? Visual.Verde : v < 90 ? Visual.Laranja : Visual.Texto, new Rectangle(r.X + 6, r.Y + 24, 78, 22));
                cx += 92;
            }
            y += 66;

            quadros.Clear();
            var chars = Bot.Dic(l.dados, "chars");
            foreach (string c in Chars)
            {
                var lido = Bot.Dic(Bot.Dic(Bot.Dic(otimo, l.nome), "chars"), c);
                // o banco de armas é o da party principal: outra party só mostra o que foi lido dela
                var d = lido.Count > 0 ? lido : OutraParty ? new Dictionary<string, object>() : Bot.Dic(chars, c);
                string arma = Bot.Txt(d, "arma"), conjunto = Bot.Txt(d, "conjunto");
                if (arma.Length == 0) arma = ArmaEmUso(c);
                var magias = Bot.Lista(d, "magias").Concat(Bot.Lista(d, "tambem")).Select(m => m.ToString()).ToArray();
                const int largura = 196, altura = 40;
                int colunas = Math.Max(1, (w - 92) / largura);
                int linhas = magias.Length == 0 ? 1 : (magias.Length + colunas - 1) / colunas;
                var caixa = new Rectangle(x, y, w, 96 + linhas * (altura + 6));
                using (var f = new SolidBrush(Visual.Painel)) g.FillRectangle(f, caixa);
                var icone = arma.Length > 0 ? Figuras.Item(raiz, arma) : null;
                if (icone != null) icone.Desenhar(g, new Rectangle(x + 12, y + 22, 56, 56));
                Escrever(g, c, 12f, FontStyle.Bold, Visual.Ouro, new Rectangle(x + 82, y + 8, 60, 24));
                Escrever(g, arma.Length > 0 ? "Arma: " + arma : "Arma: ainda não lida", 11f, FontStyle.Bold, Visual.Texto, new Rectangle(x + 140, y + 9, w - 150, 24));
                Escrever(g, "Conjunto: " + conjunto, 10.5f, FontStyle.Regular, Visual.Texto, new Rectangle(x + 82, y + 36, w - 92, 22));
                Escrever(g, magias.Length > 0 ? "Melhor rotação (passe o mouse para ver cada uma)" : "Rotação: lendo do jogo...", 9.5f, FontStyle.Regular, Visual.Fraco, new Rectangle(x + 82, y + 62, w - 92, 20));
                for (int n = 0; n < magias.Length; n++)
                {
                    var r = new Rectangle(x + 82 + n % colunas * largura, y + 86 + n / colunas * (altura + 6), largura - 6, altura);
                    using (var f = new SolidBrush(Visual.Cartao)) g.FillRectangle(f, r);
                    var info = Bot.Dic(Bot.Dic(infos, c), magias[n]);
                    var figura = Figuras.De(Path.Combine(raiz, "conhecimento", "magias_jogo", Bot.Txt(info, "icone")));
                    var quadro = new Rectangle(r.X + 4, r.Y + 4, 32, 32);
                    if (figura == null) figura = Figuras.Item(raiz, magias[n]);       // runa: a figura é a do item
                    if (figura != null) figura.Desenhar(g, quadro);
                    TextRenderer.DrawText(g, (n + 1) + ". " + magias[n], Visual.F(9.5f, FontStyle.Regular), new Rectangle(r.X + 42, r.Y + 2, r.Width - 44, r.Height - 4),
                        Visual.Texto, TextFormatFlags.VerticalCenter | TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix);
                    string texto = Bot.Txt(info, "texto");
                    quadros.Add(new KeyValuePair<Rectangle, string>(r, texto.Length > 0 ? texto : magias[n]));
                }
                y += caixa.Height + 8;
            }
            var alto = new Size(0, y - dy + 10);
            if (tela.AutoScrollMinSize != alto) tela.AutoScrollMinSize = alto;
        }
    }
}
