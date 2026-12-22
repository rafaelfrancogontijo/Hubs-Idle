using System; using System.Collections.Generic; using System.Drawing; using System.IO; using System.Linq; using System.Windows.Forms;
namespace HunteraHub
{
    // Itens e conjunto escolhidos à mão para uma caçada (manual.py lê o jogo; o bot obedece manual.json).
    public class ManualDialog : Form
    {
        class Item { public string nome, categoria, texto; public bool vestido; }
        readonly string[] Chars;
        static readonly string[] Categorias = { "Arma", "Escudo ou livro", "Elmo", "Armadura", "Calça", "Bota", "Colar", "Anel" };
        const string Automatico = "(o bot escolhe)";

        readonly string raiz, local, arqEscolha, arqPainel;
        readonly bool boss;                 // no boss só os itens: os conjuntos dele o bot troca durante a luta
        readonly Dictionary<string, List<Item>> itens = new Dictionary<string, List<Item>>();
        readonly Dictionary<string, List<string>> conjuntos = new Dictionary<string, List<string>>();
        readonly Dictionary<string, Dictionary<string, string>> marcados = new Dictionary<string, Dictionary<string, string>>();   // char -> categoria -> item
        readonly Dictionary<string, string> conjunto = new Dictionary<string, string>(), avisos = new Dictionary<string, string>();
        readonly BotaoHub[] abas = new BotaoHub[4];
        FlowLayoutPanel grade; ComboBox caixa; Label resumo, recado; ToolTip dica = new ToolTip { AutoPopDelay = 30000, InitialDelay = 150 };
        string atual = "EK"; bool carregando;

        /// <summary>Personagem cuja tela o Hub deve mostrar depois de fechar (Criar novo conjunto).</summary>
        public string AbrirChar;

        public ManualDialog(string raiz, string local, bool boss = false)
        {
            this.raiz = raiz; Chars = Bot.Time(raiz); this.local = local; this.boss = boss;
            arqEscolha = Path.Combine(raiz, "conhecimento", "manual.json");
            arqPainel = Path.Combine(raiz, "conhecimento", "manual_painel.json");
            Text = "Itens e skills à mão"; StartPosition = FormStartPosition.CenterParent; MinimizeBox = false; ShowInTaskbar = false;
            ClientSize = new Size(1000, 720); MinimumSize = new Size(860, 560);
            BackColor = Visual.Painel; ForeColor = Visual.Texto; Font = Visual.F(10f, FontStyle.Regular);
            var cab = new CabecalhoHub { Icone = "⚙", Titulo = local, Sub = boss ? "Itens de cada um neste boss. O bot veste antes da luta e devolve o que estava depois." : "Escolha o que cada um usa nesta caçada. O que você não marcar, o bot escolhe." };

            var topo = new Panel { Dock = DockStyle.Top, Height = 128 };
            for (int i = 0; i < Chars.Length; i++)
            {
                string c = Chars[i];
                abas[i] = new BotaoHub { Text = c, Tom = Visual.Ouro, Location = new Point(16 + i * 96, 10), Size = new Size(90, 32) };
                abas[i].Click += delegate { atual = c; Mostrar(); };
                topo.Controls.Add(abas[i]);
            }
            var rot = new Label { Text = "Conjunto de magias:", Location = new Point(16, 58), AutoSize = true, ForeColor = Visual.Fraco };
            caixa = new ComboBox { Location = new Point(160, 54), Size = new Size(300, 28), DropDownStyle = ComboBoxStyle.DropDownList,
                BackColor = Visual.Cartao, ForeColor = Visual.Texto, FlatStyle = FlatStyle.Flat };
            caixa.SelectedIndexChanged += delegate
            {
                if (carregando) return;
                if (caixa.SelectedIndex <= 0) conjunto.Remove(atual); else conjunto[atual] = (string)caixa.SelectedItem;
                Resumir();
            };
            var novo = new BotaoHub { Text = "Criar novo conjunto", Icone = "✚", Tom = Visual.Azul, Location = new Point(474, 52), Size = new Size(200, 32) };
            novo.Click += delegate { CriarNovo(); };
            resumo = new Label { Location = new Point(16, 94), Size = new Size(960, 30), ForeColor = Visual.Verde, UseMnemonic = false, AutoEllipsis = true, Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right };
            topo.Width = ClientSize.Width;
            topo.Controls.AddRange(new Control[] { rot, caixa, novo, resumo });
            if (boss) { rot.Visible = caixa.Visible = novo.Visible = false; resumo.Top = 54; topo.Height = 90; }

            grade = new FlowLayoutPanel { Dock = DockStyle.Fill, AutoScroll = true, BackColor = Visual.Fundo, Padding = new Padding(10) };
            var baixo = new Panel { Dock = DockStyle.Bottom, Height = 56 };
            recado = new Label { Location = new Point(16, 10), Size = new Size(420, 40), ForeColor = Visual.Fraco, UseMnemonic = false };
            baixo.Width = ClientSize.Width;
            var limpar = new BotaoHub { Text = "Deixar no automático", Size = new Size(190, 36), Location = new Point(baixo.Width - 456, 10), Anchor = AnchorStyles.Top | AnchorStyles.Right };
            var salvar = new BotaoHub { Text = "Salvar", Icone = "✔", Primario = true, Tom = Visual.Verde, Size = new Size(120, 36), Location = new Point(baixo.Width - 256, 10), Anchor = AnchorStyles.Top | AnchorStyles.Right };
            var fechar = new BotaoHub { Text = "Fechar", Size = new Size(110, 36), Location = new Point(baixo.Width - 126, 10), Anchor = AnchorStyles.Top | AnchorStyles.Right };
            limpar.Click += delegate { marcados.Remove(atual); conjunto.Remove(atual); Mostrar(); };
            salvar.Click += delegate { Salvar(); };
            fechar.Click += delegate { Close(); };
            baixo.Controls.AddRange(new Control[] { recado, limpar, salvar, fechar });
            Controls.Add(grade); Controls.Add(topo); Controls.Add(baixo); Controls.Add(cab);
            Shown += delegate { Carregar(); };
        }

