using System; using System.Collections.Generic; using System.Drawing; using System.Globalization; using System.IO; using System.Linq; using System.Text; using System.Windows.Forms;
namespace HunteraHub
{
    // Janela "Ajustes do bot": as decisões do dono que antes estavam fixas. A lista vem do ajustes.py, que também confere e grava.
    public class AjustesDialog : Form
    {
        class Campo { public string chave, tipo; public Func<object> ler; public string antes; public object padrao; }

        readonly string[] Chars;
        readonly string raiz;
        readonly List<Campo> campos = new List<Campo>();
        readonly Dictionary<string, FlowLayoutPanel> paginas = new Dictionary<string, FlowLayoutPanel>();
        readonly List<BotaoHub> grupos = new List<BotaoHub>();
        Panel lateral, corpo;
        Label recado;

        public AjustesDialog(string raiz)
        {
            this.raiz = raiz; Chars = Bot.Time(raiz);
            Text = "Ajustes do bot"; StartPosition = FormStartPosition.CenterParent; MinimizeBox = false; ShowInTaskbar = false;
            ClientSize = new Size(940, 720); MinimumSize = new Size(860, 600);
            BackColor = Visual.Painel; ForeColor = Visual.Texto; Font = Visual.F(9f, FontStyle.Regular);
            var cab = new CabecalhoHub { Icone = "⚙", Titulo = "Ajustes do bot", Sub = "Só muda o que você salvar. Regras de segurança (compra com coin, apagar, morte) não ficam aqui: o bot sempre pergunta." };
            lateral = new Panel { Dock = DockStyle.Left, Width = 220 };
            corpo = new Panel { Dock = DockStyle.Fill, BackColor = Visual.Fundo };
            var baixo = new Panel { Dock = DockStyle.Bottom, Height = 56 };
            recado = new Label { Location = new Point(16, 8), Size = new Size(620, 40), ForeColor = Visual.Ouro, UseMnemonic = false };
            var salvar = new BotaoHub { Text = "Salvar", Icone = "✔", Primario = true, Tom = Visual.Verde, Size = new Size(130, 36), Anchor = AnchorStyles.Top | AnchorStyles.Right };
            var fechar = new BotaoHub { Text = "Fechar", Size = new Size(110, 36), Anchor = AnchorStyles.Top | AnchorStyles.Right };
            baixo.Width = ClientSize.Width;
            salvar.Location = new Point(baixo.Width - 260, 10); fechar.Location = new Point(baixo.Width - 120, 10);
            salvar.Click += delegate { Salvar(); }; fechar.Click += delegate { Close(); };
            baixo.Controls.AddRange(new Control[] { recado, salvar, fechar });
            Controls.Add(corpo); Controls.Add(lateral); Controls.Add(baixo); Controls.Add(cab);
            Shown += delegate { Carregar(); };
        }

        static string Numero(object o) { return Convert.ToDouble(o).ToString("0.##", CultureInfo.GetCultureInfo("pt-BR")); }
        static string Linhas(object o)
        {
            var lista = o as object[];
            if (lista != null) return string.Join("\r\n", lista.Select(x => x.ToString()).ToArray());
            var dic = o as Dictionary<string, object>;
            return dic == null ? "" : string.Join("\r\n", dic.Select(kv => kv.Key + " = " + Numero(kv.Value)).ToArray());
        }
        static object ParaLista(string t) { return t.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries).Select(x => x.Trim()).Where(x => x.Length > 0).ToArray(); }
        static object ParaMapa(string t, bool inteiro)
        {
            var r = new Dictionary<string, object>();
            foreach (string l in (string[])ParaLista(t))
            {
                int i = l.LastIndexOf('=');
                double v;
                if (i < 1 || !double.TryParse(l.Substring(i + 1).Trim().Replace(',', '.'), NumberStyles.Float, CultureInfo.InvariantCulture, out v))
                    throw new FormatException("A linha \"" + l + "\" precisa ser: nome = número");
                r[l.Substring(0, i).Trim()] = inteiro ? (object)(int)v : v;
            }
            return r;
        }

        TextBox Texto(string valor, int largura, int linhas)
        {
            return new TextBox { Text = valor, Width = largura, Multiline = linhas > 1, Height = linhas > 1 ? linhas * 17 + 8 : 24, ScrollBars = linhas > 1 ? ScrollBars.Vertical : ScrollBars.None,
                BackColor = Visual.Cartao, ForeColor = Visual.Texto, BorderStyle = BorderStyle.FixedSingle };
        }

        void Carregar()
        {
            string erro = Bot.Python(raiz, "\"" + Path.Combine(raiz, "ajustes.py") + "\" listar", 20000);
            object[] itens = null;
            try { itens = Bot.Js().DeserializeObject(File.ReadAllText(Path.Combine(raiz, "conhecimento", "ajustes_tela.json"), Encoding.UTF8)) as object[]; }
            catch (Exception ex) { erro = ex.Message; }
            if (erro.Length > 0 || itens == null) { recado.Text = "Não consegui ler os ajustes: " + erro; return; }
            foreach (object o in itens) Montar((Dictionary<string, object>)o);
            if (grupos.Count > 0) Abrir(grupos[0].Text);
        }

