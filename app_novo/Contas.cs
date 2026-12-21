using System; using System.Collections.Generic; using System.Drawing; using System.IO; using System.Text;
using System.Web.Script.Serialization; using System.Windows.Forms;
namespace HunteraHub
{
    public class Conta { public string nome; public string url; public string cor; public int fps = -1; }   // -1 = segue o geral

    public class Config {
        public List<Conta> contas = new List<Conta>();
        public int limiteMB = 2000;
        public bool recarregarCacando = false;
        public int fpsTela = 0;          // 0 = sem limite
        public bool economia = true;      // contas atrás e janela minimizada a 5 quadros por segundo
        public bool somenteAtiva = true;  // só renderiza a parte gráfica da conta ativa (ou da grade)

        public static Config Ler(string arquivo) {
            if (!File.Exists(arquivo)) return Padrao();
            try {
                string texto = File.ReadAllText(arquivo, Encoding.UTF8);
                JavaScriptSerializer serializer = new JavaScriptSerializer();
                Config config = serializer.Deserialize<Config>(texto);
                if (config.contas == null || config.contas.Count == 0) return Padrao();
                return config;
            } catch {
                return Padrao();
            }
        }

        public static Config Padrao() {
            Config c = new Config();
            string[] nomes = {"EK", "RP", "ED", "MS", "FARM"};
            string[] cores = {"#e0605a", "#e6b450", "#55c58a", "#a983f0", "#e879b0"};
            string urlPadrao = "https://huntera.com.br/game";
            for (int i = 0; i < 5; i++) {
                Conta conta = new Conta();
                conta.nome = nomes[i];
                conta.url = urlPadrao;
                conta.cor = cores[i];
                c.contas.Add(conta);
            }
            return c;
        }

        public void Salvar(string arquivo) {
            JavaScriptSerializer serializer = new JavaScriptSerializer();
            string texto = serializer.Serialize(this);
            File.WriteAllText(arquivo, texto, Encoding.UTF8);
        }
    }

    public class NovaContaDialog : Form {
        private Label lblNome;
        private TextBox txtNome;
        private Label lblEndereco;
        private TextBox txtEndereco;
        private Button btnAdicionar;
        private Button btnCancel;

        // no Huntera o nome da conta é a função (o bot se guia por ela); em outro jogo o nome é livre
        public static readonly string[] Funcoes = { "EK", "RP", "ED", "MS", "FARM" };
        private ComboBox cmbFuncao;
        private readonly List<string> usados = new List<string>();

        public string Nome { get; set; }
        public string Endereco { get; set; }

