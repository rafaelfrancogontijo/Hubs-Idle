using System; using System.Collections.Generic; using System.Drawing; using System.Drawing.Drawing2D; using System.IO; using System.Linq; using System.Windows.Forms;
namespace HunteraHub
{
    // Janela "Imbuements": o dono escolhe, por personagem, o que vai em cada espaço, e onde vale (todas as caçadas, algumas,
    // todos os bosses, alguns). Grava conhecimento/imbuements_escolha.json; o bot confere antes da caçada e do boss.
    public class EscolhaImbuementsDialog : Form
    {
        class Espaco { public string item, slot, agora; public override string ToString() { return item + " " + slot; } }
        class Escolha { public string linha, nivel; public int horas; }

        readonly string[] Chars;
        static readonly string[] Niveis = { "Basic", "Intricate", "Powerful" };
        static readonly string[] Protecoes = { "Lich Shroud", "Snake Skin", "Dragon Hide", "Quara Scale", "Cloud Fabric", "Demon Presence" };
        static readonly string[] Pericias = { "Epiphany", "Slash", "Chop", "Bash", "Precision", "Punch" };

        static readonly Dictionary<string, string> Faz = new Dictionary<string, string> {
            { "Strike", "dano crítico" },
            { "Vampirism", "recupera vida" },
            { "Void", "recupera mana" },
            { "Scorch", "dano de fogo" },
            { "Frost", "dano de gelo" },
            { "Electrify", "dano de energia" },
            { "Venom", "dano de terra" },
            { "Reap", "dano de morte" },
            { "Blockade", "mais escudo" },
            { "Swiftness", "anda mais rápido" },
            { "Featherweight", "carrega mais peso" },
            { "Lich Shroud", "protege de morte" },
            { "Snake Skin", "protege de terra" },
            { "Dragon Hide", "protege de fogo" },
            { "Quara Scale", "protege de gelo" },
            { "Cloud Fabric", "protege de energia" },
            { "Demon Presence", "protege de sagrado" },
            { "Epiphany", "mais magic level" },
            { "Slash", "mais espada" },
            { "Chop", "mais machado" },
            { "Bash", "mais clava" },
            { "Precision", "mais distância" },
            { "Punch", "mais punho" } };

        // a mesma figura que o jogo mostra no espaço de imbuement
        void Figura(Graphics g, string nome, Rectangle onde)
        {
            var d = Figuras.Item(raiz, "imbu " + nome);
            if (d != null) d.Desenhar(g, onde);
        }

        readonly string raiz, arquivo;
        readonly Dictionary<string, Dictionary<string, Escolha>> rascunho = new Dictionary<string, Dictionary<string, Escolha>>();
        readonly List<BotaoHub> abas = new List<BotaoHub>();
        Dictionary<string, object> salvo, equipamentos;
        string atual = "EK";
        ListaSuave lista;
        ComboBox linha, nivel, horas, onde;
        CheckedListBox quais;
        ListBox guardados;
        Label recado, aviso, editando;
        bool carregando;