        FlowLayoutPanel Pagina(string grupo)
        {
            FlowLayoutPanel p;
            if (paginas.TryGetValue(grupo, out p)) return p;
            p = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown, WrapContents = false, AutoScroll = true, Padding = new Padding(16, 8, 8, 8), Visible = false };
            paginas[grupo] = p; corpo.Controls.Add(p);
            var b = new BotaoHub { Text = grupo, Tom = Visual.Azul, Location = new Point(12, 10 + grupos.Count * 40), Size = new Size(196, 34) };
            b.Click += delegate { Abrir(grupo); };
            grupos.Add(b); lateral.Controls.Add(b);
            return p;
        }

        void Abrir(string grupo)
        {
            foreach (var kv in paginas) kv.Value.Visible = kv.Key == grupo;
            foreach (var b in grupos) b.Ativo = b.Text == grupo;
        }

        void Montar(Dictionary<string, object> e)
        {
            string tipo = Bot.Txt(e, "tipo"), ajuda = Bot.Txt(e, "ajuda"), chave = Bot.Txt(e, "chave");
            var pagina = Pagina(Bot.Txt(e, "grupo"));
            var caixa = new FlowLayoutPanel { FlowDirection = FlowDirection.TopDown, WrapContents = false, AutoSize = true, Margin = new Padding(0, 4, 0, 10) };
            caixa.Controls.Add(new Label { Text = Bot.Txt(e, "rotulo"), AutoSize = true, Font = Visual.F(10f, FontStyle.Bold), UseMnemonic = false });
            if ((bool)e["religar"]) ajuda = (ajuda + " Vale quando o bot for religado.").Trim();
            if (ajuda.Length > 0) caixa.Controls.Add(new Label { Text = ajuda, AutoSize = true, MaximumSize = new Size(640, 0), ForeColor = Visual.Fraco, UseMnemonic = false });
            var c = new Campo { chave = chave, tipo = tipo, padrao = e["padrao"] };
            object valor = e["valor"];
            Action<object> por = null;
            if (tipo == "numero")
            {
                var t = Texto(Numero(valor), 160, 1);
                c.ler = delegate { double v; if (!double.TryParse(t.Text.Trim().Replace(".", "").Replace(',', '.'), NumberStyles.Float, CultureInfo.InvariantCulture, out v)) throw new FormatException(Bot.Txt(e, "rotulo") + ": escreva um número"); return v; };
                por = delegate(object p) { t.Text = Numero(p); };
                caixa.Controls.Add(t);
            }
            else if (tipo == "sim")
            {
                var m = new CheckBox { Text = "Ligado", Checked = Convert.ToBoolean(valor), AutoSize = true };
                c.ler = delegate { return m.Checked; };
                por = delegate(object p) { m.Checked = Convert.ToBoolean(p); };
                caixa.Controls.Add(m);
            }
            else if (tipo == "lista" || tipo == "mapa")
            {
                var t = Texto(Linhas(valor), 420, 4);
                bool lista = tipo == "lista";
                c.ler = delegate { return lista ? ParaLista(t.Text) : ParaMapa(t.Text, false); };
                por = delegate(object p) { t.Text = Linhas(p); };
                caixa.Controls.Add(t);
            }
            else    // minimos e por_char: uma caixa por personagem
            {
                var linha = new FlowLayoutPanel { AutoSize = true, WrapContents = true, MaximumSize = new Size(660, 0) };
                var caixas = new Dictionary<string, TextBox>();
                foreach (var ch in Chars)
                {
                    var col = new FlowLayoutPanel { FlowDirection = FlowDirection.TopDown, WrapContents = false, AutoSize = true };
                    col.Controls.Add(new Label { Text = ch, AutoSize = true, ForeColor = Visual.Ouro });
                    object v; var dic = (Dictionary<string, object>)valor;
                    var t = Texto(dic.TryGetValue(ch, out v) ? Linhas(v) : "", 310, tipo == "minimos" ? 5 : 8);
                    caixas[ch] = t; col.Controls.Add(t); linha.Controls.Add(col);
                }
                bool minimos = tipo == "minimos";
                c.ler = delegate { return caixas.ToDictionary(kv => kv.Key, kv => minimos ? ParaMapa(kv.Value.Text, true) : ParaLista(kv.Value.Text)); };
                caixa.Controls.Add(linha);
            }
            if (por != null)
            {
                var volta = new LinkLabel { Text = "voltar ao padrão", AutoSize = true, LinkColor = Visual.Azul, ActiveLinkColor = Visual.Ouro };
                volta.LinkClicked += delegate { por(c.padrao); };
                caixa.Controls.Add(volta);
            }
            c.antes = Bot.Js().Serialize(c.ler());
            campos.Add(c);
            pagina.Controls.Add(caixa);
        }

        void Salvar()
        {
            try
            {
                var mudou = new Dictionary<string, object>();
                foreach (var c in campos)
                {
                    object v = c.ler();
                    if (Bot.Js().Serialize(v) != c.antes) mudou[c.chave] = v;
                }
                if (mudou.Count == 0) { recado.Text = "Nada mudou."; return; }
                string tmp = Path.Combine(raiz, "conhecimento", "ajustes_novos.json");
                Bot.Gravar(tmp, mudou);
                string erro = Bot.Python(raiz, "\"" + Path.Combine(raiz, "ajustes.py") + "\" gravar \"" + tmp + "\"", 20000);
                if (erro.Length > 0) { recado.Text = erro; return; }
                foreach (var c in campos) c.antes = Bot.Js().Serialize(c.ler());
                recado.Text = "Salvo (" + mudou.Count + "). Os da caçada valem na próxima volta do bot; os marcados, quando ele for religado.";
            }
            catch (Exception ex) { recado.Text = ex.Message; }
        }
    }
}