        public NovaContaDialog(IEnumerable<string> existentes) {
            usados.AddRange(existentes);
            this.Text = "Nova conta ou outro jogo";
            this.StartPosition = FormStartPosition.CenterParent;
            this.FormBorderStyle = FormBorderStyle.FixedDialog;
            this.MaximizeBox = false;
            this.MinimizeBox = false;
            this.ClientSize = new Size(380, 190);

            this.BackColor = Color.FromArgb(23, 30, 46);
            this.Font = new Font("Segoe UI", 9f);

            lblNome = new Label();
            lblNome.Text = "Nome (sem acento; pode ter espaço)";
            lblNome.Location = new Point(15, 15);
            lblNome.AutoSize = true;
            lblNome.ForeColor = Color.FromArgb(232, 236, 244);

            txtNome = new TextBox();
            txtNome.Location = new Point(15, 40);
            txtNome.Size = new Size(300, 23);
            txtNome.Font = new Font("Segoe UI", 9f);
            txtNome.ForeColor = Color.FromArgb(232, 236, 244);
            txtNome.BackColor = Color.FromArgb(15, 20, 32);

            lblEndereco = new Label();
            lblEndereco.Text = "Endereço do jogo (cole o de qualquer jogo)";
            lblEndereco.Location = new Point(15, 75);
            lblEndereco.AutoSize = true;
            lblEndereco.ForeColor = Color.FromArgb(232, 236, 244);

            txtEndereco = new TextBox();
            txtEndereco.Location = new Point(15, 100);
            txtEndereco.Size = new Size(300, 23);
            txtEndereco.Text = "https://huntera.com.br/game";
            txtEndereco.Font = new Font("Segoe UI", 9f);
            txtEndereco.ForeColor = Color.FromArgb(232, 236, 244);
            txtEndereco.BackColor = Color.FromArgb(15, 20, 32);

            btnAdicionar = new Button();
            btnAdicionar.Text = "Adicionar";
            btnAdicionar.Location = new Point(15, 140);
            btnAdicionar.Size = new Size(80, 30);
            btnAdicionar.Font = new Font("Segoe UI", 9f);
            btnAdicionar.FlatStyle = FlatStyle.Flat;
            btnAdicionar.ForeColor = Color.FromArgb(232, 236, 244);

            btnCancel = new Button();
            btnCancel.Text = "Cancelar";
            btnCancel.Location = new Point(105, 140);
            btnCancel.Size = new Size(80, 30);
            btnCancel.Font = new Font("Segoe UI", 9f);
            btnCancel.FlatStyle = FlatStyle.Flat;
            btnCancel.ForeColor = Color.FromArgb(232, 236, 244);

            cmbFuncao = new ComboBox();
            cmbFuncao.DropDownStyle = ComboBoxStyle.DropDownList;
            cmbFuncao.Location = txtNome.Location;
            cmbFuncao.Size = txtNome.Size;
            foreach (var f in Funcoes)
                if (!usados.Exists(u => string.Equals(u, f, StringComparison.OrdinalIgnoreCase))) cmbFuncao.Items.Add(f);
            if (cmbFuncao.Items.Count > 0) cmbFuncao.SelectedIndex = 0;
            txtEndereco.TextChanged += delegate { AjustarNome(); };
            this.Controls.Add(cmbFuncao);
            AjustarNome();

            this.Controls.Add(lblNome);
            this.Controls.Add(txtNome);
            this.Controls.Add(lblEndereco);
            this.Controls.Add(txtEndereco);
            this.Controls.Add(btnAdicionar);
            this.Controls.Add(btnCancel);

            btnAdicionar.Click += new EventHandler(delegate { VerificarEAdicionar(); });
            btnCancel.Click += new EventHandler(delegate { this.DialogResult = DialogResult.Cancel; this.Close(); });
            this.AcceptButton = btnAdicionar;
            this.CancelButton = btnCancel;
        }

        private static bool Huntera(string endereco) {
            Uri u;
            if (!Uri.TryCreate(endereco.Trim(), UriKind.Absolute, out u)) return false;
            var h = u.Host.ToLowerInvariant();
            return h == "huntera.com.br" || h == "www.huntera.com.br";
        }

        private void AjustarNome() {
            bool huntera = Huntera(txtEndereco.Text);
            cmbFuncao.Visible = huntera;
            txtNome.Visible = !huntera;
            lblNome.Text = !huntera ? "Nome (sem acento; pode ter espaço)"
                : cmbFuncao.Items.Count > 0 ? "Função do personagem desta conta" : "Todas as funções já têm conta: tire uma antes.";
        }

        private void VerificarEAdicionar() {
            string endereco = txtEndereco.Text.Trim();
            bool huntera = Huntera(endereco);
            if (huntera && cmbFuncao.SelectedItem == null) return;
            string nome = huntera ? (string)cmbFuncao.SelectedItem : txtNome.Text.Trim();
            if (!huntera && Array.Exists(Funcoes, f => string.Equals(f, nome, StringComparison.OrdinalIgnoreCase))) {
                MessageBox.Show(nome + " é nome de função do Huntera. Escolha outro.", "Erro", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            if (nome.Length < 1 || nome.Length > 20) {
                MessageBox.Show("O nome deve ter entre 1 e 20 caracteres.", "Erro", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            foreach (char c in nome) {
                // é também o nome da pasta do login: o WebView2 não aceita acento nem símbolos como / \ : *
                if (!(c < 128 && char.IsLetterOrDigit(c)) && c != ' ' && c != '-' && c != '_') {
                    MessageBox.Show("O caractere \"" + c + "\" não pode. Use letras sem acento, números, espaço, - ou _.", "Erro", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    return;
                }
            }

            if (!endereco.StartsWith("https://")) {
                MessageBox.Show("O endereço deve começar com https://", "Erro", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            try {
                Uri uri = new Uri(endereco);
                if (!Uri.IsWellFormedUriString(endereco, UriKind.Absolute)) {
                    MessageBox.Show("Endereço inválido.", "Erro", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    return;
                }
            } catch {
                MessageBox.Show("Endereço inválido.", "Erro", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            this.Nome = nome;
            this.Endereco = endereco;
            this.DialogResult = DialogResult.OK;
            this.Close();
        }
    }
}