        void Carregar()
        {
            recado.Text = "Lendo a Bolsa de cada um..."; recado.Refresh(); Cursor = Cursors.WaitCursor;
            Bot.Python(raiz, "\"" + Path.Combine(raiz, "manual.py") + "\" painel", 90000);
            Cursor = Cursors.Default;
            var painel = Bot.Ler(arqPainel);
            var chars = Bot.Dic(painel, "chars");
            var salvo = Bot.Dic(Bot.Ler(arqEscolha), local);
            foreach (string c in Chars)
            {
                var d = Bot.Dic(chars, c);
                itens[c] = Bot.Lista(d, "itens").Cast<Dictionary<string, object>>().Select(x => new Item {
                    nome = Bot.Txt(x, "nome"), categoria = Bot.Txt(x, "categoria"), texto = Bot.Txt(x, "texto"), vestido = x.ContainsKey("vestido") && (bool)x["vestido"] }).ToList();
                conjuntos[c] = Bot.Lista(d, "conjuntos").Select(x => x.ToString()).ToList();
                avisos[c] = Bot.Txt(d, "aviso");
                var s = Bot.Dic(salvo, c);
                foreach (object n in Bot.Lista(s, "itens"))
                {
                    var item = itens[c].FirstOrDefault(x => string.Equals(x.nome, n.ToString(), StringComparison.OrdinalIgnoreCase));
                    Marcas(c)[item != null ? item.categoria : "?" + n] = n.ToString();      // fora da leitura: não se perde
                }
                if (Bot.Txt(s, "conjunto").Length > 0) conjunto[c] = Bot.Txt(s, "conjunto");
            }
            string aviso = Bot.Txt(painel, "aviso"), quando = Bot.Txt(painel, "gerado");
            recado.Text = aviso.Length > 0 ? aviso : quando.Length > 0 ? "Lido em " + quando + ". Vale quando o bot entrar " + (boss ? "neste boss." : "na caçada.") : "Não consegui ler a Bolsa.";
            Mostrar();
        }

        Dictionary<string, string> Marcas(string c)
        {
            if (!marcados.ContainsKey(c)) marcados[c] = new Dictionary<string, string>();
            return marcados[c];
        }

        void Mostrar()
        {
            carregando = true;
            for (int i = 0; i < Chars.Length; i++) { abas[i].Ativo = Chars[i] == atual; abas[i].Invalidate(); }
            caixa.Items.Clear(); caixa.Items.Add(Automatico);
            foreach (var n in conjuntos.ContainsKey(atual) ? conjuntos[atual] : new List<string>()) caixa.Items.Add(n);
            string salvo;
            if (conjunto.TryGetValue(atual, out salvo)) { if (!caixa.Items.Contains(salvo)) caixa.Items.Add(salvo); caixa.SelectedItem = salvo; }
            else caixa.SelectedIndex = 0;
            carregando = false;

            grade.SuspendLayout();
            foreach (Control velho in grade.Controls.Cast<Control>().ToArray()) velho.Dispose();
            grade.Controls.Clear();
            var meus = itens.ContainsKey(atual) ? itens[atual] : new List<Item>();
            foreach (var categoria in Categorias)
            {
                var desta = meus.Where(x => x.categoria == categoria).OrderByDescending(x => x.vestido).ThenBy(x => x.nome).ToList();
                if (desta.Count == 0) continue;
                var titulo = new Label { Text = categoria.ToUpper(), Width = Math.Max(600, grade.ClientSize.Width - 40), Height = 24, ForeColor = Visual.Fraco, Font = Visual.F(9.5f, FontStyle.Bold), TextAlign = ContentAlignment.BottomLeft };
                grade.Controls.Add(titulo); grade.SetFlowBreak(titulo, true);
                Control ultimo = null;
                foreach (var item in desta) grade.Controls.Add(ultimo = Quadro(item));
                grade.SetFlowBreak(ultimo, true);
            }
            if (meus.Count == 0) grade.Controls.Add(new Label { Text = "Nenhum item lido para " + atual + ".", AutoSize = true, ForeColor = Visual.Fraco });
            grade.ResumeLayout();
            Resumir();
        }