        public EscolhaImbuementsDialog(string raiz)
        {
            this.raiz = raiz;
            // outra party: só os personagens que ela tem (party.json da pasta dela)
            Chars = Bot.Time(raiz);
            arquivo = Path.Combine(raiz, "conhecimento", "imbuements_escolha.json");
            Text = "Imbuements"; StartPosition = FormStartPosition.CenterParent; MinimizeBox = false; ShowInTaskbar = false;
            ClientSize = new Size(1080, 720); MinimumSize = new Size(1000, 660);
            BackColor = Visual.Painel; ForeColor = Visual.Texto; Font = Visual.F(9f, FontStyle.Regular);

            var cab = new CabecalhoHub { Icone = "✦", Titulo = "Imbuements", Sub = "Escolha o que vai em cada lugar (vale para a arma que estiver em uso). O bot só preenche espaço vazio, sempre com 100% de chance; ele não remove o que já está." };
            var topo = new Panel { Dock = DockStyle.Top, Height = 46 };
            for (int i = 0; i < Chars.Length; i++)
            {
                string c = Chars[i];
                var b = new BotaoHub { Text = c, Tom = Visual.Azul, Location = new Point(16 + i * 108, 8), Size = new Size(100, 30) };
                b.Click += delegate { Escolher(c); };
                abas.Add(b); topo.Controls.Add(b);
            }
            aviso = new Label { Location = new Point(460, 14), Size = new Size(600, 20), ForeColor = Visual.Fraco, UseMnemonic = false };
            topo.Controls.Add(aviso);

            lista = new ListaSuave { Dock = DockStyle.Fill, BackColor = Visual.Fundo, ForeColor = Visual.Texto, BorderStyle = BorderStyle.None,
                DrawMode = DrawMode.OwnerDrawFixed, ItemHeight = 56, IntegralHeight = false };
            lista.DrawItem += Desenhar;
            lista.SelectedIndexChanged += delegate { MostrarEspaco(); };
            Figuras.Animar(lista);

            var direita = new Panel { Dock = DockStyle.Right, Width = 440, Padding = new Padding(16, 0, 16, 0) };
            editando = Rotulo("", 0, Visual.Ouro); editando.Font = Visual.F(11f, FontStyle.Bold);
            linha = Caixa(52); linha.ItemHeight = 24; nivel = Caixa(104); horas = Caixa(156);
            nivel.Items.AddRange(Niveis);
            for (int n = 1; n <= 5; n++) horas.Items.Add((n * 20) + " horas");
            direita.Controls.AddRange(new Control[] { editando, Rotulo("Imbuement", 32, Visual.Fraco), linha, Rotulo("Nível", 84, Visual.Fraco), nivel,
                Rotulo("Duração (20h é o mais barato)", 136, Visual.Fraco), horas,
                Rotulo("SALVAR PARA", 194, Visual.Fraco) });
            onde = Caixa(214);
            onde.Items.AddRange(new object[] { "Todas as caçadas", "Caçadas que eu marcar", "Todos os bosses", "Bosses que eu marcar" });
            quais = new CheckedListBox { Location = new Point(16, 246), Size = new Size(408, 122), CheckOnClick = true, BackColor = Visual.Fundo, ForeColor = Visual.Texto, BorderStyle = BorderStyle.FixedSingle };
            var salvar = new BotaoHub { Text = "Salvar para este personagem", Icone = "✔", Primario = true, Tom = Visual.Verde, Location = new Point(16, 376), Size = new Size(408, 36) };
            var rot = Rotulo("O QUE JÁ ESTÁ SALVO  (clique para ver)", 424, Visual.Fraco);
            guardados = new ListBox { Location = new Point(16, 444), Size = new Size(408, 74), BackColor = Visual.Fundo, ForeColor = Visual.Texto, BorderStyle = BorderStyle.FixedSingle, IntegralHeight = false };
            var apagar = new BotaoHub { Text = "Remover o selecionado", Tom = Visual.Laranja, Location = new Point(16, 524), Size = new Size(200, 30) };
            recado = new Label { Location = new Point(16, 560), Size = new Size(408, 44), ForeColor = Visual.Ouro, UseMnemonic = false };
            direita.Controls.AddRange(new Control[] { onde, quais, salvar, rot, guardados, apagar, recado });
            direita.AutoScroll = true;

            Controls.Add(lista); Controls.Add(direita); Controls.Add(topo); Controls.Add(cab);

            linha.SelectedIndexChanged += delegate { Mudou(); }; nivel.SelectedIndexChanged += delegate { Mudou(); }; horas.SelectedIndexChanged += delegate { Mudou(); };
            onde.SelectedIndexChanged += delegate { Alvos(); };
            salvar.Click += delegate { Salvar(); };
            apagar.Click += delegate { Remover(); };
            guardados.SelectedIndexChanged += delegate { VerSalvo(); };

            salvo = Bot.Ler(arquivo);
            Bot.Python(raiz, "-X utf8 \"" + Path.Combine(raiz, "ler_equipado.py") + "\"", 12000);      // o que está vestido agora
            equipamentos = Bot.Ler(Path.Combine(raiz, "conhecimento", "equipamentos.json"));
            foreach (var c in Chars)
            {
                rascunho[c] = new Dictionary<string, Escolha>();
                // abre já com o que está salvo para "todas as caçadas": salvar um espaço não apaga os outros
                foreach (object o in Bot.Lista(Bot.Dic(salvo, c), "cacadas"))
                {
                    var d = (Dictionary<string, object>)o;
                    rascunho[c][Bot.Txt(d, "slot")] = new Escolha { linha = Bot.Txt(d, "linha"), nivel = Bot.Txt(d, "nivel"), horas = Convert.ToInt32(d["horas"]) };
                }
            }
            onde.SelectedIndex = 0;
            Escolher("EK");
        }

