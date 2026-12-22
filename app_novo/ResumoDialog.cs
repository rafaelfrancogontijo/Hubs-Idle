using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;

namespace HunteraHub
{
    public class ResumoDialog : Form
    {
        static readonly Color Fundo = Color.FromArgb(15, 20, 32);       // #0f1420
        static readonly Color Cartao = Color.FromArgb(23, 30, 46);      // #171e2e
        static readonly Color CartaoHover = Color.FromArgb(31, 41, 64); // #1f2940
        static readonly Color Borda = Color.FromArgb(37, 49, 74);       // #25314a
        static readonly Color Divisor = Color.FromArgb(28, 37, 56);     // #1c2538
        static readonly Color Texto = Color.FromArgb(232, 236, 244);    // #e8ecf4
        static readonly Color Fraco = Color.FromArgb(150, 160, 180);    // #96a0b4
        static readonly Color Ouro = Color.FromArgb(230, 180, 80);      // #e6b450
        static readonly Color Verde = Color.FromArgb(85, 197, 138);     // #55c58a
        static readonly Color Vermelho = Color.FromArgb(230, 90, 90);   // #e65a5a

        static readonly Font FontTitulo = new Font("Segoe UI", 13f, FontStyle.Bold);
        static readonly Font FontAba = new Font("Segoe UI", 9.25f, FontStyle.Bold);
        static readonly Font FontKpiTitulo = new Font("Segoe UI", 8f, FontStyle.Bold);
        static readonly Font FontKpiValor = new Font("Segoe UI", 12.5f, FontStyle.Bold);
        static readonly Font FontKpiValorMenor = new Font("Segoe UI", 10f, FontStyle.Bold);
        static readonly Font FontTexto = new Font("Consolas", 9.5f, FontStyle.Regular);
        static readonly Font FontMercadoNome = new Font("Segoe UI", 9.75f, FontStyle.Bold);
        static readonly Font FontMercadoDetalhe = new Font("Segoe UI", 8.25f, FontStyle.Regular);
        static readonly Font FontMercadoIndicador = new Font("Segoe UI", 8.25f, FontStyle.Bold);
        static readonly Font FontBotao = new Font("Segoe UI", 9f, FontStyle.Regular);

        class ItemMercado
        {
            public string Nome;
            public double Ultimo;
            public double Media;
            public double Min;
            public double Max;
            public int Amostras;
            public double Normal;
            public bool Fora;
            public List<double> Historico = new List<double>();
            public string Dias = "";
        }

        readonly string raiz;
        ComboBox comboDias;
        BotaoHub abaResumo, abaMercado;
        Panel painelResumo, painelMercado;
        Label kpiXp, kpiSaldo, kpiLucro, kpiLoot, kpiGasto, kpiBosses;
        RichTextBox textoResumo;
        Label statusLabel, resumoMercado;
        Button btnCopiar;
        ListaSuave listaMercado;
        bool atualizandoCombo;
        bool carregando;

        public ResumoDialog(string raiz)
        {
            this.raiz = raiz;
            Text = "Resumo & Mercado";
            StartPosition = FormStartPosition.CenterParent;
            FormBorderStyle = FormBorderStyle.Sizable;
            MaximizeBox = true;
            MinimizeBox = false;
            ShowInTaskbar = false;
            ClientSize = new Size(820, 660);
            MinimumSize = new Size(740, 560);
            BackColor = Cartao;
            ForeColor = Texto;
            Font = new Font("Segoe UI", 9f);
            dicas.InitialDelay = 350;

            MontarAbaResumo();
            MontarAbaMercado();
            MontarBase();
            MontarTopo();
            SelecionarAba(0);

            Load += delegate { Carregar(""); };
        }

        readonly ToolTip dicas = new ToolTip();
        BotaoHub btnFechar;

