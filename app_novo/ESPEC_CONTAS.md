Write ONE C# file. Output ONLY the code. C# 5 ONLY (old .NET Framework csc): NO $"" strings, NO "?.", NO "nameof",
NO "=>" members (lambdas inside methods are fine), NO "out var", NO auto-property initializers.
Start with exactly:
using System; using System.Collections.Generic; using System.Drawing; using System.IO; using System.Text;
using System.Web.Script.Serialization; using System.Windows.Forms;
namespace HunteraHub
{
and define exactly these three public classes, then close the namespace:

1) public class Conta { public string nome; public string url; public string cor; }

2) public class Config {
     public List<Conta> contas = new List<Conta>();
     public int limiteMB = 2000;
     public bool recarregarCacando = false;
     public static Config Ler(string arquivo)   // if the file is missing or invalid, return Padrao()
     public static Config Padrao()              // five accounts EK,RP,ED,MS,FARM with url "https://huntera.com.br/game"
                                                // and colors "#e0605a","#e6b450","#55c58a","#a983f0","#e879b0"
     public void Salvar(string arquivo)         // JavaScriptSerializer, UTF-8
   }
   If the file was read but has an empty account list, return Padrao().

3) public class NovaContaDialog : Form
   Dark dialog (background Color.FromArgb(23,30,46), text Color.FromArgb(232,236,244), Segoe UI 9), title "Nova conta",
   FixedDialog, CenterParent, no minimize/maximize, ClientSize 380x200.
   Label "Nome (letras e números)" + TextBox; Label "Endereço do jogo" + TextBox with default "https://huntera.com.br/game";
   buttons "Adicionar" (AcceptButton) and "Cancelar" (CancelButton, DialogResult.Cancel), flat style.
   public string Nome; public string Endereco;
   On "Adicionar": the name must be 1 to 20 characters, only letters and digits (use char.IsLetterOrDigit); the address
   must start with "https://" and Uri.IsWellFormedUriString must be true. Otherwise show a MessageBox in Portuguese and
   keep the dialog open. When valid, set Nome and Endereco, DialogResult = DialogResult.OK.
