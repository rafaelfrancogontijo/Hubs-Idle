using System; using System.Collections.Generic; using System.Diagnostics; using System.Drawing; using System.Drawing.Drawing2D;
using System.Drawing.Imaging; using System.IO; using System.Text; using System.Text.RegularExpressions; using System.Windows.Forms;
using System.Web.Script.Serialization;
namespace HunteraHub
{
    // Desenho do jogo (item, monstro, boss): os quadros do GIF ficam na memória e o quadro da vez sai do relógio,
    // então serve tanto para listas desenhadas à mão quanto para quadrinhos soltos.
    public class Desenho
    {
        readonly List<Bitmap> quadros = new List<Bitmap>();
        readonly List<int> tempos = new List<int>();
        int total;
        internal DateTime gravado;
        public bool Animado { get { return quadros.Count > 1; } }

        public static Desenho Ler(string caminho)
        {
            var d = new Desenho();
            using (var mem = new MemoryStream(File.ReadAllBytes(caminho)))
            using (var img = Image.FromStream(mem))
            {
                var dim = new FrameDimension(img.FrameDimensionsList[0]);
                int n = img.GetFrameCount(dim);
                byte[] atrasos = null;
                if (n > 1) try { atrasos = img.GetPropertyItem(0x5100).Value; } catch (Exception) { }
                for (int i = 0; i < n; i++)
                {
                    img.SelectActiveFrame(dim, i);
                    d.quadros.Add(new Bitmap(img));
                    int ms = atrasos != null && atrasos.Length >= 4 * (i + 1) ? BitConverter.ToInt32(atrasos, 4 * i) * 10 : 100;
                    d.tempos.Add(Math.Max(40, ms)); d.total += Math.Max(40, ms);
                }
            }
            return d;
        }

        public void Desenhar(Graphics g, Rectangle onde)
        {
            if (quadros.Count == 0) return;
            int i = 0;
            if (quadros.Count > 1)
            {
                int t = (Environment.TickCount & int.MaxValue) % total;
                while (i < tempos.Count - 1 && t >= tempos[i]) { t -= tempos[i]; i++; }
            }
            var q = quadros[i];
            double escala = Math.Min(onde.Width / (double)q.Width, onde.Height / (double)q.Height);
            int w = (int)(q.Width * escala), h = (int)(q.Height * escala);
            var antes = g.InterpolationMode; var meio = g.PixelOffsetMode;
            g.InterpolationMode = InterpolationMode.NearestNeighbor; g.PixelOffsetMode = PixelOffsetMode.Half;
            g.DrawImage(q, new Rectangle(onde.X + (onde.Width - w) / 2, onde.Y + (onde.Height - h) / 2, w, h));
            g.InterpolationMode = antes; g.PixelOffsetMode = meio;
        }
    }

    public static class Figuras
    {
        static Dictionary<string, object> monstros;

        // Desenho de uma caçada na lista: o do jogo; quando vem em branco, o do primeiro monstro dela
        public static Image DaCacada(string raiz, object base64, string primeiroMonstro)
        {
            var s = base64 as string;
            if (s == null || s.Length < 800)
            {
                s = null;
                try
                {
                    if (monstros == null)
                        monstros = new System.Web.Script.Serialization.JavaScriptSerializer { MaxJsonLength = int.MaxValue }
                            .Deserialize<Dictionary<string, object>>(File.ReadAllText(Path.Combine(raiz, "conhecimento", "monstros.json"), System.Text.Encoding.UTF8));
                    object v;
                    if (primeiroMonstro != null && monstros.TryGetValue(primeiroMonstro, out v))
                    {
                        var d = v as Dictionary<string, object>;
                        if (d != null && d.ContainsKey("figura")) s = d["figura"] as string;
                    }
                }
                catch (Exception) { }
            }
            if (string.IsNullOrEmpty(s)) return null;
            try { return Image.FromStream(new MemoryStream(Convert.FromBase64String(s))); }
            catch (Exception) { return null; }
        }

        static readonly Dictionary<string, Desenho> lidos = new Dictionary<string, Desenho>(StringComparer.OrdinalIgnoreCase);

        public static Desenho De(string caminho)
        {
            if (string.IsNullOrEmpty(caminho)) return null;
            Desenho d;
            if (!File.Exists(caminho)) return null;
            DateTime gravado = File.GetLastWriteTimeUtc(caminho);
            if (lidos.TryGetValue(caminho, out d) && d.gravado == gravado) return d;
            // o bot pode estar gravando o arquivo agora: se falhar, tenta de novo na próxima pintura
            try { d = Desenho.Ler(caminho); } catch (Exception) { return null; }
            d.gravado = gravado; lidos[caminho] = d;
            return d;
        }

