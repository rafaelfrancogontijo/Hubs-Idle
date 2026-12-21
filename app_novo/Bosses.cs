using System; using System.Collections.Generic; using System.Diagnostics; using System.Drawing;
using System.IO; using System.Linq; using System.Text; using System.Windows.Forms;
using System.Web.Script.Serialization;
namespace HunteraHub
{
    // Janela "Bosses": escolhe quais bosses o bot faz e mostra o que ele sabe de cada um (fraquezas calculadas, monstros do caminho,
    // drops já vistos e preço). A escolha vai para conhecimento/bosses_escolha.json (o bot lê a cada rodada de bosses).
    public class BossesDialog : Form
    {
        class Boss
        {
            public string nome, melhor, pior, quando; public bool ir, novo, semMonstro, medido, semFraqueza, perigoso, morreu;
            public List<string> monstros = new List<string>();
            public Dictionary<string, int> res = new Dictionary<string, int>();
            public List<string[]> drops = new List<string[]>();
        }
        static readonly string[] Elementos = { "Físico", "Fogo", "Terra", "Energia", "Gelo", "Sagrado", "Morte" };
        readonly string raiz, arqEscolha, arqPainel;
        readonly List<Boss> bosses = new List<Boss>();
        ListView lista, listaDrops;
        Panel barras;
        Label titulo, resumo, monstrosRotulo, rodape;
        CheckBox neutro, ir;
        TextBox novoNome;
        Boss atual;
        bool carregando;

