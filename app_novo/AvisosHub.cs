// Avisos do Windows, recuperação de tela travada e fechamento com o bot ligado.
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Windows.Forms;
using System.Drawing;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace HunteraHub
{
    public partial class HunteraHub
    {
        private NotifyIcon bandeja;
        private string textoAnterior;
        private bool botEstavaLigado;
        private bool paradaPedida;
        private bool fecharQuandoParar;
        private System.Windows.Forms.Timer timerFechamento;
        private readonly HashSet<WebView2> verificandoTravamento = new HashSet<WebView2>();

        public void IniciarAvisos()
        {
            bandeja = new NotifyIcon();
            bandeja.Icon = this.Icon;
            bandeja.Visible = true;
            bandeja.Text = "Hubs Idle";
        }

        public void Avisar(string titulo, string texto)
        {
            if (bandeja != null)
            {
                bandeja.ShowBalloonTip(10000, titulo, texto, ToolTipIcon.Warning);
                System.Media.SystemSounds.Exclamation.Play();
            }
        }

        public void VigiarRegistro()
        {
            try
            {
                string caminho = Path.Combine(raiz, "hunt.log");
                if (File.Exists(caminho))
                {
                    using (FileStream fs = new FileStream(caminho, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
                    {
                        if (fs.Length > 8192)
                        {
                            fs.Seek(-8192, SeekOrigin.End);
                        }
                        using (StreamReader sr = new StreamReader(fs, Encoding.UTF8))
                        {
                            string atual = sr.ReadToEnd();
                            if (fs.Length > 8192) atual = atual.Substring(atual.IndexOf('\n') + 1);   // a 1a linha vem cortada
                            List<string> novas = Regras.LinhasNovas(textoAnterior, atual);
                            foreach (string linha in novas)
                            {
                                string aviso = Regras.AvisoDaLinha(linha);
                                if (aviso != null)
                                {
                                    Avisar("Hubs Idle", aviso);
                                }
                            }
                            textoAnterior = atual;
                        }
                    }
                }
            }
            catch { }
        }

        readonly List<DateTime> religadas = new List<DateTime>();
        bool perguntando;

        // O bot esperando um OK (sem a varinha ideal ou sem espaço de imbuement): pergunta uma vez por abertura
        readonly HashSet<string> jaPerguntado = new HashSet<string>();
        public void VigiarPendencias()
        {
            if (perguntando) return;
            // cada party pede o próprio OK, no arquivo dela
            foreach (var pasta in new[] { raiz, Path.Combine(raiz, "party2") })
                if (PerguntarPendencia(pasta)) return;
        }

        bool PerguntarPendencia(string pasta)
        {
            string arq = Path.Combine(pasta, "conhecimento", "pendencias.json");
            if (!File.Exists(arq)) return false;
            foreach (var par in Bot.Ler(arq))
            {
                var d = par.Value as Dictionary<string, object>;
                if (d == null || Convert.ToBoolean(d["ok"]) || jaPerguntado.Contains(par.Key)) continue;
                jaPerguntado.Add(par.Key);
                perguntando = true;
                Avisar("O bot precisa do seu OK", Bot.Txt(d, "texto"));
                var r = Aviso.Show(this, (pasta == raiz ? "" : "Party FARM: ") + Bot.Txt(d, "texto") + "\n\nProsseguir com a caçada?", "O bot precisa do seu OK", MessageBoxButtons.YesNo);
                perguntando = false;
                if (r != DialogResult.Yes) return true;
                var dados = Bot.Ler(arq);                      // relido: o bot pode ter acrescentado outro aviso
                var item = dados.ContainsKey(par.Key) ? dados[par.Key] as Dictionary<string, object> : null;
                if (item == null) return true;
                item["ok"] = true;
                File.WriteAllText(arq, new System.Web.Script.Serialization.JavaScriptSerializer().Serialize(dados), new UTF8Encoding(false));
                File.WriteAllText(Path.Combine(pasta, "conhecimento", "cancelar_treino.flag"), "");     // se já tinha ido treinar, volta
                Anotar("Hubs Idle: você mandou prosseguir: " + Bot.Txt(d, "texto"));
                return true;
            }
            return false;
        }

        public void VigiarBot()
        {
            if (botEstavaLigado && !Ligado && !paradaPedida)
            {
                // Queda (dono, 21/12: o Windows fechou o bot travado e o grupo ficou sem despachar). Saída normal apaga o bot.pid.
                bool caiu = File.Exists(Path.Combine(raiz, "conhecimento", "bot.pid"));
                religadas.RemoveAll(q => (DateTime.Now - q).TotalHours >= 1);
                bool religar = caiu && religadas.Count < 3;          // no máximo 3 por hora: defeito fixo não fica em laço
                string msg = religar ? "O bot caiu; liguei de novo."
                                     : "O bot parou sozinho. Os personagens podem estar sem ninguém olhando.";
                Avisar("Bot caiu", msg);
                Anotar("AVISO: " + msg);
                if (religar) { religadas.Add(DateTime.Now); BeginInvoke((Action)Ligar); }
            }

            botEstavaLigado = Ligado;
            if (!Ligado)
            {
                paradaPedida = false;
            }
        }

        public void Acompanhar(WebView2 tela)
        {
            tela.CoreWebView2.ProcessFailed += async delegate (object sender, Microsoft.Web.WebView2.Core.CoreWebView2ProcessFailedEventArgs e)
            {
                int idx = telas.IndexOf(tela);
                string nome = idx >= 0 && idx < config.contas.Count ? config.contas[idx].nome : "aba";
                if (e.ProcessFailedKind == Microsoft.Web.WebView2.Core.CoreWebView2ProcessFailedKind.RenderProcessExited)
                {
                    if (usos.ContainsKey(tela)) usos[tela].pid = 0;
                    string msg = "a tela de " + nome + " fechou sozinha; recarreguei";
                    Anotar("AVISO: " + msg);
                    Avisar("Hubs Idle", msg);
                    try { tela.Reload(); } catch { }
                    return;
                }
                if (e.ProcessFailedKind == Microsoft.Web.WebView2.Core.CoreWebView2ProcessFailedKind.RenderProcessUnresponsive)
                {
                    if (verificandoTravamento.Contains(tela)) return;
                    verificandoTravamento.Add(tela);
                    try
                    {
                        await System.Threading.Tasks.Task.Delay(6000);
                        if (tela.IsDisposed || tela.CoreWebView2 == null) return;
                        var ok = await ScriptComTimeout(tela, "1", 5000);
                        if (ok != null) return;
                        if (usos.ContainsKey(tela)) usos[tela].pid = 0;
                        string msg = "a tela de " + nome + " travou; recarreguei";
                        Anotar("AVISO: " + msg);
                        Avisar("Hubs Idle", msg);
                        try { tela.Reload(); } catch { }
                    }
                    finally { verificandoTravamento.Remove(tela); }
                }
            };
        }

        public bool TratarFechamento(FormClosingEventArgs e)
        {
            if (!Ligado)
            {
                return false;
            }

            if (e.CloseReason == CloseReason.WindowsShutDown)
            {
                Pausar();
                return false;
            }

            if (fecharQuandoParar)
            {
                e.Cancel = true;
                return true;
            }

            DialogResult dr = FechamentoDialog.Perguntar(this);

            if (dr == DialogResult.Yes)
            {
                fecharQuandoParar = true;
                paradaPedida = true;
                Desligar();
                e.Cancel = true;

                timerFechamento = new System.Windows.Forms.Timer();
                timerFechamento.Interval = 2000;
                timerFechamento.Tick += delegate (object sender, EventArgs args)
                {
                    if (!Ligado)
                    {
                        timerFechamento.Stop();
                        this.Close();
                    }
                };
                timerFechamento.Start();
                return true;
            }
            else if (dr == DialogResult.No)
            {
                paradaPedida = true;
                Pausar();
                return false;
            }
            else
            {
                e.Cancel = true;
                return true;
            }
        }
    }

    // Pergunta ao fechar o Hub com o bot ligado: Yes = levar à cidade e fechar, No = fechar já, Cancel = não fechar
    public class FechamentoDialog : Form
    {
        public static DialogResult Perguntar(IWin32Window dono)
        {
            using (var janela = new FechamentoDialog()) return janela.ShowDialog(dono);
        }

        FechamentoDialog()
        {
            Text = "Confirmar fechamento";
            StartPosition = FormStartPosition.CenterParent;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false; MinimizeBox = false; ShowInTaskbar = false;
            ClientSize = new Size(560, 282);
            BackColor = Visual.Painel; ForeColor = Visual.Texto;
            Font = new Font("Segoe UI", 9f);
            var dicas = new ToolTip { InitialDelay = 350 };

            var cab = new CabecalhoHub { Icone = "⏻", Titulo = "O bot ainda está ligado", Sub = "Os personagens estão caçando. Como você quer fechar o Hub?",
                Selo = "bot ligado", CorSelo = Visual.Verde };

            var yes = Opcao("⌂", "Levar à cidade e fechar", "Recomendado. Espera o bot levar os personagens para a cidade para treinar e fecha sozinho (1 a 2 minutos).",
                Visual.Ouro, true, 80, DialogResult.Yes);
            var no = Opcao("⏻", "Fechar já", "Fecha agora. Os personagens ficam onde estão, sem ninguém olhando.", Visual.Laranja, false, 142, DialogResult.No);
            var cancel = Opcao("↩", "Cancelar", "Não fecha: volta para o Hub.", Visual.Fraco, false, 204, DialogResult.Cancel);
            dicas.SetToolTip(yes, "Sim: leva os quatro à cidade e depois fecha");
            dicas.SetToolTip(no, "Não: fecha na hora");
            dicas.SetToolTip(cancel, "Cancelar (Esc)");
            Controls.Add(yes); Controls.Add(no); Controls.Add(cancel); Controls.Add(cab);
            AcceptButton = yes;
            CancelButton = cancel;
        }

        BotaoHub Opcao(string icone, string titulo, string explicacao, Color tom, bool primario, int y, DialogResult resultado)
        {
            var b = new BotaoHub { Text = titulo, Icone = icone, Tom = tom, Primario = primario, Location = new Point(20, y), Size = new Size(240, 48), DialogResult = resultado };
            var l = new Label { Text = explicacao, Location = new Point(272, y), Size = new Size(268, 48), ForeColor = Visual.Fraco, UseMnemonic = false,
                TextAlign = ContentAlignment.MiddleLeft };
            Controls.Add(l);
            return b;
        }
    }
}