        Control Quadro(Item item)
        {
            var q = new Quadrinho { Size = new Size(118, 112), Margin = new Padding(4), Cursor = Cursors.Hand };
            q.Paint += delegate(object s, PaintEventArgs e)
            {
                string marcado; bool sim = Marcas(atual).TryGetValue(item.categoria, out marcado) && marcado == item.nome;
                var g = e.Graphics; var r = new Rectangle(0, 0, q.Width - 1, q.Height - 1);
                using (var f = new SolidBrush(sim ? Color.FromArgb(34, 58, 48) : Visual.Cartao)) g.FillRectangle(f, r);
                using (var l = new Pen(sim ? Visual.Verde : item.vestido ? Visual.Ouro : Visual.Borda, sim ? 2 : 1)) g.DrawRectangle(l, r);
                var figura = Figuras.Item(raiz, item.nome);
                if (figura != null) figura.Desenhar(g, new Rectangle(35, 6, 48, 48));
                TextRenderer.DrawText(g, item.nome, Visual.F(8.5f, FontStyle.Regular), new Rectangle(3, 56, q.Width - 6, 36), Visual.Texto,
                    TextFormatFlags.HorizontalCenter | TextFormatFlags.WordBreak | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
                string marca = sim ? "✔ vai usar" : item.vestido ? "vestido agora" : "na Bolsa";
                TextRenderer.DrawText(g, marca, Visual.F(8f, FontStyle.Bold), new Rectangle(3, 93, q.Width - 6, 16),
                    sim ? Visual.Verde : item.vestido ? Visual.Ouro : Visual.Fraco, TextFormatFlags.HorizontalCenter | TextFormatFlags.NoPrefix);
            };
            q.Click += delegate
            {
                var m = Marcas(atual); string marcado;
                if (m.TryGetValue(item.categoria, out marcado) && marcado == item.nome) m.Remove(item.categoria); else m[item.categoria] = item.nome;
                grade.Invalidate(true); Resumir();
            };
            dica.SetToolTip(q, item.nome + (item.texto.Length > 0 ? "\n" + item.texto : ""));
            return q;
        }

        class Quadrinho : Panel { public Quadrinho() { DoubleBuffered = true; } }

        void Resumir()
        {
            var m = Marcas(atual);
            string escolhidos = m.Count == 0 ? "itens: o bot escolhe" : "itens à mão: " + string.Join(", ", m.Values.ToArray());
            string c; string magias = boss ? "" : conjunto.TryGetValue(atual, out c) ? "  ·  conjunto: " + c : "  ·  conjunto: o bot escolhe";
            string aviso = avisos.ContainsKey(atual) && avisos[atual].Length > 0 ? "  (" + avisos[atual] + ")" : "";
            resumo.Text = atual + "  ·  " + escolhidos + magias + aviso;
        }

        bool Salvar()
        {
            try
            {
                var tudo = Bot.Ler(arqEscolha);
                var deste = new Dictionary<string, object>();
                foreach (string c in Chars)
                {
                    var d = new Dictionary<string, object>();
                    if (Marcas(c).Count > 0) d["itens"] = Marcas(c).Values.ToArray();
                    if (conjunto.ContainsKey(c)) d["conjunto"] = conjunto[c];
                    if (d.Count > 0) deste[c] = d;
                }
                if (deste.Count > 0) tudo[local] = deste; else tudo.Remove(local);
                Bot.Gravar(arqEscolha, tudo);
                recado.Text = "Salvo. Vale na próxima vez que o bot entrar " + (boss ? "neste boss." : "nesta caçada.");
                return true;
            }
            catch (Exception ex) { Aviso.Show(this, "Não salvei: " + ex.Message, "Itens e skills"); return false; }
        }

        void CriarNovo()
        {
            if (Aviso.Show(this, "Vou salvar o que você marcou e abrir o editor de conjuntos do jogo na tela do " + atual + ".\n\n" +
                "Monte e salve o conjunto lá; depois volte aqui para escolhê-lo.\nNão faça isso no meio de um boss.", "Criar novo conjunto",
                MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
            if (!Salvar()) return;
            if (File.Exists(Path.Combine(raiz, "conhecimento", "ocupado.flag")))
            {
                Aviso.Show(this, "O bot está num boss: não abro o editor agora. Tente depois da luta.", "Criar novo conjunto");
                return;
            }
            Bot.Python(raiz, "\"" + Path.Combine(raiz, "manual.py") + "\" builder " + atual, 30000);
            AbrirChar = atual;
            Close();
        }
    }
}