        public BossesDialog(string raiz)
        {
            this.raiz = raiz;
            arqEscolha = Path.Combine(raiz, "conhecimento", "bosses_escolha.json");
            arqPainel = Path.Combine(raiz, "conhecimento", "bosses_painel.json");
            Text = "Bosses";
            StartPosition = FormStartPosition.CenterParent;
            FormBorderStyle = FormBorderStyle.Sizable; MaximizeBox = true; MinimizeBox = false; ShowInTaskbar = false;
            ClientSize = new Size(1080, 700); MinimumSize = new Size(940, 600);
            BackColor = Visual.Painel; ForeColor = Visual.Texto; Font = new Font("Segoe UI", 9f);

            var cab = new CabecalhoHub { Dock = DockStyle.Top, Height = 64, Icone = "⚔", Titulo = "Bosses", Sub = "Marque os que o bot deve fazer. Ao lado: o que ele calculou e o que já dropou." };
            var esquerda = new Panel { Dock = DockStyle.Left, Width = 360, BackColor = Visual.Painel, Padding = new Padding(16, 8, 8, 8) };
            lista = new ListView { Dock = DockStyle.Fill, View = View.Details, CheckBoxes = true, FullRowSelect = true, HideSelection = false,
                BackColor = Visual.Fundo, ForeColor = Visual.Texto, BorderStyle = BorderStyle.None, HeaderStyle = ColumnHeaderStyle.Nonclickable };
            lista.Columns.Add("Boss", 210); lista.Columns.Add("Situação", 110);
            lista.ItemChecked += delegate (object o, ItemCheckedEventArgs e) { if (!carregando) { var b = e.Item.Tag as Boss; if (b != null) { b.ir = e.Item.Checked; if (b == atual) ir.Checked = b.ir; } } };
            lista.SelectedIndexChanged += delegate { if (lista.SelectedItems.Count > 0) Mostrar(lista.SelectedItems[0].Tag as Boss); };
            var baixoEsq = new Panel { Dock = DockStyle.Bottom, Height = 112, BackColor = Visual.Painel };
            var todos = new BotaoHub { Text = "Marcar todos", Location = new Point(0, 6), Size = new Size(160, 30), Tom = Visual.Azul };
            var nenhum = new BotaoHub { Text = "Desmarcar todos", Location = new Point(168, 6), Size = new Size(160, 30), Tom = Visual.Azul };
            todos.Click += delegate { Marcar(true); }; nenhum.Click += delegate { Marcar(false); };
            var novoRot = new Label { Text = "Boss novo liberado (nome igual ao do jogo):", Location = new Point(0, 44), Size = new Size(330, 18), ForeColor = Visual.Fraco, UseMnemonic = false };
            novoNome = new TextBox { Location = new Point(0, 66), Size = new Size(212, 24), BackColor = Visual.Fundo, ForeColor = Visual.Texto, BorderStyle = BorderStyle.FixedSingle };
            var adicionar = new BotaoHub { Text = "Adicionar", Location = new Point(220, 62), Size = new Size(108, 30), Tom = Visual.Verde };
            adicionar.Click += delegate { Adicionar(); };
            baixoEsq.Controls.AddRange(new Control[] { todos, nenhum, novoRot, novoNome, adicionar });
            esquerda.Controls.Add(lista); esquerda.Controls.Add(baixoEsq);

            var direita = new Panel { Dock = DockStyle.Fill, BackColor = Visual.Painel, Padding = new Padding(12, 8, 16, 8) };
            titulo = new Label { Dock = DockStyle.Top, Height = 30, Font = Visual.F(14f, FontStyle.Bold), ForeColor = Visual.Ouro, UseMnemonic = false };
            ir = new CheckBox { Dock = DockStyle.Top, Height = 26, Text = "O bot faz este boss", ForeColor = Visual.Texto };
            ir.CheckedChanged += delegate { if (atual != null && !carregando) { atual.ir = ir.Checked; Sincronizar(atual); } };
            neutro = new CheckBox { Dock = DockStyle.Top, Height = 26, Text = "Entrar mesmo sem monstro anotado (plano neutro, os dois elementos)", ForeColor = Visual.Texto };
            neutro.CheckedChanged += delegate { if (atual != null && !carregando) atual.semFraqueza = neutro.Checked; };
            resumo = new Label { Dock = DockStyle.Top, Height = 44, ForeColor = Visual.Fraco, UseMnemonic = false };
            barras = new Panel { Dock = DockStyle.Top, Height = 176, BackColor = Visual.Painel };
            barras.Paint += PintarBarras;
            monstrosRotulo = new Label { Dock = DockStyle.Top, Height = 40, ForeColor = Visual.Texto, UseMnemonic = false };
            var dropsTit = new Label { Dock = DockStyle.Top, Height = 24, Text = "DROPS JÁ VISTOS  ·  preço do leilão", ForeColor = Visual.Fraco, Font = Visual.F(8f, FontStyle.Bold), TextAlign = ContentAlignment.BottomLeft };
            listaDrops = new ListView { Dock = DockStyle.Fill, View = View.Details, FullRowSelect = true, BackColor = Visual.Fundo, ForeColor = Visual.Texto,
                BorderStyle = BorderStyle.None, HeaderStyle = ColumnHeaderStyle.Nonclickable };
            listaDrops.Columns.Add("Item", 250); listaDrops.Columns.Add("Qtd", 50); listaDrops.Columns.Add("Preço", 110); listaDrops.Columns.Add("Destino", 150); listaDrops.Columns.Add("Último", 90);
            var baixoDir = new Panel { Dock = DockStyle.Bottom, Height = 52, BackColor = Visual.Painel };
            rodape = new Label { Location = new Point(0, 4), Size = new Size(560, 40), ForeColor = Visual.Fraco, UseMnemonic = false };
            var salvar = new BotaoHub { Text = "Salvar", Icone = "✔", Primario = true, Tom = Visual.Verde, Size = new Size(130, 36), Anchor = AnchorStyles.Right | AnchorStyles.Top };
            var fechar = new BotaoHub { Text = "Fechar", Size = new Size(110, 36), Anchor = AnchorStyles.Right | AnchorStyles.Top };
            baixoDir.Resize += delegate { salvar.Location = new Point(baixoDir.Width - 260, 8); fechar.Location = new Point(baixoDir.Width - 120, 8); rodape.Width = Math.Max(200, baixoDir.Width - 280); };
            salvar.Location = new Point(300, 8); fechar.Location = new Point(440, 8);
            salvar.Click += delegate { Salvar(); }; fechar.Click += delegate { Close(); };
            baixoDir.Controls.AddRange(new Control[] { rodape, salvar, fechar });
            direita.Controls.Add(listaDrops); direita.Controls.Add(dropsTit); direita.Controls.Add(monstrosRotulo);
            direita.Controls.Add(barras); direita.Controls.Add(resumo); direita.Controls.Add(neutro); direita.Controls.Add(ir); direita.Controls.Add(titulo);
            direita.Controls.Add(baixoDir);
            Controls.Add(direita); Controls.Add(esquerda); Controls.Add(cab);
            Shown += delegate { Carregar(); };
        }