        Label Rotulo(string t, int y, Color cor) { return new Label { Text = t, Location = new Point(16, y), Size = new Size(408, 20), ForeColor = cor, UseMnemonic = false }; }
        // o Windows pinta a caixa de escolha de branco: desenhada aqui para ficar escura
        ComboBox Caixa(int y)
        {
            var c = new ComboBox { Location = new Point(16, y), Width = 408, DropDownStyle = ComboBoxStyle.DropDownList, FlatStyle = FlatStyle.Flat, BackColor = Visual.Cartao, ForeColor = Visual.Texto, DrawMode = DrawMode.OwnerDrawFixed, ItemHeight = 20 };
            c.DrawItem += delegate(object s, DrawItemEventArgs e)
            {
                bool sel = (e.State & DrawItemState.Selected) != 0 && (e.State & DrawItemState.ComboBoxEdit) == 0;
                using (var p = new SolidBrush(sel ? Visual.CartaoHover : Visual.Cartao)) e.Graphics.FillRectangle(p, e.Bounds);
                if (e.Index < 0) return;
                string nome = c.Items[e.Index].ToString(), efeito;
                var area = e.Bounds;
                if (Faz.TryGetValue(nome, out efeito))
                {
                    Figura(e.Graphics, nome, new Rectangle(area.X + 3, area.Y + 1, area.Height - 2, area.Height - 2));
                    area = new Rectangle(area.X + area.Height + 8, area.Y, area.Width - area.Height - 8, area.Height);
                    nome += "  —  " + efeito;
                }
                TextRenderer.DrawText(e.Graphics, nome, c.Font, area, Visual.Texto, TextFormatFlags.VerticalCenter | TextFormatFlags.Left | TextFormatFlags.NoPrefix);
            };
            return c;
        }

        // o que o bot leu que o char está usando; antes da primeira leitura, espaços genéricos
        List<Espaco> Espacos(string c)
        {
            var r = new List<Espaco>();
            foreach (object o in Bot.Lista(Bot.Dic(equipamentos, "chars"), c))
            {
                var i = o as Dictionary<string, object>;
                if (i == null) continue;
                foreach (object s in Bot.Lista(i, "slots"))
                {
                    var d = (Dictionary<string, object>)s;
                    r.Add(new Espaco { item = Bot.Txt(i, "nome"), slot = Bot.Txt(d, "slot"), agora = Bot.Txt(d, "texto") });
                }
            }
            if (r.Count > 0) return r;
            foreach (var g in new[] { new[] { "weapon", "Arma", "3" }, new[] { "helmet", "Elmo", "2" }, new[] { "armor", "Armadura", "3" },
                                      new[] { "shield", "Escudo ou aljava", "2" }, new[] { "boots", "Botas", "1" }, new[] { "backpack", "Mochila", "1" } })
                for (int n = 0; n < int.Parse(g[2]); n++) r.Add(new Espaco { item = g[1], slot = g[0] + "#" + n, agora = "" });
            return r;
        }

        void Escolher(string c)
        {
            atual = c;
            for (int i = 0; i < abas.Count; i++) abas[i].Ativo = Chars[i] == c;
            aviso.Text = Bot.Lista(Bot.Dic(equipamentos, "chars"), c).Length > 0 ? "Equipamento lido pelo bot." :
                "O bot ainda não leu o equipamento deste personagem (lê na cidade). Estes espaços são genéricos.";
            lista.Items.Clear();
            foreach (var e in Espacos(c)) lista.Items.Add(e);
            if (lista.Items.Count > 0) lista.SelectedIndex = 0;
            Guardados();
        }

        Escolha Do(string slot) { Escolha e; return rascunho[atual].TryGetValue(slot, out e) ? e : null; }