        // o mesmo nome de arquivo que o bot usa (painel.icone_de)
        public static Desenho Item(string raiz, string nome)
        {
            string slug = Regex.Replace((nome ?? "").ToLowerInvariant(), "[^a-z0-9]+", "_").Trim('_');
            if (slug.Length == 0) return null;
            return De(Path.Combine(raiz, "conhecimento", "icones_anim", slug + ".gif")) ?? De(Path.Combine(raiz, "conhecimento", "icones", slug + ".png"));
        }

        // o movimento que o bot gravou na tela do jogo (lutas.figura_animada); null enquanto não houver
        public static Desenho Monstro(string raiz, string nome)
        {
            string slug = Regex.Replace((nome ?? "").ToLowerInvariant(), "[^a-z0-9]+", "_").Trim('_');
            return slug.Length == 0 ? null : De(Path.Combine(raiz, "conhecimento", "figuras_animadas", slug + ".gif"));
        }

        // redesenha o controle enquanto ele estiver aberto (só quando a janela está na tela)
        public static void Animar(Control c)
        {
            var t = new Timer { Interval = 100 };
            t.Tick += delegate { if (c.Visible) { var f = c.FindForm(); if (f != null && f.WindowState != FormWindowState.Minimized) c.Invalidate(); } };
            c.Disposed += delegate { t.Stop(); t.Dispose(); };
            t.Start();
        }
    }

    // Arquivos do bot que as janelas leem e gravam, e a chamada aos programas em Python
    public static class Bot
    {
        // outra party tem party.json na pasta dela: a janela mostra só os personagens que ela tem
        public static string[] Time(string raiz)
        {
            var todos = new[] { "EK", "RP", "ED", "MS" };
            var contas = Dic(Ler(System.IO.Path.Combine(raiz, "party.json")), "contas");
            if (contas.Count == 0) return todos;
            return System.Array.FindAll(todos, c => contas.ContainsKey(c));
        }

        public static JavaScriptSerializer Js() { return new JavaScriptSerializer { MaxJsonLength = int.MaxValue }; }

        public static Dictionary<string, object> Ler(string caminho)
        {
            try { return Js().DeserializeObject(File.ReadAllText(caminho, Encoding.UTF8)) as Dictionary<string, object> ?? new Dictionary<string, object>(); }
            catch (Exception) { return new Dictionary<string, object>(); }
        }

        public static void Gravar(string caminho, object dados)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(caminho));
            string tmp = caminho + ".hub.tmp";
            File.WriteAllText(tmp, Js().Serialize(dados), new UTF8Encoding(false));
            if (File.Exists(caminho)) File.Replace(tmp, caminho, caminho + ".bak"); else File.Move(tmp, caminho);
        }

        public static Dictionary<string, object> Dic(Dictionary<string, object> d, string chave)
        {
            object o; var r = d != null && d.TryGetValue(chave, out o) ? o as Dictionary<string, object> : null;
            return r ?? new Dictionary<string, object>();
        }
        public static object[] Lista(Dictionary<string, object> d, string chave)
        {
            object o; var r = d != null && d.TryGetValue(chave, out o) ? o as object[] : null;
            return r ?? new object[0];
        }
        public static string Txt(Dictionary<string, object> d, string chave)
        {
            object o; return d != null && d.TryGetValue(chave, out o) && o != null ? o.ToString() : "";
        }

        // roda um programa do bot e devolve "" se deu certo, ou o que ele reclamou
        public static string Python(string raiz, string argumentos, int espera)
        {
            try
            {
                string python = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Programs\Python\Python313\python.exe");
                if (!File.Exists(python)) python = "python.exe";
                var p = new ProcessStartInfo(python, argumentos) { WorkingDirectory = raiz, UseShellExecute = false, CreateNoWindow = true, RedirectStandardError = true };
                p.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
                p.StandardErrorEncoding = Encoding.UTF8;
                using (var proc = Process.Start(p))
                {
                    var erro = proc.StandardError.ReadToEndAsync();
                    if (!proc.WaitForExit(espera)) return "demorou demais";
                    return proc.ExitCode == 0 ? "" : erro.Result.Trim();
                }
            }
            catch (Exception ex) { return ex.Message; }
        }
    }
}
