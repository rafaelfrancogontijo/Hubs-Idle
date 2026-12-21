using System; using System.Collections.Generic; using System.Drawing; using System.Drawing.Drawing2D;
using System.IO; using System.Linq; using System.Text; using System.Web.Script.Serialization; using System.Windows.Forms;
namespace HunteraHub
{
    // Bloco da lateral: cabeçalho com alça (arrastar para mudar a ordem, como as janelas do Tibia) e corpo que recolhe com um clique.
    public class BlocoHub : Panel
    {
        public const int Cab = 28;
        public readonly string Chave, Titulo;
        public readonly FlowLayoutPanel Corpo;
        public event EventHandler Mudou;
        bool aberto = true, pressionado, arrastando, sobre;
        Point inicio;

        static readonly Color Fundo = Color.FromArgb(24, 32, 50), Cabeca = Color.FromArgb(31, 41, 66), CabecaSobre = Color.FromArgb(38, 50, 80),
            Borda = Color.FromArgb(46, 60, 88), Ouro = Color.FromArgb(230, 180, 80), Fraco = Color.FromArgb(150, 160, 180);

        public BlocoHub(string titulo, string chave, int largura)
        {
            Titulo = titulo; Chave = chave;
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
            BackColor = Fundo;
            Margin = new Padding(0, 0, 0, 8);
            MinimumSize = new Size(largura, Cab);
            MaximumSize = new Size(largura, 0);
            AutoSize = false;     // altura calculada na hora (AutoSize encolhia por um instante e os blocos de baixo subiam por cima)
            Height = Cab;
            Corpo = new FlowLayoutPanel
            {
                FlowDirection = FlowDirection.TopDown, WrapContents = false, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink,
                Location = new Point(1, Cab), Padding = new Padding(6, 4, 0, 4), Margin = new Padding(0), BackColor = Color.Transparent
            };
            Controls.Add(Corpo);
            Corpo.SizeChanged += delegate { Acertar(); };
            Corpo.VisibleChanged += delegate { Acertar(); };
        }

        void Acertar()
        {
            int h = aberto ? Cab + Corpo.Height + 1 : Cab;
            if (h != Height) Height = h;
        }

        public bool Aberto
        {
            get { return aberto; }
            set { aberto = value; Corpo.Visible = value; Acertar(); Invalidate(); }
        }

        void Avisar() { if (Mudou != null) Mudou(this, EventArgs.Empty); }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.Clear(Fundo);
            var cab = new Rectangle(0, 0, Width - 1, Cab - 1);
            using (var p = new SolidBrush(arrastando ? Color.FromArgb(52, 66, 100) : sobre ? CabecaSobre : Cabeca)) g.FillRectangle(p, cab);
            if (arrastando) using (var p = new SolidBrush(Ouro)) g.FillRectangle(p, 0, 0, 3, Height);
            using (var p = new Pen(arrastando ? Ouro : Borda)) g.DrawRectangle(p, 0, 0, Width - 1, Height - 1);
            // alça: duas colunas de três pontos
            using (var p = new SolidBrush(sobre || arrastando ? Ouro : Fraco))
                for (int c = 0; c < 2; c++) for (int l = 0; l < 3; l++) g.FillEllipse(p, 9 + c * 5, 8 + l * 5, 3, 3);
            TextRenderer.DrawText(g, Titulo, new Font("Segoe UI", 8f, FontStyle.Bold), new Rectangle(26, 0, Width - 56, Cab), Ouro,
                TextFormatFlags.VerticalCenter | TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis | TextFormatFlags.SingleLine);
            TextRenderer.DrawText(g, aberto ? "▾" : "▸", new Font("Segoe UI Symbol", 9f), new Rectangle(Width - 28, 0, 22, Cab), Fraco,
                TextFormatFlags.VerticalCenter | TextFormatFlags.HorizontalCenter | TextFormatFlags.NoPadding);
        }