        void Desenhar(object sender, DrawItemEventArgs ev)
        {
            if (ev.Index < 0) return;
            // desenhada numa imagem e copiada de uma vez: não pisca, e o texto cai no lugar certo
            var linha = new Rectangle(0, 0, ev.Bounds.Width, ev.Bounds.Height);
            using (var imagem = new Bitmap(Math.Max(1, linha.Width), Math.Max(1, linha.Height)))
            using (var g = Graphics.FromImage(imagem))
            {
            var e = (Espaco)lista.Items[ev.Index];
            bool sel = (ev.State & DrawItemState.Selected) != 0;
            using (var p = new SolidBrush(sel ? Visual.CartaoHover : (ev.Index % 2 == 0 ? Visual.Fundo : Visual.Linha2))) g.FillRectangle(p, linha);
            var caixa = new Rectangle(linha.X + 10, linha.Y + 6, 44, 44);
            using (var p = new SolidBrush(Color.FromArgb(12, 17, 28))) g.FillRectangle(p, caixa);
            var d = Figuras.Item(raiz, e.item);
            if (d != null) d.Desenhar(g, caixa);
            const TextFormatFlags f = TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix | TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis;
            int x = caixa.Right + 12, w = Math.Max(60, linha.Width - x - 10);
            TextRenderer.DrawText(g, Lugar(e.slot) + "   (" + e.item + ")", Visual.F(10f, FontStyle.Bold), new Rectangle(x, linha.Y + 8, w, 18), Visual.Texto, f);
            var c = Do(e.slot);
            string t = c != null ? "Escolhido: " + c.nivel + " " + c.linha + ", " + c.horas + "h" : (e.agora.Length > 0 ? "No jogo: " + e.agora : "Sem escolha");
            string qual = c != null ? c.linha : Faz.Keys.FirstOrDefault(k => e.agora.Contains(k));
            int recuo = 0;
            if (qual != null && Faz.ContainsKey(qual)) { Figura(g, qual, new Rectangle(x, linha.Y + 28, 22, 22)); recuo = 28; t += "  (" + Faz[qual] + ")"; }
            // o jogo tem outro tipo no lugar escolhido: o bot não remove, e o dono precisa ver isso
            string noJogo = c != null ? Faz.Keys.FirstOrDefault(k => e.agora.Contains(k)) : null;
            bool outro = noJogo != null && noJogo != c.linha;
            if (outro) t = "Você escolheu " + c.linha + ", mas no jogo está " + noJogo + " (o bot não tira)";
            TextRenderer.DrawText(g, t, Visual.F(9f, FontStyle.Regular), new Rectangle(x + recuo, linha.Y + 30, w - recuo, 18), outro ? Visual.Ouro : c != null ? Visual.Verde : Visual.Fraco, f);
            ev.Graphics.DrawImageUnscaled(imagem, ev.Bounds.Location);
            }
        }

        // a escolha vale para o lugar, não para o item: se o bot trocar de arma, vale para a nova
        static string Lugar(string slot)
        {
            var g = slot.Split('#');
            string nome = g[0] == "weapon" ? "Arma" : g[0] == "helmet" ? "Capacete" : g[0] == "armor" ? "Armadura" : g[0] == "shield" ? "Escudo"
                : g[0] == "boots" ? "Botas" : g[0] == "backpack" ? "Mochila" : g[0];
            return nome + " · espaço " + (int.Parse(g[1]) + 1);
        }

        string[] Linhas(string slot)
        {
            string tipo = slot.Split('#')[0];
            var r = new List<string> { "(nada)" };
            if (tipo == "weapon") { r.AddRange(new[] { "Strike", "Vampirism", "Void", "Scorch", "Frost", "Electrify", "Venom", "Reap" }); r.AddRange(Pericias); }
            else if (tipo == "helmet") { r.Add("Void"); r.AddRange(Pericias); }
            else if (tipo == "armor") { r.Add("Vampirism"); r.AddRange(Protecoes); }
            else if (tipo == "shield") { r.Add("Blockade"); r.AddRange(Protecoes); }
            else if (tipo == "boots") r.Add("Swiftness");
            else if (tipo == "backpack") r.Add("Featherweight");
            else { r.AddRange(new[] { "Strike", "Vampirism", "Void" }); r.AddRange(Protecoes); }
            return r.ToArray();
        }

        void MostrarEspaco()
        {
            var e = lista.SelectedItem as Espaco;
            if (e == null) return;
            carregando = true;
            editando.Text = Lugar(e.slot);
            linha.Items.Clear(); linha.Items.AddRange(Linhas(e.slot));
            var c = Do(e.slot);
            linha.SelectedIndex = c == null ? 0 : Math.Max(0, linha.Items.IndexOf(c.linha));
            nivel.SelectedIndex = c == null ? 2 : Math.Max(0, Array.IndexOf(Niveis, c.nivel));
            horas.SelectedIndex = c == null ? 0 : Math.Min(4, Math.Max(0, c.horas / 20 - 1));
            carregando = false;
        }

