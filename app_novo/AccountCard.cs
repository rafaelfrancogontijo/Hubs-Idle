using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace HunteraHub { public class AccountCard : Control {
    static readonly Font FontGrande = new Font("Segoe UI", 12f, FontStyle.Bold);
    static readonly Font FontMedia = new Font("Segoe UI", 9.75f, FontStyle.Bold);
    static readonly Font FontMiuda = new Font("Segoe UI", 8f, FontStyle.Regular);

    public string Title;
    public Color Accent;
    public bool Selected;
    public string Status = "Sem dados";
    public bool Online;
    public double Load = -1;
    public int Level;
    public new string Right = "";

    private bool _isHover;
    private int _ultimoLevel;

    public AccountCard(string title, Color accent) {
        Title = title;
        Accent = accent;
        Size = new Size(246, 66);
        Margin = new Padding(0, 0, 0, 6);
        Cursor = Cursors.Hand;
        DoubleBuffered = true;
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.ResizeRedraw, true);
    }

    public void Update(string status, bool online, double load, string right) {
        double novoLoad = load < 0 ? -1 : Math.Max(0, Math.Min(1, load));
        if (Status == status && Online == online && Math.Abs(Load - novoLoad) <= 0.001 && Right == right && Level == _ultimoLevel)
            return;
        Status = status;
        Online = online;
        Load = novoLoad;
        Right = right;
        _ultimoLevel = Level;
        Invalidate();
    }

    protected override void OnMouseEnter(EventArgs e) {
        base.OnMouseEnter(e);
        _isHover = true;
        Invalidate();
    }

    protected override void OnMouseLeave(EventArgs e) {
        base.OnMouseLeave(e);
        _isHover = false;
        Invalidate();
    }

    protected override void OnPaint(PaintEventArgs e) {
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;
        g.Clear(Color.FromArgb(15, 20, 32));

        Color fundo = Selected ? Color.FromArgb(34, 46, 71) : (_isHover ? Color.FromArgb(31, 41, 64) : Color.FromArgb(23, 30, 46));
        Color borda = Selected ? Accent : (_isHover ? Color.FromArgb(54, 72, 107) : Color.FromArgb(37, 49, 74));
        Arredondado(g, fundo, new Rectangle(0, 0, Width - 1, Height - 1), 8, true, borda);
        if (Selected) {
            using (var barra = new SolidBrush(Accent))
                g.FillRectangle(barra, 2, 8, 3, Height - 16);
        }

        Arredondado(g, Color.FromArgb(50, Accent), new Rectangle(10, 14, 36, 36), 8, false, Color.Empty);
        var fraco = Color.FromArgb(150, 160, 180);
        var meio = TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter;
        if (Level > 0) {
            TextRenderer.DrawText(g, "lv", FontMiuda, new Rectangle(10, 15, 36, 13), fraco, meio);
            TextRenderer.DrawText(g, Level.ToString(), FontMedia, new Rectangle(8, 28, 40, 18), Accent, meio);
        } else {
            string inicial = string.IsNullOrEmpty(Title) ? "?" : Title.Substring(0, 1);
            TextRenderer.DrawText(g, inicial, FontGrande, new Rectangle(10, 14, 36, 36), Accent, meio);
        }

        string titulo = Title ?? "";
        string statusTexto = Status ?? "";
        string direitaTexto = Right ?? "";

        TextRenderer.DrawText(g, titulo, FontMedia, new Point(54, 7), Color.FromArgb(232, 236, 244));
        int fim = 54 + TextRenderer.MeasureText(titulo, FontMedia).Width;

        Color corPonto;
        if (!Online || statusTexto.Contains("Saiu") || statusTexto.Contains("Fora"))
            corPonto = Color.FromArgb(230, 90, 90);
        else if (direitaTexto.StartsWith("! ") || Load >= 0.85)
            corPonto = Color.FromArgb(230, 180, 80);
        else
            corPonto = Color.FromArgb(70, 200, 130);

        using (var ponto = new SolidBrush(corPonto)) g.FillEllipse(ponto, fim, 14, 7, 7);
        TextRenderer.DrawText(g, statusTexto, FontMiuda, new Rectangle(54, 29, Width - 62, 16), fraco, TextFormatFlags.EndEllipsis);
        TextRenderer.DrawText(g, direitaTexto, FontMiuda, new Rectangle(Width - 140, 9, 132, 16), fraco, TextFormatFlags.Right);

        if (Load >= 0) {
            using (var fundoBarra = new SolidBrush(Color.FromArgb(40, 50, 70))) g.FillRectangle(fundoBarra, 54, 53, Width - 64, 4);
            var cor = Load < 0.6 ? Color.FromArgb(70, 200, 130) : Load < 0.8 ? Color.FromArgb(230, 180, 80) : Color.FromArgb(230, 90, 90);
            int larguraBarra = (int)((Width - 64) * Load);
            if (larguraBarra > 0)
                using (var cheio = new SolidBrush(cor)) g.FillRectangle(cheio, 54, 53, larguraBarra, 4);
        }
    }

    void Arredondado(Graphics g, Color cor, Rectangle r, int raio, bool borda, Color corBorda) {
        using (var caminho = new GraphicsPath()) {
            caminho.AddArc(r.X, r.Y, raio, raio, 180, 90);
            caminho.AddArc(r.Right - raio, r.Y, raio, raio, 270, 90);
            caminho.AddArc(r.Right - raio, r.Bottom - raio, raio, raio, 0, 90);
            caminho.AddArc(r.X, r.Bottom - raio, raio, raio, 90, 90);
            caminho.CloseFigure();
            using (var pincel = new SolidBrush(cor)) g.FillPath(pincel, caminho);
            if (borda) using (var caneta = new Pen(corBorda, 1f)) g.DrawPath(caneta, caminho);
        }
    }
} }