        void Atualizar()
        {
            try
            {
                string python = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Programs\Python\Python313\python.exe");
                if (!File.Exists(python)) python = "python.exe";
                var p = new ProcessStartInfo(python, "\"" + Path.Combine(raiz, "bosses_painel.py") + "\"");
                p.WorkingDirectory = raiz; p.UseShellExecute = false; p.CreateNoWindow = true;
                using (var proc = Process.Start(p)) { if (proc != null) proc.WaitForExit(10000); }
            }
            catch (Exception) { }
        }

        static string Texto(object o) { return o == null ? "" : o.ToString(); }

        void Carregar()
        {
            carregando = true;
            Atualizar();
            bosses.Clear(); lista.Items.Clear();
            string gerado = "";
            try
            {
                var js = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
                var raizJson = js.DeserializeObject(File.ReadAllText(arqPainel, Encoding.UTF8)) as Dictionary<string, object>;
                gerado = Texto(raizJson["gerado"]);
                foreach (object o in (object[])raizJson["bosses"])
                {
                    var d = (Dictionary<string, object>)o;
                    var b = new Boss { nome = Texto(d["nome"]), ir = (bool)d["ir"], novo = (bool)d["novo"], semMonstro = !(bool)d["tem_monstro"], medido = (bool)d["medido"],
                        melhor = Texto(d["melhor"]), pior = Texto(d["pior"]), semFraqueza = (bool)d["sem_fraqueza"], perigoso = (bool)d["perigoso"], morreu = (bool)d["morreu_hoje"] };
                    foreach (object m in (object[])d["monstros"]) b.monstros.Add(Texto(m));
                    foreach (var kv in (Dictionary<string, object>)d["res"]) if (kv.Value != null) b.res[kv.Key] = Convert.ToInt32(kv.Value);
                    foreach (object x in (object[])d["drops"])
                    {
                        var e = (Dictionary<string, object>)x;
                        b.drops.Add(new[] { Texto(e["item"]), Texto(e["qtd"]), e["preco"] == null ? "?" : Convert.ToInt64(e["preco"]).ToString("N0").Replace(",", "."), Texto(e["destino"]), Texto(e["quando"]) });
                    }
                    bosses.Add(b);
                }
            }
            catch (Exception ex) { rodape.Text = "Não consegui ler os bosses: " + ex.Message; }
            foreach (var b in bosses) Adicionar(b);
            carregando = false;
            rodape.Text = "Dados de " + gerado + ". O bot lê a escolha a cada rodada de bosses; boss sem monstro anotado só entra com o quadrinho de plano neutro.";
            if (lista.Items.Count > 0) lista.Items[0].Selected = true;
        }

        string Situacao(Boss b)
        {
            if (b.morreu) return "morreu hoje";
            if (b.novo) return "novo";
            if (b.semMonstro && !b.semFraqueza) return "sem fraqueza";
            if (b.perigoso) return "perigoso";
            return b.medido ? "medido" : "calculado";
        }

        void Adicionar(Boss b)
        {
            var it = new ListViewItem(b.nome) { Tag = b, Checked = b.ir };
            it.SubItems.Add(Situacao(b));
            if (!b.ir) it.ForeColor = Visual.Fraco;
            lista.Items.Add(it);
        }

        void Sincronizar(Boss b)
        {
            foreach (ListViewItem it in lista.Items)
                if (it.Tag == b) { carregando = true; it.Checked = b.ir; it.ForeColor = b.ir ? Visual.Texto : Visual.Fraco; it.SubItems[1].Text = Situacao(b); carregando = false; }
        }

        void Marcar(bool v) { foreach (var b in bosses) { b.ir = v; Sincronizar(b); } if (atual != null) { carregando = true; ir.Checked = v; carregando = false; } }

        void Adicionar()
        {
            string nome = (novoNome.Text ?? "").Trim();
            if (nome.Length < 3) return;
            if (bosses.Any(x => string.Equals(x.nome, nome, StringComparison.OrdinalIgnoreCase))) { MessageBox.Show(this, "Esse boss já está na lista.", "Bosses"); return; }
            var b = new Boss { nome = nome, ir = true, novo = true, semMonstro = true, semFraqueza = true };
            bosses.Add(b); carregando = true; Adicionar(b); carregando = false;
            novoNome.Text = ""; lista.Items[lista.Items.Count - 1].Selected = true;
            rodape.Text = "Boss novo: sem monstro anotado, entra com plano neutro. Clique em Salvar. Depois que o bot lutar, ele aprende a fraqueza.";
        }

