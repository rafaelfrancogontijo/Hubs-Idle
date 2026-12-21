Write ONE complete C# file, HunteraHub.cs, a Windows Forms app. Output ONLY the code, no explanation, no markdown fences.

HARD CONSTRAINTS (compiled with the old .NET Framework 4 csc.exe, C# 5 ONLY):
- NO string interpolation ($""), NO "?." operator, NO "nameof", NO expression-bodied members, NO "out var",
  NO auto-property initializers, NO "using static". "async"/"await" are allowed.
- References: System.Windows.Forms, System.Drawing, Microsoft.Web.WebView2.Core, Microsoft.Web.WebView2.WinForms.
- Namespaces: using Microsoft.Web.WebView2.Core; using Microsoft.Web.WebView2.WinForms;

APP "Huntera Hub": a multi-account client for the browser game https://huntera.com.br, with a bot panel.
All UI text in Brazilian Portuguese. Dark theme (background #0f1420, panels #171e2e, text #e8ecf4, accent #e6b450),
flat buttons, Segoe UI. Window starts maximized, minimum size 1100x700.

BASE FOLDER: the parent of Application.StartupPath (call it root). The bot files live in root.

ACCOUNTS: "EK","RP","ED","MS","FARM". One WebView2 control per account, each with its own login:
  view.CreationProperties = new CoreWebView2CreationProperties();
  view.CreationProperties.UserDataFolder = Path.Combine(Application.StartupPath, "dados");
  view.CreationProperties.ProfileName = name;
  view.CreationProperties.AdditionalBrowserArguments = "--remote-debugging-port=9223 --disable-background-timer-throttling --disable-renderer-backgrounding --disable-backgrounding-occluded-windows";
  (all five use exactly the same UserDataFolder and arguments.) Then view.Source = new Uri("https://huntera.com.br/game").
  On CoreWebView2InitializationCompleted: if it failed show a MessageBox with the error; else subscribe
  NewWindowRequested and set e.Handled = true and open e.Uri with Process.Start only when it starts with "https://".

LAYOUT:
- Left sidebar, 230 px wide, docked left: title "Huntera Hub"; one button per account showing the name (clicking shows
  only that account); button "Todas em grade" (3 columns x 2 rows, TableLayoutPanel, all five visible);
  button "Recarregar tela" (reloads the selected account, or all when in grid mode);
  button "Sem som" toggle (CoreWebView2.IsMuted on all views);
  then a section "BOT": a status label, buttons "Ligar bot", "Pausar bot", "Desligar bot";
  then "Atividade do bot": a read-only multiline TextBox with vertical scrollbar that fills the rest.
- Right side: a panel filling the rest, where the views are placed. Views must never be disposed or reloaded when
  switching between single and grid mode: just move the same controls between parents or change Visible/Dock.
  In single mode the hidden views must stay created (Visible=false is fine).

BOT CONTROL (the bot is a Python script):
- "Ligar bot": if the process is not running, delete root\conhecimento\parar.flag if it exists and start
  "pythonw.exe" with arguments "\"<root>\bot_hub.py\"", WorkingDirectory = root, UseShellExecute=false,
  with environment variable HUNTERA_PORTA=9223. pythonw path: first try
  %LOCALAPPDATA%\Programs\Python\Python313\pythonw.exe, else just "pythonw.exe". Show errors in a MessageBox.
- "Pausar bot": kill the process we started (the characters keep doing what they were doing).
- "Desligar bot": create the empty file root\conhecimento\parar.flag (the bot then goes to the city, trains and exits).
- A System.Windows.Forms.Timer every 2000 ms: set the status label to "Bot: ligado" or "Bot: desligado"; read the
  last 60 lines of root\hunt.log (UTF-8, open with FileShare.ReadWrite, read at most the last 32 KB of the file,
  ignore errors) and put them in the TextBox only when the text changed, scrolled to the end.
- When closing the window while the bot process is running: ask with a MessageBox "O bot está ligado. Pausar o bot e fechar?"
  (Yes/No). No cancels closing. Yes kills the process.

Also include [STAThread] static void Main with Application.EnableVisualStyles().