        protected override void OnMouseEnter(EventArgs e) { sobre = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { if (!arrastando) { sobre = false; Invalidate(); } base.OnMouseLeave(e); }

        protected override void OnMouseDown(MouseEventArgs e)
        {
            base.OnMouseDown(e);
            if (e.Button != MouseButtons.Left || e.Y >= Cab) return;
            pressionado = true; inicio = e.Location;
        }

        protected override void OnMouseMove(MouseEventArgs e)
        {
            base.OnMouseMove(e);
            Cursor = e.Y < Cab ? (arrastando ? Cursors.SizeAll : Cursors.Hand) : Cursors.Default;
            if (!pressionado) return;
            if (!arrastando)
            {
                if (Math.Abs(e.Y - inicio.Y) < 5 && Math.Abs(e.X - inicio.X) < 5) return;
                arrastando = true; Invalidate();
            }
            Reordenar();
        }

        // o bloco acompanha o cursor: passou do meio do vizinho, troca de lugar
        void Reordenar()
        {
            if (Parent == null) return;
            int y = Parent.PointToClient(Cursor.Position).Y;
            var irmaos = Parent.Controls.OfType<BlocoHub>().Where(b => b != this).OrderBy(b => b.Top).ToList();
            int desejado = irmaos.Count(b => b.Top + b.Height / 2 < y);
            int atual = irmaos.Count(b => b.Top < Top);
            if (desejado == atual || irmaos.Count == 0) return;
            // descendo: fica logo depois do último irmão que passou; subindo: logo antes do irmão que vai ficar abaixo
            var alvo = desejado > atual ? irmaos[desejado - 1] : irmaos[desejado];
            Parent.Controls.SetChildIndex(this, Parent.Controls.GetChildIndex(alvo));
        }

        protected override void OnMouseUp(MouseEventArgs e)
        {
            base.OnMouseUp(e);
            bool foiArrasto = arrastando, foiClique = pressionado && !arrastando;
            pressionado = false; arrastando = false;
            Invalidate();
            if (foiClique && e.Y < Cab) Aberto = !aberto;
            if (foiArrasto || foiClique) Avisar();
        }

        // ---------- ordem e recolhidos, guardados entre uma abertura e outra ----------
        public static void Salvar(string arquivo, Control pai)
        {
            try
            {
                var blocos = pai.Controls.OfType<BlocoHub>().OrderBy(b => pai.Controls.GetChildIndex(b)).ToList();
                var dados = new Dictionary<string, object>
                {
                    { "ordem", blocos.Select(b => b.Chave).Cast<object>().ToArray() },
                    { "recolhidos", blocos.Where(b => !b.Aberto).Select(b => b.Chave).Cast<object>().ToArray() }
                };
                File.WriteAllText(arquivo, new JavaScriptSerializer().Serialize(dados), new UTF8Encoding(false));
            }
            catch (Exception) { }
        }

        public static void Aplicar(string arquivo, Control pai, ICollection<string> recolhidosPadrao)
        {
            var blocos = pai.Controls.OfType<BlocoHub>().OrderBy(b => pai.Controls.GetChildIndex(b)).ToList();
            if (blocos.Count == 0) return;
            string[] ordem = new string[0], recolhidos = recolhidosPadrao.ToArray();
            bool salvo = false;
            try
            {
                var d = new JavaScriptSerializer().DeserializeObject(File.ReadAllText(arquivo, Encoding.UTF8)) as Dictionary<string, object>;
                if (d != null)
                {
                    ordem = ((object[])d["ordem"]).Cast<string>().ToArray();
                    recolhidos = ((object[])d["recolhidos"]).Cast<string>().ToArray();
                    salvo = true;
                }
            }
            catch (Exception) { }
            int primeiro = blocos.Min(b => pai.Controls.GetChildIndex(b));
            int pos = primeiro;
            // bloco novo (que não estava na ordem salva) entra no topo, na ordem em que foi criado
            foreach (var b in blocos.Where(x => !ordem.Contains(x.Chave))) pai.Controls.SetChildIndex(b, pos++);
            foreach (var chave in ordem)
            {
                var b = blocos.FirstOrDefault(x => x.Chave == chave);
                if (b == null) continue;
                pai.Controls.SetChildIndex(b, pos++);
            }
            foreach (var b in blocos) b.Aberto = !recolhidos.Contains(b.Chave);
            if (!salvo) return;
        }
    }
}
namespace HunteraHub
{
    // Painéis que desenham tudo de uma vez (WS_EX_COMPOSITED): sem aquele piscar de blocos cortados ao atualizar a lateral.
    public class FluxoSuave : System.Windows.Forms.FlowLayoutPanel
    {
        public FluxoSuave() { DoubleBuffered = true; }
        protected override System.Windows.Forms.CreateParams CreateParams { get { var cp = base.CreateParams; cp.ExStyle |= 0x02000000; return cp; } }
    }
    public class PainelSuave : System.Windows.Forms.Panel
    {
        public PainelSuave() { DoubleBuffered = true; }
        protected override System.Windows.Forms.CreateParams CreateParams { get { var cp = base.CreateParams; cp.ExStyle |= 0x02000000; return cp; } }
    }
    public static class Redesenho
    {
        [System.Runtime.InteropServices.DllImport("user32.dll")] static extern int SendMessage(System.IntPtr h, int m, int w, int l);
        public static void Parar(System.Windows.Forms.Control c) { SendMessage(c.Handle, 0x000B, 0, 0); }
        public static void Voltar(System.Windows.Forms.Control c) { SendMessage(c.Handle, 0x000B, 1, 0); c.Invalidate(); }
    }
}
