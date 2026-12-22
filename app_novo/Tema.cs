using System; using System.Collections.Generic; using System.Drawing; using System.Runtime.InteropServices; using System.Windows.Forms;
namespace HunteraHub
{
    // Barra de título escura em todas as janelas do Hub (dono, 21/12: sem a barra branca com o X).
    // Windows 11: a própria barra do sistema é pintada; no Windows 10 fica o modo escuro simples.
    public static class Tema
    {
        [DllImport("dwmapi.dll")]
        static extern int DwmSetWindowAttribute(IntPtr janela, int atributo, ref int valor, int tamanho);

        [DllImport("user32.dll")]
        static extern bool SetWindowPos(IntPtr janela, IntPtr depois, int x, int y, int w, int h, uint opcoes);

        static readonly HashSet<IntPtr> feitas = new HashSet<IntPtr>();

        static void Atributo(IntPtr h, int a, int v) { try { DwmSetWindowAttribute(h, a, ref v, 4); } catch (Exception) { } }
        static int Cor(Color c) { return c.R | (c.G << 8) | (c.B << 16); }

        public static void Escurecer(Form f)
        {
            if (f == null || !f.IsHandleCreated || !feitas.Add(f.Handle)) return;
            IntPtr h = f.Handle;
            f.HandleDestroyed += delegate { feitas.Remove(h); };
            Atributo(h, 20, 1);                        // modo escuro
            Atributo(h, 35, Cor(Visual.Painel));       // cor da barra
            Atributo(h, 36, Cor(Visual.Texto));        // cor do título
            Atributo(h, 34, Cor(Visual.Borda));        // cor da borda
            SetWindowPos(h, IntPtr.Zero, 0, 0, 0, 0, 0x37);    // manda o Windows repintar a barra (sem mover nem ativar)
        }

        // Pega qualquer janela que abrir, sem precisar lembrar de chamar em cada uma.
        public static void Ligar()
        {
            Application.Idle += delegate { for (int i = 0; i < Application.OpenForms.Count; i++) Escurecer(Application.OpenForms[i]); };
        }
    }

    // Substitui o MessageBox do Windows (que é branco) com os mesmos parâmetros.
    public static class Aviso
    {
        public static DialogResult Show(string texto) { return Show(null, texto, "Hubs Idle", MessageBoxButtons.OK, MessageBoxIcon.None); }
        public static DialogResult Show(IWin32Window dono, string texto) { return Show(dono, texto, "Hubs Idle", MessageBoxButtons.OK, MessageBoxIcon.None); }
        public static DialogResult Show(IWin32Window dono, string texto, string titulo) { return Show(dono, texto, titulo, MessageBoxButtons.OK, MessageBoxIcon.None); }
        public static DialogResult Show(string texto, string titulo, MessageBoxButtons botoes) { return Show(null, texto, titulo, botoes, MessageBoxIcon.None); }
        public static DialogResult Show(string texto, string titulo, MessageBoxButtons botoes, MessageBoxIcon icone) { return Show(null, texto, titulo, botoes, icone); }
        public static DialogResult Show(IWin32Window dono, string texto, string titulo, MessageBoxButtons botoes) { return Show(dono, texto, titulo, botoes, MessageBoxIcon.None); }

        public static DialogResult Show(IWin32Window dono, string texto, string titulo, MessageBoxButtons botoes, MessageBoxIcon icone)
        {
            return Show(dono, texto, titulo, botoes, icone, MessageBoxDefaultButton.Button1);
        }

        public static DialogResult Show(IWin32Window dono, string texto, string titulo, MessageBoxButtons botoes, MessageBoxIcon icone, MessageBoxDefaultButton padrao)
        {
            using (var f = new Form())
            {
                f.Text = titulo; f.FormBorderStyle = FormBorderStyle.FixedDialog; f.MaximizeBox = false; f.MinimizeBox = false; f.ShowInTaskbar = false;
                f.StartPosition = dono == null ? FormStartPosition.CenterScreen : FormStartPosition.CenterParent;
                f.BackColor = Visual.Painel; f.ForeColor = Visual.Texto; f.Font = Visual.F(9.75f, FontStyle.Regular);
                Size t = TextRenderer.MeasureText(texto, f.Font, new Size(440, 0), TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix);
                f.ClientSize = new Size(Math.Max(360, t.Width + 48), t.Height + 100);
                f.Controls.Add(new Label { Text = texto, Location = new Point(24, 22), Size = new Size(f.ClientSize.Width - 48, t.Height + 8), UseMnemonic = false });
                string[] nomes; DialogResult[] res;
                if (botoes == MessageBoxButtons.YesNo) { nomes = new[] { "Sim", "Não" }; res = new[] { DialogResult.Yes, DialogResult.No }; }
                else if (botoes == MessageBoxButtons.YesNoCancel) { nomes = new[] { "Sim", "Não", "Cancelar" }; res = new[] { DialogResult.Yes, DialogResult.No, DialogResult.Cancel }; }
                else { nomes = new[] { "OK" }; res = new[] { DialogResult.OK }; }
                int x = f.ClientSize.Width - 20 - nomes.Length * 108;
                for (int i = 0; i < nomes.Length; i++)
                {
                    var b = new BotaoHub { Text = nomes[i], Size = new Size(100, 34), Location = new Point(x + i * 108, f.ClientSize.Height - 52),
                        DialogResult = res[i], Primario = i == 0, Tom = i == 0 ? Visual.Verde : Visual.Azul };
                    f.Controls.Add(b);
                    if (i == (padrao == MessageBoxDefaultButton.Button2 ? 1 : 0)) { f.AcceptButton = b; f.ActiveControl = b; }
                    if (i == nomes.Length - 1) f.CancelButton = b;
                }
                var r = dono == null ? f.ShowDialog() : f.ShowDialog(dono);
                if (r == DialogResult.Cancel && botoes == MessageBoxButtons.YesNo) r = DialogResult.No;
                return r;
            }
        }
    }
}
