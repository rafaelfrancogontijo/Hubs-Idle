Write ONE C# class, AccountCard, a custom Windows Forms control. Output ONLY the code of the file, nothing else.
C# 5 ONLY (old .NET Framework csc): NO $"" strings, NO "?.", NO "nameof", NO "=>" members, NO "out var",
NO auto-property initializers. Start with: using System; using System.Drawing; using System.Drawing.Drawing2D;
using System.Windows.Forms; then namespace HunteraHub { public class AccountCard : Control { ... } }. Stop after it.

The class:
- Public fields: string Title; Color Accent; bool Selected; string Status (default "Sem dados");
  bool Online; double Load (0..1); string Right (small text at the top right, default "").
- Constructor (string title, Color accent): sets fields, Size 226 x 58, Margin (0,0,0,6), Cursor Hand,
  DoubleBuffered and ResizeRedraw styles via SetStyle (AllPaintingInWmPaint, OptimizedDoubleBuffer, UserPaint, ResizeRedraw).
- Public method Update(string status, bool online, double load, string right): store and call Invalidate().
- Hover: MouseEnter/MouseLeave (override OnMouseEnter/OnMouseLeave) set a bool and Invalidate.
- OnPaint: antialias. Parent background color Color.FromArgb(15,20,32) first (e.Graphics.Clear).
  Rounded rectangle radius 8 filled with (23,30,46), or (32,42,62) when hover or Selected.
  When Selected draw a 1px border with Accent.
  Left: a 34x34 rounded square at (10,12) filled with Color.FromArgb(50, Accent), with the first letter of Title
  centered in Accent, bold Segoe UI 12.
  Title at (54,8) in (232,236,244), Segoe UI 10 bold. A 7x7 dot right after the title: (70,200,130) if Online else (110,118,135).
  Status at (54,28) in (150,160,180), Segoe UI 8.
  Right text right-aligned at the top right (Width-10, 10) in (150,160,180), Segoe UI 8.
  Load bar: at x=54, y=47, width=Width-64, height=4, background (40,50,70); filled part = width*Load,
  color (70,200,130) if Load<0.6, (230,180,80) if Load<0.8, else (230,90,90). Clamp Load to 0..1.
  Dispose every brush, pen, font and path you create (use "using" blocks).