        void Mostrar(Boss b)
        {
            if (b == null) return;
            atual = b; carregando = true;
            titulo.Text = b.nome; ir.Checked = b.ir; neutro.Checked = b.semFraqueza;
            string t = b.novo ? "Boss novo: o bot ainda não conhece os monstros dele." :
                b.semMonstro ? "Sem monstro anotado: o jogo não mostra a resistência do boss, então não há fraqueza calculada." :
                "Melhor elemento: " + b.melhor + "   ·   pior: " + b.pior + (b.medido ? "   (medido em combate)" : "   (média dos monstros do caminho)");
            if (b.perigoso) t += "\nTem histórico de dano alto: o bot sai da luta mais cedo.";
            if (b.morreu) t += "\nAlguém morreu nele hoje: o bot só volta amanhã.";
            resumo.Text = t;
            monstrosRotulo.Text = b.monstros.Count == 0 ? "Monstros do caminho: nenhum anotado" : "Monstros do caminho: " + string.Join(", ", b.monstros.ToArray());
            listaDrops.Items.Clear();
            foreach (var d in b.drops) { var it = new ListViewItem(d[0]); it.SubItems.Add(d[1]); it.SubItems.Add(d[2]); it.SubItems.Add(d[3]); it.SubItems.Add(d[4]); listaDrops.Items.Add(it); }
            if (b.drops.Count == 0) listaDrops.Items.Add(new ListViewItem("(o bot ainda não viu drop deste boss)"));
            carregando = false; barras.Invalidate();
        }

        void PintarBarras(object s, PaintEventArgs e)
        {
            var g = e.Graphics; g.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
            using (var f = new Font("Segoe UI", 9f)) using (var fb = new Font("Segoe UI", 9f, FontStyle.Bold))
            {
                g.DrawString("RESISTÊNCIAS  ·  dano que o boss recebe (100% = normal; mais é fraqueza)", new Font("Segoe UI", 8f, FontStyle.Bold), new SolidBrush(Visual.Fraco), 0, 0);
                if (atual == null) return;
                int y = 22, maxW = Math.Max(120, barras.Width - 190);
                foreach (string el in Elementos)
                {
                    int v; bool tem = atual.res.TryGetValue(el, out v);
                    g.DrawString(el, f, new SolidBrush(Visual.Texto), 0, y);
                    g.FillRectangle(new SolidBrush(Visual.Fundo), 78, y + 3, maxW, 14);
                    if (tem)
                    {
                        int w = (int)(maxW * Math.Min(v, 150) / 150.0);
                        Color c = v >= 105 ? Visual.Verde : (v < 70 ? Visual.Vermelho : (v < 95 ? Visual.Laranja : Visual.Azul));
                        g.FillRectangle(new SolidBrush(c), 78, y + 3, w, 14);
                        g.DrawString(v + "%" + (el == atual.melhor ? "  melhor" : (el == atual.pior ? "  pior" : "")), f, new SolidBrush(Visual.Texto), 78 + maxW + 8, y);
                    }
                    else g.DrawString("?", f, new SolidBrush(Visual.Fraco), 84, y);
                    y += 21;
                }
            }
        }

        void Salvar()
        {
            try
            {
                var js = new JavaScriptSerializer();
                var obj = new Dictionary<string, object>();
                obj["pular"] = bosses.Where(b => !b.ir).Select(b => b.nome).ToArray();
                obj["novos"] = bosses.Where(b => b.novo).Select(b => b.nome).ToArray();
                obj["sem_fraqueza"] = bosses.Where(b => b.semFraqueza && b.semMonstro).Select(b => b.nome).ToArray();
                File.WriteAllText(arqEscolha, js.Serialize(obj), new UTF8Encoding(false));
                rodape.Text = "Salvo. O bot usa isso na próxima rodada de bosses (" + bosses.Count(b => b.ir) + " de " + bosses.Count + " ligados).";
            }
            catch (Exception ex) { MessageBox.Show(this, "Não salvei: " + ex.Message, "Bosses"); }
        }
    }
}
