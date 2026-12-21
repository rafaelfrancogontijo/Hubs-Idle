using System; using System.Drawing; using System.IO; using System.Text; using System.Windows.Forms;
namespace HunteraHub
{
    // Caixa de anotações do dono: grava em feedback.md (na pasta do bot). Depois é só pedir "olhe o feedback".
    public class FeedbackDialog : Form
    {
        public FeedbackDialog(string raiz)
        {
            string arq = Path.Combine(raiz, "feedback.md");
            Text = "Feedback e pequenas correções";
            StartPosition = FormStartPosition.CenterParent;
            FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; MinimizeBox = false; ShowInTaskbar = false;
            ClientSize = new Size(520, 470);
            BackColor = Color.FromArgb(16, 22, 38); ForeColor = Color.FromArgb(226, 232, 244);
            var tipo = new ComboBox { Left = 14, Top = 14, Width = 140, DropDownStyle = ComboBoxStyle.DropDownList, FlatStyle = FlatStyle.Flat };
            tipo.Items.AddRange(new object[] { "Ajuste", "Erro", "Ideia" }); tipo.SelectedIndex = 0;
            var texto = new TextBox { Left = 14, Top = 46, Width = 492, Height = 120, Multiline = true, ScrollBars = ScrollBars.Vertical,
                BackColor = Color.FromArgb(10, 14, 26), ForeColor = Color.FromArgb(226, 232, 244), BorderStyle = BorderStyle.FixedSingle };
            var salvar = new Button { Text = "Anotar", Left = 406, Top = 174, Width = 100, Height = 30, FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(232, 177, 74), ForeColor = Color.FromArgb(16, 22, 38) };
            var lista = new TextBox { Left = 14, Top = 214, Width = 492, Height = 244, Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical,
                BackColor = Color.FromArgb(10, 14, 26), ForeColor = Color.FromArgb(160, 172, 196), BorderStyle = BorderStyle.FixedSingle };
            Action recarregar = delegate { try { lista.Text = File.Exists(arq) ? File.ReadAllText(arq, Encoding.UTF8).Replace("\n", "\r\n") : "Nada anotado ainda."; lista.SelectionStart = lista.Text.Length; lista.ScrollToCaret(); } catch (Exception) { } };
            salvar.Click += delegate
            {
                var t = texto.Text.Trim();
                if (t.Length == 0) return;
                File.AppendAllText(arq, "- [ ] " + DateTime.Now.ToString("dd/MM HH:mm") + " · " + tipo.Text + ": " + t.Replace("\r\n", " ").Replace("\n", " ") + "\n", new UTF8Encoding(false));
                texto.Clear(); recarregar();
            };
            Controls.Add(tipo); Controls.Add(texto); Controls.Add(salvar); Controls.Add(lista);
            recarregar();
        }
    }
}
namespace HunteraHub
{

    public class ImbuementsDialog : Form
    {
        public ImbuementsDialog(string raiz, System.Collections.Generic.IEnumerable<string> contas)
        {
            string arq = Path.Combine(raiz, "conhecimento", "imbuements.json");
            var estado = new System.Collections.Generic.Dictionary<string, object>();
            try { estado = new System.Web.Script.Serialization.JavaScriptSerializer().Deserialize<System.Collections.Generic.Dictionary<string, object>>(File.ReadAllText(arq, Encoding.UTF8)); } catch (Exception) { }
            Text = "Imbuements"; StartPosition = FormStartPosition.CenterParent; FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false; MinimizeBox = false; ShowInTaskbar = false;
            BackColor = Color.FromArgb(16, 22, 38); ForeColor = Color.FromArgb(226, 232, 244);
            var caixas = new System.Collections.Generic.Dictionary<string, CheckBox>();
            int y = 40;
            var aviso = new Label { Left = 14, Top = 12, Width = 330, Height = 24, Text = "Marque quem deve fazer imbuements (gasta gold):" };
            Controls.Add(aviso);
            foreach (var c in contas)
            {
                bool liga = !estado.ContainsKey(c) || Convert.ToBoolean(estado[c]);
                var cb = new CheckBox { Left = 20, Top = y, Width = 300, Text = c, Checked = liga };
                caixas[c] = cb; Controls.Add(cb); y += 28;
            }
            var ok = new Button { Text = "Salvar", Left = 244, Top = y + 8, Width = 100, Height = 28, FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(232, 177, 74), ForeColor = Color.FromArgb(16, 22, 38), DialogResult = DialogResult.OK };
            Controls.Add(ok); AcceptButton = ok;
            ClientSize = new Size(360, y + 52);
            FormClosing += delegate
            {
                if (DialogResult != DialogResult.OK) return;
                foreach (var kv in caixas) estado[kv.Key] = kv.Value.Checked;
                File.WriteAllText(arq, new System.Web.Script.Serialization.JavaScriptSerializer().Serialize(estado), new UTF8Encoding(false));
            };
        }
    }
}