        void MontarTopo()
        {
            var faixa = new Panel { Dock = DockStyle.Top, Height = 54, BackColor = Cartao };
            faixa.Paint += delegate(object s, PaintEventArgs e)
            {
                using (var p = new Pen(Borda)) e.Graphics.DrawLine(p, 0, faixa.Height - 1, faixa.Width, faixa.Height - 1);
            };

            abaResumo = new BotaoHub { Text = "Resumo do dia", Icone = "▤", Tom = Ouro, Location = new Point(16, 10), Size = new Size(170, 34) };
            abaMercado = new BotaoHub { Text = "Preços do mercado", Icone = "⚖", Tom = Ouro, Location = new Point(194, 10), Size = new Size(190, 34) };
            abaResumo.Click += delegate { SelecionarAba(0); };
            abaMercado.Click += delegate { SelecionarAba(1); };
            dicas.SetToolTip(abaResumo, "XP, saldo, lucro e eventos do dia escolhido");
            dicas.SetToolTip(abaMercado, "Últimos preços, média e faixa de cada item monitorado");

            var rotuloDia = new Label { Text = "DIA", ForeColor = Fraco, Font = Visual.F(8f, FontStyle.Bold), AutoSize = true, UseMnemonic = false,
                Anchor = AnchorStyles.Top | AnchorStyles.Right, Location = new Point(faixa.Width - 130, 20) };
            comboDias = new ComboBox
            {
                Location = new Point(faixa.Width - 104, 14),
                Size = new Size(90, 26),
                Anchor = AnchorStyles.Top | AnchorStyles.Right,
                DropDownStyle = ComboBoxStyle.DropDownList,
                FlatStyle = FlatStyle.Flat,
                BackColor = Fundo,
                ForeColor = Texto,
                Font = Visual.F(9.5f, FontStyle.Bold)
            };
            comboDias.SelectedIndexChanged += delegate
            {
                if (atualizandoCombo || comboDias.SelectedItem == null) return;
                Carregar(comboDias.SelectedItem.ToString());
            };
            dicas.SetToolTip(comboDias, "Escolha outro dia para rever o resumo");
            faixa.Controls.Add(abaResumo); faixa.Controls.Add(abaMercado); faixa.Controls.Add(rotuloDia); faixa.Controls.Add(comboDias);
            Controls.Add(faixa);

            Controls.Add(new CabecalhoHub { Icone = "▤", Titulo = "Resumo & Mercado",
                Sub = "Quanto o bot rendeu no dia (XP, saldo, loot, gastos, bosses) e como estão os preços dos itens que ele acompanha." });
        }

        void MontarBase()
        {
            var barra = new Panel { Dock = DockStyle.Bottom, Height = 58, BackColor = Cartao };
            barra.Paint += delegate(object s, PaintEventArgs e)
            {
                using (var p = new Pen(Borda)) e.Graphics.DrawLine(p, 0, 0, barra.Width, 0);
            };
            btnFechar = new BotaoHub { Text = "Fechar", Icone = "✕", Tom = Fraco, Size = new Size(110, 36), Anchor = AnchorStyles.Top | AnchorStyles.Right };
            btnFechar.Location = new Point(barra.Width - 126, 11);
            btnFechar.Click += delegate { Close(); };
            btnCopiar = new BotaoHub { Text = "Copiar resumo", Icone = "⧉", Tom = Azul, Size = new Size(150, 36), Anchor = AnchorStyles.Top | AnchorStyles.Right };
            btnCopiar.Location = new Point(barra.Width - 288, 11);
            btnCopiar.Click += delegate { CopiarResumo(); };
            dicas.SetToolTip(btnCopiar, "Copia o texto do resumo para colar em outro lugar");
            dicas.SetToolTip(btnFechar, "Fecha a janela (Esc)");
            statusLabel = new Label { Location = new Point(16, 17), Size = new Size(barra.Width - 320, 24), ForeColor = Fraco, UseMnemonic = false,
                AutoEllipsis = true, Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right, TextAlign = ContentAlignment.MiddleLeft };
            resumoMercado = new Label { Location = new Point(16, 17), Size = new Size(barra.Width - 160, 24), ForeColor = Fraco, UseMnemonic = false,
                AutoEllipsis = true, Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right, TextAlign = ContentAlignment.MiddleLeft, Visible = false };
            barra.Controls.Add(statusLabel); barra.Controls.Add(resumoMercado); barra.Controls.Add(btnCopiar); barra.Controls.Add(btnFechar);
            Controls.Add(barra);
            CancelButton = btnFechar;
        }