        void Mudou()
        {
            var e = lista.SelectedItem as Espaco;
            if (carregando || e == null || linha.SelectedIndex < 0 || nivel.SelectedIndex < 0 || horas.SelectedIndex < 0) return;
            if (linha.SelectedIndex == 0) rascunho[atual].Remove(e.slot);
            else rascunho[atual][e.slot] = new Escolha { linha = linha.Text, nivel = Niveis[nivel.SelectedIndex], horas = 20 * (horas.SelectedIndex + 1) };
            lista.Invalidate();
        }

        void Alvos()
        {
            quais.Items.Clear();
            bool cacadas = onde.SelectedIndex == 1, bosses = onde.SelectedIndex == 3;
            quais.Enabled = cacadas || bosses;
            if (cacadas)
                foreach (var n in Bot.Ler(Path.Combine(raiz, "conhecimento", "catalogo.json")).Keys.OrderBy(x => x)) quais.Items.Add(n);
            if (bosses)
                foreach (object o in Bot.Lista(Bot.Ler(Path.Combine(raiz, "conhecimento", "bosses_painel.json")), "bosses")) quais.Items.Add(Bot.Txt((Dictionary<string, object>)o, "nome"));
        }

        static string Nome(string alvo)
        {
            return alvo == "cacadas" ? "Todas as caçadas" : alvo == "bosses" ? "Todos os bosses" : alvo.StartsWith("cacada:") ? "Caçada: " + alvo.Substring(7) : "Boss: " + alvo.Substring(5);
        }

        List<string> chaves = new List<string>();
        void Guardados()
        {
            guardados.Items.Clear(); chaves = Bot.Dic(salvo, atual).Keys.OrderBy(x => x).ToList();
            foreach (var a in chaves)
            {
                var itens = Bot.Lista(Bot.Dic(salvo, atual), a);
                guardados.Items.Add(Nome(a) + "  ·  " + (itens.Length == 0 ? "sem imbuement" : string.Join(", ", itens.Select(x => Bot.Txt((Dictionary<string, object>)x, "linha")).ToArray())));
            }
        }

        void VerSalvo()
        {
            if (guardados.SelectedIndex < 0) return;
            var r = rascunho[atual]; r.Clear();
            foreach (object o in Bot.Lista(Bot.Dic(salvo, atual), chaves[guardados.SelectedIndex]))
            {
                var d = (Dictionary<string, object>)o;
                r[Bot.Txt(d, "slot")] = new Escolha { linha = Bot.Txt(d, "linha"), nivel = Bot.Txt(d, "nivel"), horas = Convert.ToInt32(d["horas"]) };
            }
            MostrarEspaco(); lista.Invalidate();
        }

        void Salvar()
        {
            var alvos = new List<string>();
            if (onde.SelectedIndex == 0) alvos.Add("cacadas");
            else if (onde.SelectedIndex == 2) alvos.Add("bosses");
            else foreach (object o in quais.CheckedItems) alvos.Add((onde.SelectedIndex == 1 ? "cacada:" : "boss:") + o);
            if (alvos.Count == 0) { recado.Text = "Marque ao menos um nome na lista."; return; }
            var itens = rascunho[atual].Select(kv => (object)new Dictionary<string, object> { { "slot", kv.Key }, { "linha", kv.Value.linha }, { "nivel", kv.Value.nivel }, { "horas", kv.Value.horas } }).ToArray();
            if (itens.Length == 0 && Aviso.Show(this, "Nenhum espaço escolhido. Salvar assim quer dizer: o " + atual + " NÃO faz imbuement nesses lugares. Confirma?", "Imbuements", MessageBoxButtons.YesNo) != DialogResult.Yes) return;
            var doChar = Bot.Dic(salvo, atual);
            foreach (var a in alvos) doChar[a] = itens;
            salvo[atual] = doChar;
            Gravar("Salvo para o " + atual + " em " + alvos.Count + " lugar(es). O bot usa na próxima ida à cidade.");
        }

        void Remover()
        {
            if (guardados.SelectedIndex < 0) { recado.Text = "Clique numa linha salva primeiro."; return; }
            var doChar = Bot.Dic(salvo, atual);
            doChar.Remove(chaves[guardados.SelectedIndex]); salvo[atual] = doChar;
            Gravar("Removido. Ali o bot volta a seguir o plano de antes.");
        }

        void Gravar(string ok)
        {
            try { Bot.Gravar(arquivo, salvo); recado.Text = ok; }
            catch (Exception ex) { recado.Text = "Não salvei: " + ex.Message; }
            Guardados();
        }
    }
}