        void SelecionarAba(int indice)
        {
            painelResumo.Visible = indice == 0;
            painelMercado.Visible = indice == 1;
            btnCopiar.Visible = indice == 0;
            statusLabel.Visible = indice == 0;
            resumoMercado.Visible = indice == 1;
            abaResumo.Ativo = indice == 0;
            abaMercado.Ativo = indice == 1;
        }

        static readonly Color Azul = Visual.Azul;

        void MontarAbaResumo()
        {
            painelResumo = new Panel { Dock = DockStyle.Fill, BackColor = Cartao, Padding = new Padding(16, 14, 16, 10) };
            var corpo = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 3, BackColor = Cartao };
            corpo.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            corpo.RowStyles.Add(new RowStyle(SizeType.Absolute, 152));
            corpo.RowStyles.Add(new RowStyle(SizeType.Absolute, 26));
            corpo.RowStyles.Add(new RowStyle(SizeType.Percent, 100));

            var kpis = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 3, RowCount = 2, BackColor = Cartao, Margin = new Padding(0) };
            for (int i = 0; i < 3; i++) kpis.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 33.33f));
            kpis.RowStyles.Add(new RowStyle(SizeType.Percent, 50));
            kpis.RowStyles.Add(new RowStyle(SizeType.Percent, 50));
            kpiXp = CriarCartaoKpi(kpis, 0, 0, "XP MÉDIA", "Experiência média por hora no dia, em milhões (kk/h)", FontKpiValor, Ouro, Ouro);
            kpiSaldo = CriarCartaoKpi(kpis, 1, 0, "SALDO / HORA", "Lucro por hora de caça: loot menos gastos. Verde = positivo, vermelho = prejuízo", FontKpiValor, Texto, Verde);
            kpiLucro = CriarCartaoKpi(kpis, 2, 0, "LUCRO DO DIA", "Loot despachado menos o gasto com consumíveis", FontKpiValor, Texto, Verde);
            kpiLoot = CriarCartaoKpi(kpis, 0, 1, "LOOT DESPACHADO", "Valor do loot vendido/enviado no dia", FontKpiValor, Texto, Azul);
            kpiGasto = CriarCartaoKpi(kpis, 1, 1, "GASTO CONSUMÍVEIS", "Quanto foi gasto com poções, runas e munição", FontKpiValor, Texto, Laranja());
            kpiBosses = CriarCartaoKpi(kpis, 2, 1, "BOSSES & DROPS", "Bosses vencidos, drops raros e mortes no dia", FontKpiValorMenor, Texto, Vermelho);
            corpo.Controls.Add(kpis, 0, 0);

            corpo.Controls.Add(new Label { Text = "DETALHES DO DIA", Dock = DockStyle.Fill, ForeColor = Fraco, Font = Visual.F(8f, FontStyle.Bold),
                TextAlign = ContentAlignment.BottomLeft, UseMnemonic = false, Padding = new Padding(0, 0, 0, 4) }, 0, 1);

            var caixaTexto = CriarCaixaBorda(null, 0, 0, 100, 100);
            caixaTexto.Dock = DockStyle.Fill;
            caixaTexto.Margin = new Padding(0);
            caixaTexto.Padding = new Padding(12, 10, 8, 10);
            textoResumo = new RichTextBox
            {
                Dock = DockStyle.Fill,
                BorderStyle = BorderStyle.None,
                ReadOnly = true,
                BackColor = Fundo,
                ForeColor = Texto,
                Font = FontTexto,
                ScrollBars = RichTextBoxScrollBars.Vertical,
                WordWrap = true,
                DetectUrls = false
            };
            caixaTexto.Controls.Add(textoResumo);
            corpo.Controls.Add(caixaTexto, 0, 2);
            painelResumo.Controls.Add(corpo);
            Controls.Add(painelResumo);
        }

        static Color Laranja() { return Visual.Laranja; }

        void MontarAbaMercado()
        {
            painelMercado = new Panel { Dock = DockStyle.Fill, BackColor = Cartao, Padding = new Padding(16, 14, 16, 10), Visible = false };
            var caixaMercado = CriarCaixaBorda(null, 0, 0, 100, 100);
            caixaMercado.Dock = DockStyle.Fill;
            caixaMercado.Padding = new Padding(1);

            listaMercado = new ListaSuave
            {
                Dock = DockStyle.Fill,
                BackColor = Fundo,
                ForeColor = Texto,
                BorderStyle = BorderStyle.None,
                DrawMode = DrawMode.OwnerDrawFixed,
                ItemHeight = 62,
                IntegralHeight = false
            };
            listaMercado.DrawItem += DesenharMercado;
            var dicaDias = new ToolTip { AutoPopDelay = 30000 };
            int sobre = -1;
            listaMercado.MouseMove += delegate(object s, MouseEventArgs e)
            {
                int i = listaMercado.IndexFromPoint(e.Location);
                if (i == sobre) return;
                sobre = i;
                dicaDias.SetToolTip(listaMercado, i < 0 || i >= listaMercado.Items.Count ? "" : "Preço por dia:\n" + ((ItemMercado)listaMercado.Items[i]).Dias);
            };
            vazioMercado = new Label { Dock = DockStyle.Fill, BackColor = Fundo, ForeColor = Fraco, TextAlign = ContentAlignment.MiddleCenter, UseMnemonic = false,
                Font = Visual.F(10.5f, FontStyle.Regular), Visible = false,
                Text = "Sem preços de mercado registrados\r\n\r\nQuando o bot consultar o mercado, os itens e as faixas de preço aparecem aqui." };
            caixaMercado.Controls.Add(listaMercado);
            caixaMercado.Controls.Add(vazioMercado);
            vazioMercado.BringToFront();

            var legenda = new Label { Dock = DockStyle.Top, Height = 28, ForeColor = Fraco, UseMnemonic = false, Font = Visual.F(8.5f, FontStyle.Regular),
                TextAlign = ContentAlignment.TopLeft, Text = "Até o dia escolhido, 15 dias para trás  ·  \u25BC abaixo do normal  ·  \u25B2 acima  ·  \u26A0 muito fora: pode ser manipulação (mouse no item: preço por dia)" };
            painelMercado.Controls.Add(caixaMercado);
            painelMercado.Controls.Add(legenda);
            Controls.Add(painelMercado);
        }

        Label vazioMercado;

        Label CriarCartaoKpi(Control pai, int coluna, int linha, string titulo, string dica, Font fonteValor, Color corValor, Color acento)
        {
            var cartao = new Panel { Dock = DockStyle.Fill, BackColor = Cartao, Margin = new Padding(0, 0, 10, 10) };
            if (coluna == 2) cartao.Margin = new Padding(0, 0, 0, 10);
            cartao.Paint += delegate(object s, PaintEventArgs e)
            {
                using (var pen = new Pen(Borda, 1f))
                    e.Graphics.DrawRectangle(pen, 0, 0, cartao.Width - 1, cartao.Height - 1);
                using (var barra = new SolidBrush(acento))
                    e.Graphics.FillRectangle(barra, 0, 0, 4, cartao.Height);
            };
            cartao.BackColor = Visual.Fundo;

            var lblTitulo = new Label
            {
                Text = titulo,
                Location = new Point(16, 10),
                Size = new Size(200, 16),
                Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right,
                ForeColor = Fraco,
                Font = FontKpiTitulo,
                UseMnemonic = false
            };

            var lblValor = new Label
            {
                Text = "—",
                Location = new Point(16, 30),
                Size = new Size(200, 28),
                Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right,
                ForeColor = corValor,
                Font = fonteValor,
                AutoEllipsis = true,
                UseMnemonic = false
            };

            cartao.Controls.Add(lblTitulo);
            cartao.Controls.Add(lblValor);
            dicas.SetToolTip(cartao, dica); dicas.SetToolTip(lblTitulo, dica); dicas.SetToolTip(lblValor, dica);
            if (pai is TableLayoutPanel) ((TableLayoutPanel)pai).Controls.Add(cartao, coluna, linha); else pai.Controls.Add(cartao);
            return lblValor;
        }

        static Panel CriarCaixaBorda(Control pai, int x, int y, int largura, int altura)
        {
            var caixa = new Panel
            {
                Location = new Point(x, y),
                Size = new Size(largura, altura),
                BackColor = Fundo
            };
            caixa.Paint += delegate(object s, PaintEventArgs e)
            {
                using (var pen = new Pen(Borda, 1f))
                    e.Graphics.DrawRectangle(pen, 0, 0, caixa.Width - 1, caixa.Height - 1);
            };
            if (pai != null) pai.Controls.Add(caixa);
            return caixa;
        }

        static Button BotaoAcao(string texto, int x, int y, int largura, int altura)
        {
            var b = new BotaoHub { Text = texto, Location = new Point(x, y), Size = new Size(largura, altura), Tom = Ouro, Icone = texto == "OK" ? "✔" : "" };
            return b;
        }

        void CopiarResumo()
        {
            string t = textoResumo.Text;
            if (string.IsNullOrEmpty(t)) return;
            try
            {
                Clipboard.SetText(t);
                statusLabel.ForeColor = Verde;
                statusLabel.Text = "Resumo copiado para a área de transferência.";
            }
            catch (Exception ex)
            {
                statusLabel.ForeColor = Vermelho;
                statusLabel.Text = "Não foi possível copiar: " + ex.Message;
            }
        }

        Task<Tuple<int, string>> Rodar(string dia)
        {
            return Task.Factory.StartNew(() =>
            {
                string python = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    @"Programs\Python\Python313\pythonw.exe");
                if (!File.Exists(python)) python = "pythonw.exe";

                string args = "-X utf8 \"" + Path.Combine(raiz, "resumo.py") + "\" --painel";
                if (!string.IsNullOrEmpty(dia))
                    args += " \"" + dia.Replace("\"", "") + "\"";

                var inicio = new ProcessStartInfo(python, args);
                inicio.WorkingDirectory = raiz;
                inicio.UseShellExecute = false;
                inicio.CreateNoWindow = true;
                inicio.RedirectStandardOutput = true;
                inicio.RedirectStandardError = true;
                inicio.StandardOutputEncoding = Encoding.UTF8;
                inicio.StandardErrorEncoding = Encoding.UTF8;
                inicio.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";

                using (var p = Process.Start(inicio))
                {
                    var erroTask = p.StandardError.ReadToEndAsync();
                    string saida = p.StandardOutput.ReadToEnd();
                    p.WaitForExit();
                    string erro = erroTask.Result;
                    if (saida.Trim().Length == 0 && erro.Trim().Length > 0)
                        return Tuple.Create(p.ExitCode, erro.Trim());
                    return Tuple.Create(p.ExitCode, saida.Trim());
                }
            });
        }

        async void Carregar(string dia)
        {
            if (carregando) return;
            carregando = true;
            comboDias.Enabled = false;
            statusLabel.ForeColor = Fraco;
            statusLabel.Text = "Carregando resumo...";

            try
            {
                var r = await Rodar(dia);
                if (IsDisposed) return;

                Dictionary<string, object> dados = null;
                try
                {
                    dados = new JavaScriptSerializer { MaxJsonLength = int.MaxValue }
                        .DeserializeObject(r.Item2) as Dictionary<string, object>;
                }
                catch (Exception) { }

                if (dados == null)
                {
                    statusLabel.ForeColor = Vermelho;
                    statusLabel.Text = "Não foi possível ler o JSON de resumo.";
                    textoResumo.Text = string.IsNullOrEmpty(r.Item2) ? "Sem resposta do resumo.py." : r.Item2;
                    return;
                }

                AplicarDados(dados, dia);
                statusLabel.ForeColor = Fraco;
                statusLabel.Text = "";
            }
            catch (Exception ex)
            {
                if (!IsDisposed)
                {
                    statusLabel.ForeColor = Vermelho;
                    statusLabel.Text = "Erro ao executar resumo.py: " + ex.Message;
                }
            }
            finally
            {
                carregando = false;
                if (!IsDisposed) comboDias.Enabled = comboDias.Items.Count > 0;
            }
        }

        void AplicarDados(Dictionary<string, object> dados, string diaPedido)
        {
            // Popula datas disponíveis
            string diaAtivo = LerString(dados, "dia");
            if (string.IsNullOrEmpty(diaAtivo)) diaAtivo = diaPedido;

            IEnumerable listaDias = LerLista(dados, "dias");
            if (listaDias != null)
            {
                atualizandoCombo = true;
                try
                {
                    comboDias.Items.Clear();
                    foreach (object d in listaDias)
                    {
                        if (d != null) comboDias.Items.Add(d.ToString());
                    }
                    if (!string.IsNullOrEmpty(diaAtivo) && comboDias.Items.Contains(diaAtivo))
                        comboDias.SelectedItem = diaAtivo;
                    else if (comboDias.Items.Count > 0)
                        comboDias.SelectedIndex = 0;
                }
                finally
                {
                    atualizandoCombo = false;
                }
            }
            comboDias.Enabled = comboDias.Items.Count > 0;

            // KPIs
            double xp;
            if (LerDouble(dados, out xp, "xp_kk_h"))
                kpiXp.Text = xp.ToString("0.0", CultureInfo.InvariantCulture) + " kk/h";
            else
                kpiXp.Text = "sem medição";

            double saldo;
            if (LerDouble(dados, out saldo, "saldo_k_h"))
            {
                kpiSaldo.Text = (saldo > 0 ? "+" : "") + saldo.ToString("0", CultureInfo.InvariantCulture) + " k/h";
                kpiSaldo.ForeColor = saldo >= 0 ? Verde : Vermelho;
            }
            else
            {
                kpiSaldo.Text = "sem medição";
                kpiSaldo.ForeColor = Fraco;
            }

            double loot = 0;
            LerDouble(dados, out loot, "loot_gp");
            double gasto = 0;
            LerDouble(dados, out gasto, "gasto_gp");

            double lucro;
            if (!LerDouble(dados, out lucro, "lucro_gp"))
                lucro = loot - gasto;

            kpiLucro.Text = (lucro > 0 ? "+" : "") + FormatarGp(lucro) + " gp";
            kpiLucro.ForeColor = lucro >= 0 ? Verde : Vermelho;

            kpiLoot.Text = FormatarGp(loot) + " gp";
            kpiGasto.Text = FormatarGp(gasto) + " gp";

            int bosses = LerInt(dados, "bosses_vencidos");
            int raros = LerInt(dados, "drops_raros");
            int mortes = LerInt(dados, "mortes");
            kpiBosses.Text = bosses + " bosses · " + raros + " raros · " + mortes + " mortes";

            // Texto detalhado
            string texto = LerString(dados, "texto");
            textoResumo.Text = !string.IsNullOrEmpty(texto) ? texto.Replace("\r\n", "\n")
                : "Sem registros neste dia.\n\nQuando o bot caçar, o resumo (XP, saldo, loot, bosses e mortes) aparece aqui.";

            // Mercado
            listaMercado.BeginUpdate();
            listaMercado.Items.Clear();
            IEnumerable itensMercado = LerLista(dados, "mercado");
            if (itensMercado != null)
            {
                foreach (object obj in itensMercado)
                {
                    var m = obj as Dictionary<string, object>;
                    if (m == null) continue;
                    double ultimo, media, min, max;
                    LerDouble(m, out ultimo, "ultimo", "ultimo_preco", "preco", "atual");
                    LerDouble(m, out media, "media");
                    LerDouble(m, out min, "min", "minimo");
                    LerDouble(m, out max, "max", "maximo");
                    int amostras = LerInt(m, "amostras", "qtd", "count");
                    string nome = LerString(m, "nome", "item");
                    if (string.IsNullOrEmpty(nome)) continue;

                    var item = new ItemMercado
                    {
                        Nome = nome,
                        Ultimo = ultimo,
                        Media = media,
                        Min = min,
                        Max = max,
                        Amostras = amostras
                    };
                    object fora;
                    item.Fora = m.TryGetValue("fora", out fora) && fora is bool && (bool)fora;
                    LerDouble(m, out item.Normal, "normal");
                    var dias = LerLista(m, "historico");
                    if (dias != null)
                        foreach (object o in dias)
                        {
                            var d = o as Dictionary<string, object>;
                            double p;
                            if (d == null || !LerDouble(d, out p, "preco")) continue;
                            item.Historico.Add(p);
                            item.Dias += (item.Dias.Length > 0 ? "\n" : "") + LerString(d, "dia") + "   " + FormatarGp(p) + " gp";
                        }
                    listaMercado.Items.Add(item);
                }
            }
            listaMercado.EndUpdate();

            resumoMercado.Text = listaMercado.Items.Count > 0
                ? listaMercado.Items.Count + " item(ns) monitorado(s)"
                : "Sem dados de mercado registrados.";
            vazioMercado.Visible = listaMercado.Items.Count == 0;
        }

        void DesenharMercado(object sender, DrawItemEventArgs e)
        {
            if (e.Index < 0) return;
            var g = e.Graphics;
            var item = (ItemMercado)listaMercado.Items[e.Index];
            bool selecionada = (e.State & DrawItemState.Selected) != 0;

            using (var pincel = new SolidBrush(selecionada ? CartaoHover : (e.Index % 2 == 0 ? Fundo : Visual.Linha2)))
                g.FillRectangle(pincel, e.Bounds);
            if (selecionada)
                using (var barra = new SolidBrush(Ouro))
                    g.FillRectangle(barra, e.Bounds.X, e.Bounds.Y, 4, e.Bounds.Height);
            using (var linha = new Pen(Divisor, 1f))
                g.DrawLine(linha, e.Bounds.X, e.Bounds.Bottom - 1, e.Bounds.Right, e.Bounds.Bottom - 1);

            const TextFormatFlags corta = TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding | TextFormatFlags.SingleLine;
            int x = e.Bounds.X + 16;
            int direita = e.Bounds.Right - 16;

            string indicador;
            Color corIndicador;
            double base_ = item.Normal;
            string quanto = base_ > 0 ? " " + Math.Round(Math.Abs(item.Ultimo - base_) * 100 / base_) + "%" : "";
            if (base_ <= 0)
            {
                indicador = "1º dia anotado";
                corIndicador = Fraco;
            }
            else if (item.Fora)
            {
                indicador = "\u26A0 fora do normal" + quanto + (item.Ultimo > base_ ? " acima" : " abaixo");
                corIndicador = Vermelho;
            }
            else if (Math.Abs(item.Ultimo - base_) <= base_ * 0.005)
            {
                indicador = "= normal";
                corIndicador = Fraco;
            }
            else if (item.Ultimo < base_)
            {
                indicador = "\u25BC" + quanto + " abaixo";
                corIndicador = Verde;
            }
            else
            {
                indicador = "\u25B2" + quanto + " acima";
                corIndicador = Ouro;
            }
            int wSelo = Visual.Selo(g, indicador, Visual.F("Segoe UI Symbol", 8.25f, FontStyle.Bold), corIndicador, direita, e.Bounds.Y + 33, 20);

            string ultimoStr = FormatarGp(item.Ultimo) + " gp";
            TextRenderer.DrawText(g, ultimoStr, Visual.F(11f, FontStyle.Bold),
                new Rectangle(direita - 200, e.Bounds.Y + 6, 200, 22), Ouro, TextFormatFlags.Right | TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding);

            int larguraEsq = Math.Max(80, direita - 330 - x);
            TextRenderer.DrawText(g, item.Nome, FontMercadoNome,
                new Rectangle(x, e.Bounds.Y + 8, larguraEsq, 20), Texto, corta);

            // risquinhos dos últimos dias, à esquerda do preço
            if (item.Historico.Count > 1)
            {
                double menor = double.MaxValue, maior = 0;
                foreach (double p in item.Historico) { menor = Math.Min(menor, p); maior = Math.Max(maior, p); }
                for (int i = 0; i < item.Historico.Count; i++)
                {
                    int h = maior > menor ? 4 + (int)(18 * (item.Historico[i] - menor) / (maior - menor)) : 12;
                    using (var b = new SolidBrush(i == item.Historico.Count - 1 ? corIndicador : Borda))
                        g.FillRectangle(b, direita - 320 + i * 7, e.Bounds.Y + 30 - h, 5, h);
                }
            }

            string detalhe = "Normal " + (item.Normal > 0 ? FormatarGp(item.Normal) : "?") +
                             "  ·  Mín " + FormatarGp(item.Min) +
                             "  ·  Máx " + FormatarGp(item.Max) +
                             "  ·  " + item.Amostras + (item.Amostras == 1 ? " amostra" : " amostras");
            TextRenderer.DrawText(g, detalhe, FontMercadoDetalhe,
                new Rectangle(x, e.Bounds.Y + 36, Math.Max(80, direita - wSelo - 16 - x), 18), Fraco, corta);
        }

        static string FormatarGp(double valor)
        {
            long arredondado = (long)Math.Round(valor);
            bool negativo = arredondado < 0;
            string s = Math.Abs(arredondado).ToString("#,0", CultureInfo.InvariantCulture).Replace(",", ".");
            return negativo ? "-" + s : s;
        }

        static string LerString(Dictionary<string, object> d, params string[] chaves)
        {
            if (d == null) return "";
            for (int i = 0; i < chaves.Length; i++)
            {
                object v;
                if (d.TryGetValue(chaves[i], out v) && v != null)
                    return v.ToString();
            }
            return "";
        }

        static IEnumerable LerLista(Dictionary<string, object> d, string chave)
        {
            if (d == null) return null;
            object v;
            if (d.TryGetValue(chave, out v))
                return v as IEnumerable;
            return null;
        }

        static bool LerDouble(Dictionary<string, object> d, out double valor, params string[] chaves)
        {
            valor = 0;
            if (d == null) return false;
            for (int i = 0; i < chaves.Length; i++)
            {
                object v;
                if (d.TryGetValue(chaves[i], out v) && v != null)
                {
                    try
                    {
                        valor = Convert.ToDouble(v, CultureInfo.InvariantCulture);
                        return true;
                    }
                    catch (Exception) { }
                }
            }
            return false;
        }

        static int LerInt(Dictionary<string, object> d, params string[] chaves)
        {
            if (d == null) return 0;
            for (int i = 0; i < chaves.Length; i++)
            {
                object v;
                if (d.TryGetValue(chaves[i], out v) && v != null)
                {
                    try { return Convert.ToInt32(v, CultureInfo.InvariantCulture); }
                    catch (Exception) { }
                }
            }
            return 0;
        }

        public static void MostrarTexto(IWin32Window dono, string titulo, string subtitulo, string conteudo)
        {
            using (var janela = new Form())
            {
                janela.Text = string.IsNullOrEmpty(titulo) ? "Detalhes" : titulo;
                janela.StartPosition = dono != null ? FormStartPosition.CenterParent : FormStartPosition.CenterScreen;
                janela.FormBorderStyle = FormBorderStyle.FixedDialog;
                janela.MaximizeBox = false;
                janela.MinimizeBox = false;
                janela.ClientSize = new Size(520, 340);
                janela.BackColor = Cartao;
                janela.ForeColor = Texto;
                janela.Font = new Font("Segoe UI", 9f);

                var lblTitulo = new Label
                {
                    Text = titulo ?? "",
                    Location = new Point(16, 12),
                    Size = new Size(488, 24),
                    ForeColor = Ouro,
                    Font = new Font("Segoe UI", 12f, FontStyle.Bold),
                    AutoEllipsis = true,
                    UseMnemonic = false
                };
                janela.Controls.Add(lblTitulo);

                bool temSub = !string.IsNullOrEmpty(subtitulo);
                if (temSub)
                {
                    var lblSub = new Label
                    {
                        Text = subtitulo,
                        Location = new Point(16, 38),
                        Size = new Size(488, 20),
                        ForeColor = Fraco,
                        AutoEllipsis = true,
                        UseMnemonic = false
                    };
                    janela.Controls.Add(lblSub);
                }

                int topoCaixa = temSub ? 64 : 44;
                int alturaCaixa = 282 - topoCaixa;
                var caixa = CriarCaixaBorda(janela, 16, topoCaixa, 488, alturaCaixa);
                caixa.Padding = new Padding(8);

                var txt = new TextBox
                {
                    Dock = DockStyle.Fill,
                    Multiline = true,
                    ReadOnly = true,
                    BorderStyle = BorderStyle.None,
                    ScrollBars = ScrollBars.Vertical,
                    BackColor = Fundo,
                    ForeColor = Texto,
                    Font = FontTexto,
                    Text = (conteudo ?? "").Replace("\r\n", "\n").Replace("\n", "\r\n")
                };
                txt.SelectionStart = 0;
                txt.SelectionLength = 0;
                caixa.Controls.Add(txt);

                var ok = BotaoAcao("OK", 404, 294, 100, 32);
                ok.DialogResult = DialogResult.OK;
                janela.Controls.Add(ok);
                janela.AcceptButton = ok;
                janela.CancelButton = ok;

                if (dono != null) janela.ShowDialog(dono);
                else janela.ShowDialog();
            }
        }
    }
}
