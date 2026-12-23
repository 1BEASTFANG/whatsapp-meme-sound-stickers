// MemeSoundPopup - Tiny native Windows tray app + global hotkey meme popup (zero dependencies).
// Build: build_exe.bat (uses built-in Windows .NET Framework 4.x csc.exe).
using System;
using System.Collections.Generic;
using System.Collections.Specialized;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Runtime.InteropServices;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;

namespace MemeSoundPopup
{
    public class MemeItem
    {
        public string vol { get; set; }
        public string pack { get; set; }
        public string title { get; set; }
        public string emojis { get; set; }
        public string file { get; set; }
        public string rel { get; set; }
        public string thumb { get; set; }
    }

    public class AppSettings
    {
        public string hotkey = "Ctrl+Shift+8";
        public bool autoSend = false;
    }

    static class NativeMethods
    {
        public const int WM_HOTKEY = 0x0312;
        public const uint MOD_ALT = 0x0001;
        public const uint MOD_CONTROL = 0x0002;
        public const uint MOD_SHIFT = 0x0004;
        public const uint MOD_NOREPEAT = 0x4000;
        public const int HOTKEY_ID = 9001;

        [DllImport("user32.dll")] public static extern bool RegisterHotKey(IntPtr hWnd, int id, uint fsModifiers, uint vk);
        [DllImport("user32.dll")] public static extern bool UnregisterHotKey(IntPtr hWnd, int id);
        [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
        [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
        [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
        [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
        [DllImport("gdi32.dll")] public static extern IntPtr CreateRoundRectRgn(int nLeft, int nTop, int nRight, int nBottom, int nWidthEllipse, int nHeightEllipse);
        [DllImport("dwmapi.dll")] public static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);
    }

    static class Program
    {
        public const string ZipUrl = "https://github.com/1BEASTFANG/whatsapp-meme-sound-stickers/releases/download/v1.0.0/MemeSound_PC_All540.zip";
        public const string RunKeyPath = @"SOFTWARE\Microsoft\Windows\CurrentVersion\Run";
        public const string RunValueName = "MemeSoundPopup";

        public static readonly string AppDataDir = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "MemeSoundPopup");
        public static readonly string SettingsPath = Path.Combine(AppDataDir, "settings.json");

        [STAThread]
        static int Main(string[] args)
        {
            ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072 | (SecurityProtocolType)768 | SecurityProtocolType.Tls;
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            bool selfTest = args != null && args.Any(a => a.Equals("--selftest", StringComparison.OrdinalIgnoreCase));
            bool openNow = args != null && args.Any(a => a.Equals("--open", StringComparison.OrdinalIgnoreCase));

            if (selfTest)
            {
                return RunSelfTest();
            }

            bool createdNew;
            using (var mutex = new Mutex(true, "MemeSoundPopup_SingleInstance_v1", out createdNew))
            {
                if (!createdNew)
                {
                    MessageBox.Show(
                        "MemeSoundPopup is already running in the system tray!\nPress your hotkey (default: Ctrl+Shift+8) to open the meme popup.",
                        "MemeSound Popup",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Information);
                    return 0;
                }

                Directory.CreateDirectory(AppDataDir);
                string dataDir = FindDataDir();
                if (dataDir == null)
                {
                    using (var dl = new DownloadForm())
                    {
                        if (dl.ShowDialog() != DialogResult.OK)
                        {
                            return 1;
                        }
                    }
                    dataDir = FindDataDir();
                    if (dataDir == null)
                    {
                        MessageBox.Show("Could not locate meme clips after download.", "MemeSound Popup", MessageBoxButtons.OK, MessageBoxIcon.Error);
                        return 1;
                    }
                }

                var items = LoadCatalog(dataDir);
                if (items.Count == 0)
                {
                    MessageBox.Show("No meme clips found in:\n" + dataDir, "MemeSound Popup", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    return 1;
                }

                var settings = LoadSettings();
                using (var ctx = new TrayAppContext(dataDir, items, settings, openNow))
                {
                    Application.Run(ctx);
                }
                return 0;
            }
        }

        static int RunSelfTest()
        {
            string dataDir = FindDataDir();
            if (dataDir == null)
            {
                Console.WriteLine("SELFTEST_FAIL: dataDir not found");
                return 2;
            }
            var items = LoadCatalog(dataDir);
            int missing = 0;
            foreach (var it in items)
            {
                string full = Path.Combine(dataDir, it.rel.Replace('/', Path.DirectorySeparatorChar));
                if (!File.Exists(full)) missing++;
            }
            uint mod, vk;
            bool hkOk = ParseHotkey("Ctrl+Shift+8", out mod, out vk);
            Console.WriteLine("SELFTEST_OK dir=" + dataDir + " items=" + items.Count + " missing=" + missing + " hk=" + hkOk);
            return (items.Count >= 500 && missing == 0 && hkOk) ? 0 : 3;
        }

        public static string FindDataDir()
        {
            string exeDir = AppDomain.CurrentDomain.BaseDirectory;
            string[] candidates = new string[]
            {
                exeDir,
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyPictures), "MemeSoundStickers"),
                Path.Combine(AppDataDir, "MemeSoundStickers"),
                AppDataDir
            };
            foreach (var c in candidates)
            {
                if (Directory.Exists(Path.Combine(c, "clips")) &&
                    (File.Exists(Path.Combine(c, "catalog.json")) || File.Exists(Path.Combine(c, "catalog.js"))))
                {
                    return c;
                }
            }
            return null;
        }

        public static List<MemeItem> LoadCatalog(string dataDir)
        {
            string jsonPath = Path.Combine(dataDir, "catalog.json");
            string raw;
            if (File.Exists(jsonPath))
            {
                raw = File.ReadAllText(jsonPath, System.Text.Encoding.UTF8);
            }
            else
            {
                string jsPath = Path.Combine(dataDir, "catalog.js");
                raw = File.ReadAllText(jsPath, System.Text.Encoding.UTF8);
                int idx = raw.IndexOf('[');
                int end = raw.LastIndexOf(']');
                if (idx >= 0 && end > idx) raw = raw.Substring(idx, end - idx + 1);
            }
            var ser = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
            return ser.Deserialize<List<MemeItem>>(raw) ?? new List<MemeItem>();
        }

        public static AppSettings LoadSettings()
        {
            try
            {
                if (File.Exists(SettingsPath))
                {
                    var ser = new JavaScriptSerializer();
                    var s = ser.Deserialize<AppSettings>(File.ReadAllText(SettingsPath));
                    if (s != null && !string.IsNullOrEmpty(s.hotkey)) return s;
                }
            }
            catch { }
            return new AppSettings();
        }

        public static void SaveSettings(AppSettings s)
        {
            try
            {
                Directory.CreateDirectory(AppDataDir);
                var ser = new JavaScriptSerializer();
                File.WriteAllText(SettingsPath, ser.Serialize(s));
            }
            catch { }
        }

        public static bool ParseHotkey(string name, out uint mod, out uint vk)
        {
            mod = NativeMethods.MOD_NOREPEAT;
            vk = (uint)Keys.D8;
            switch (name)
            {
                case "Ctrl+Shift+8":
                    mod |= NativeMethods.MOD_CONTROL | NativeMethods.MOD_SHIFT;
                    vk = (uint)Keys.D8;
                    return true;
                case "Alt+8":
                    mod |= NativeMethods.MOD_ALT;
                    vk = (uint)Keys.D8;
                    return true;
                case "Ctrl+Shift+M":
                    mod |= NativeMethods.MOD_CONTROL | NativeMethods.MOD_SHIFT;
                    vk = (uint)Keys.M;
                    return true;
                case "Shift+8":
                    mod |= NativeMethods.MOD_SHIFT;
                    vk = (uint)Keys.D8;
                    return true;
                default:
                    mod |= NativeMethods.MOD_CONTROL | NativeMethods.MOD_SHIFT;
                    vk = (uint)Keys.D8;
                    return true;
            }
        }

        public static Icon CreateBadgeIcon()
        {
            using (var bmp = new Bitmap(32, 32))
            using (var g = Graphics.FromImage(bmp))
            {
                g.SmoothingMode = SmoothingMode.AntiAlias;
                using (var br = new LinearGradientBrush(new Rectangle(0, 0, 32, 32), Color.FromArgb(0, 198, 152), Color.FromArgb(124, 77, 255), 45f))
                using (var path = RoundRect(new Rectangle(1, 1, 30, 30), 8))
                {
                    g.FillPath(br, path);
                }
                using (var f = new Font("Segoe UI", 13, FontStyle.Bold))
                using (var sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center })
                {
                    g.DrawString("M", f, Brushes.White, new RectangleF(0, 1, 32, 31), sf);
                }
                using (var dot = new SolidBrush(Color.FromArgb(255, 235, 59)))
                {
                    g.FillEllipse(dot, 22, 4, 6, 6);
                }
                return Icon.FromHandle(bmp.GetHicon());
            }
        }

        public static GraphicsPath RoundRect(Rectangle bounds, int radius)
        {
            int d = radius * 2;
            var path = new GraphicsPath();
            path.AddArc(bounds.X, bounds.Y, d, d, 180, 90);
            path.AddArc(bounds.Right - d, bounds.Y, d, d, 270, 90);
            path.AddArc(bounds.Right - d, bounds.Bottom - d, d, d, 0, 90);
            path.AddArc(bounds.X, bounds.Bottom - d, d, d, 90, 90);
            path.CloseFigure();
            return path;
        }
    }

    public class DownloadForm : Form
    {
        private Label _lbl;
        private ProgressBar _bar;
        private WebClient _wc;

        public DownloadForm()
        {
            Text = "MemeSound Popup — First Run Setup";
            Size = new Size(440, 155);
            StartPosition = FormStartPosition.CenterScreen;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            BackColor = Color.FromArgb(17, 27, 33);
            ForeColor = Color.FromArgb(233, 237, 239);
            Icon = Program.CreateBadgeIcon();

            _lbl = new Label
            {
                Text = "Downloading 540 meme clips with sound (103 MB, one-time)...",
                Location = new Point(20, 22),
                Size = new Size(390, 24),
                Font = new Font("Segoe UI", 9.5f, FontStyle.Bold),
                ForeColor = Color.FromArgb(233, 237, 239)
            };
            _bar = new ProgressBar
            {
                Location = new Point(20, 58),
                Size = new Size(385, 22),
                Minimum = 0,
                Maximum = 100
            };
            Controls.Add(_lbl);
            Controls.Add(_bar);

            Shown += delegate { StartDownload(); };
            FormClosing += delegate { if (_wc != null && _wc.IsBusy) _wc.CancelAsync(); };
        }

        private void StartDownload()
        {
            string zipPath = Path.Combine(Program.AppDataDir, "MemeSound_PC_All540.zip");
            Directory.CreateDirectory(Program.AppDataDir);
            _wc = new WebClient();
            _wc.DownloadProgressChanged += (s, e) =>
            {
                _bar.Value = Math.Max(0, Math.Min(100, e.ProgressPercentage));
                double mb = e.BytesReceived / 1048576.0;
                double tot = e.TotalBytesToReceive / 1048576.0;
                _lbl.Text = string.Format("Downloading meme pack... {0:0.0} / {1:0.0} MB ({2}%)", mb, tot, e.ProgressPercentage);
            };
            _wc.DownloadFileCompleted += (s, e) =>
            {
                if (e.Cancelled) return;
                if (e.Error != null)
                {
                    MessageBox.Show("Download failed:\n" + e.Error.Message, "MemeSound Popup", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    DialogResult = DialogResult.Cancel;
                    Close();
                    return;
                }
                _lbl.Text = "Extracting 540 sound meme clips...";
                _bar.Style = ProgressBarStyle.Marquee;
                var bw = new BackgroundWorker();
                bw.DoWork += delegate
                {
                    string target = Path.Combine(Program.AppDataDir, "MemeSoundStickers");
                    if (Directory.Exists(target)) Directory.Delete(target, true);
                    ZipFile.ExtractToDirectory(zipPath, Program.AppDataDir);
                    File.Delete(zipPath);
                };
                bw.RunWorkerCompleted += (ws, we) =>
                {
                    if (we.Error != null)
                    {
                        MessageBox.Show("Extract failed:\n" + we.Error.Message, "MemeSound Popup", MessageBoxButtons.OK, MessageBoxIcon.Error);
                        DialogResult = DialogResult.Cancel;
                    }
                    else
                    {
                        DialogResult = DialogResult.OK;
                    }
                    Close();
                };
                bw.RunWorkerAsync();
            };
            _wc.DownloadFileAsync(new Uri(Program.ZipUrl), zipPath);
        }
    }

    public class HotkeyWindow : NativeWindow, IDisposable
    {
        public event Action HotkeyPressed;

        public HotkeyWindow()
        {
            CreateHandle(new CreateParams());
        }

        public bool Register(string hotkeyName)
        {
            NativeMethods.UnregisterHotKey(Handle, NativeMethods.HOTKEY_ID);
            uint mod, vk;
            Program.ParseHotkey(hotkeyName, out mod, out vk);
            return NativeMethods.RegisterHotKey(Handle, NativeMethods.HOTKEY_ID, mod, vk);
        }

        protected override void WndProc(ref Message m)
        {
            if (m.Msg == NativeMethods.WM_HOTKEY && m.WParam.ToInt32() == NativeMethods.HOTKEY_ID)
            {
                if (HotkeyPressed != null) HotkeyPressed();
            }
            base.WndProc(ref m);
        }

        public void Dispose()
        {
            NativeMethods.UnregisterHotKey(Handle, NativeMethods.HOTKEY_ID);
            DestroyHandle();
        }
    }

    public class DoubleBufferedListBox : ListBox
    {
        public DoubleBufferedListBox()
        {
            DoubleBuffered = true;
            SetStyle(ControlStyles.OptimizedDoubleBuffer | ControlStyles.AllPaintingInWmPaint, true);
        }
    }

    public class PopupForm : Form
    {
        private readonly string _dataDir;
        private readonly List<MemeItem> _allItems;
        private readonly AppSettings _settings;
        private readonly TextBox _search;
        private readonly ComboBox _packCombo;
        private readonly DoubleBufferedListBox _list;
        private readonly CheckBox _autoSendChk;
        private readonly Label _status;
        private readonly Dictionary<string, Image> _thumbCache = new Dictionary<string, Image>();
        private List<MemeItem> _filtered = new List<MemeItem>();
        private IntPtr _prevHwnd = IntPtr.Zero;
        private bool _sending = false;

        public event Action<bool> AutoSendChanged;

        protected override CreateParams CreateParams
        {
            get
            {
                CreateParams cp = base.CreateParams;
                cp.ClassStyle |= 0x00020000; // CS_DROPSHADOW
                return cp;
            }
        }

        public PopupForm(string dataDir, List<MemeItem> allItems, AppSettings settings)
        {
            _dataDir = dataDir;
            _allItems = allItems;
            _settings = settings;

            FormBorderStyle = FormBorderStyle.None;
            StartPosition = FormStartPosition.Manual;
            Size = new Size(490, 520);
            TopMost = true;
            ShowInTaskbar = false;
            KeyPreview = true;
            BackColor = Color.FromArgb(17, 27, 33);
            ForeColor = Color.FromArgb(233, 237, 239);
            Icon = Program.CreateBadgeIcon();

            // Header panel
            var header = new Panel { Dock = DockStyle.Top, Height = 92, BackColor = Color.FromArgb(24, 36, 43), Padding = new Padding(12, 10, 12, 8) };

            var titleLbl = new Label
            {
                Text = "MemeSound Quick Popup  (540)",
                Font = new Font("Segoe UI", 10.5f, FontStyle.Bold),
                ForeColor = Color.FromArgb(6, 207, 156),
                Location = new Point(12, 8),
                Size = new Size(340, 22)
            };
            var closeBtn = new Button
            {
                Text = "✕",
                FlatStyle = FlatStyle.Flat,
                ForeColor = Color.FromArgb(160, 175, 185),
                BackColor = Color.FromArgb(24, 36, 43),
                Location = new Point(448, 6),
                Size = new Size(30, 26),
                Cursor = Cursors.Hand,
                TabStop = false
            };
            closeBtn.FlatAppearance.BorderSize = 0;
            closeBtn.Click += delegate { HidePopup(); };

            _search = new TextBox
            {
                Location = new Point(12, 38),
                Size = new Size(280, 30),
                Font = new Font("Segoe UI", 11f),
                BackColor = Color.FromArgb(32, 44, 51),
                ForeColor = Color.White,
                BorderStyle = BorderStyle.FixedSingle
            };
            _search.TextChanged += delegate { ApplyFilter(); };

            _packCombo = new ComboBox
            {
                Location = new Point(300, 39),
                Size = new Size(176, 28),
                Font = new Font("Segoe UI", 9f),
                DropDownStyle = ComboBoxStyle.DropDownList,
                BackColor = Color.FromArgb(32, 44, 51),
                ForeColor = Color.White,
                FlatStyle = FlatStyle.Flat
            };
            _packCombo.Items.Add("All Packs (" + _allItems.Count + ")");
            var packs = _allItems.Select(i => i.vol.ToUpper() + " • " + i.pack).Distinct().ToList();
            foreach (var p in packs) _packCombo.Items.Add(p);
            _packCombo.SelectedIndex = 0;
            _packCombo.SelectedIndexChanged += delegate { ApplyFilter(); };

            header.Controls.Add(titleLbl);
            header.Controls.Add(closeBtn);
            header.Controls.Add(_search);
            header.Controls.Add(_packCombo);

            // Bottom bar
            var footer = new Panel { Dock = DockStyle.Bottom, Height = 44, BackColor = Color.FromArgb(24, 36, 43) };
            _autoSendChk = new CheckBox
            {
                Text = "Auto-Send (Enter)",
                Checked = _settings.autoSend,
                ForeColor = Color.FromArgb(220, 230, 235),
                Font = new Font("Segoe UI", 8.8f, FontStyle.Bold),
                Location = new Point(12, 11),
                AutoSize = true,
                Cursor = Cursors.Hand
            };
            _autoSendChk.CheckedChanged += delegate
            {
                _settings.autoSend = _autoSendChk.Checked;
                Program.SaveSettings(_settings);
                if (AutoSendChanged != null) AutoSendChanged(_settings.autoSend);
            };

            var previewBtn = new Button
            {
                Text = "▶ Preview",
                FlatStyle = FlatStyle.Flat,
                ForeColor = Color.White,
                BackColor = Color.FromArgb(38, 54, 64),
                Location = new Point(392, 8),
                Size = new Size(84, 28),
                Font = new Font("Segoe UI", 8.5f, FontStyle.Bold),
                Cursor = Cursors.Hand
            };
            previewBtn.FlatAppearance.BorderSize = 0;
            previewBtn.Click += delegate { PreviewSelected(); };

            _status = new Label
            {
                Text = "Enter = Paste  •  Esc = Close",
                ForeColor = Color.FromArgb(140, 155, 165),
                Font = new Font("Segoe UI", 8.2f),
                Location = new Point(165, 14),
                Size = new Size(220, 20),
                TextAlign = ContentAlignment.MiddleCenter
            };

            footer.Controls.Add(_autoSendChk);
            footer.Controls.Add(_status);
            footer.Controls.Add(previewBtn);

            // Owner-drawn ListBox
            _list = new DoubleBufferedListBox
            {
                Dock = DockStyle.Fill,
                DrawMode = DrawMode.OwnerDrawFixed,
                ItemHeight = 64,
                BorderStyle = BorderStyle.None,
                BackColor = Color.FromArgb(17, 27, 33),
                ForeColor = Color.White,
                IntegralHeight = false
            };
            _list.DrawItem += DrawMemeRow;
            _list.MouseMove += (s, e) =>
            {
                int idx = _list.IndexFromPoint(e.Location);
                if (idx >= 0 && idx != _list.SelectedIndex) _list.SelectedIndex = idx;
            };
            _list.MouseClick += (s, e) =>
            {
                int idx = _list.IndexFromPoint(e.Location);
                if (idx >= 0 && idx < _filtered.Count) SendItem(_filtered[idx]);
            };

            Controls.Add(_list);
            Controls.Add(header);
            Controls.Add(footer);

            // Rounded corners & border paint
            Load += delegate
            {
                Region = Region.FromHrgn(NativeMethods.CreateRoundRectRgn(0, 0, Width, Height, 16, 16));
                int dark = 1;
                NativeMethods.DwmSetWindowAttribute(Handle, 20, ref dark, sizeof(int));
            };
            Paint += (s, e) =>
            {
                using (var pen = new Pen(Color.FromArgb(48, 68, 78), 2))
                {
                    e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
                    using (var path = Program.RoundRect(new Rectangle(1, 1, Width - 3, Height - 3), 14))
                    {
                        e.Graphics.DrawPath(pen, path);
                    }
                }
            };

            KeyDown += OnPopupKeyDown;
            Deactivate += delegate { if (!_sending && Visible) HidePopup(); };

            ApplyFilter();
        }

        public void SyncAutoSendCheckbox(bool val)
        {
            if (_autoSendChk.Checked != val) _autoSendChk.Checked = val;
        }

        public void UpdateStatusHotkey(string hk)
        {
            _status.Text = hk + "  •  Enter = Send";
        }

        public void TogglePopup()
        {
            if (Visible)
            {
                HidePopup();
                return;
            }
            _prevHwnd = NativeMethods.GetForegroundWindow();

            // Position cleanly near bottom-right above taskbar
            var wa = Screen.FromPoint(Cursor.Position).WorkingArea;
            Location = new Point(wa.Right - Width - 18, wa.Bottom - Height - 18);

            Show();
            BringToFront();
            Activate();
            _search.Focus();
            _search.SelectAll();
            UpdateStatusHotkey(_settings.hotkey);
        }

        private void HidePopup()
        {
            Hide();
        }

        private void OnPopupKeyDown(object sender, KeyEventArgs e)
        {
            if (e.KeyCode == Keys.Escape)
            {
                e.SuppressKeyPress = true;
                HidePopup();
            }
            else if (e.KeyCode == Keys.Down)
            {
                if (_filtered.Count > 0)
                {
                    _list.SelectedIndex = Math.Min(_filtered.Count - 1, _list.SelectedIndex + 1);
                }
                e.SuppressKeyPress = true;
            }
            else if (e.KeyCode == Keys.Up)
            {
                if (_filtered.Count > 0)
                {
                    _list.SelectedIndex = Math.Max(0, _list.SelectedIndex - 1);
                }
                e.SuppressKeyPress = true;
            }
            else if (e.KeyCode == Keys.Enter)
            {
                if (_list.SelectedIndex >= 0 && _list.SelectedIndex < _filtered.Count)
                {
                    e.SuppressKeyPress = true;
                    SendItem(_filtered[_list.SelectedIndex]);
                }
            }
        }

        private void ApplyFilter()
        {
            string q = _search.Text.Trim().ToLowerInvariant();
            string packSel = _packCombo.SelectedIndex > 0 ? _packCombo.SelectedItem.ToString() : null;

            _filtered = _allItems.Where(it =>
            {
                if (packSel != null && (it.vol.ToUpper() + " • " + it.pack) != packSel) return false;
                if (q.Length == 0) return true;
                string hay = (it.title + " " + it.pack + " " + it.emojis + " " + it.file).ToLowerInvariant();
                return hay.Contains(q);
            }).ToList();

            _list.BeginUpdate();
            _list.Items.Clear();
            foreach (var it in _filtered) _list.Items.Add(it);
            if (_list.Items.Count > 0) _list.SelectedIndex = 0;
            _list.EndUpdate();
        }

        private Image GetThumb(MemeItem it)
        {
            if (string.IsNullOrEmpty(it.thumb)) return null;
            Image img;
            if (_thumbCache.TryGetValue(it.thumb, out img)) return img;
            string full = Path.Combine(_dataDir, it.thumb.Replace('/', Path.DirectorySeparatorChar));
            if (File.Exists(full))
            {
                try
                {
                    using (var fs = new FileStream(full, FileMode.Open, FileAccess.Read))
                    {
                        img = Image.FromStream(fs);
                    }
                    _thumbCache[it.thumb] = img;
                    return img;
                }
                catch { }
            }
            return null;
        }

        private void DrawMemeRow(object sender, DrawItemEventArgs e)
        {
            if (e.Index < 0 || e.Index >= _filtered.Count) return;
            var it = _filtered[e.Index];
            bool selected = (e.State & DrawItemState.Selected) != 0;

            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;

            Color bg = selected ? Color.FromArgb(34, 52, 62) : Color.FromArgb(17, 27, 33);
            using (var br = new SolidBrush(bg)) g.FillRectangle(br, e.Bounds);

            if (selected)
            {
                using (var bar = new SolidBrush(Color.FromArgb(0, 168, 132)))
                    g.FillRectangle(bar, e.Bounds.X, e.Bounds.Y + 4, 4, e.Bounds.Height - 8);
            }

            // Thumbnail
            var thumbRect = new Rectangle(e.Bounds.X + 12, e.Bounds.Y + 6, 52, 52);
            var img = GetThumb(it);
            if (img != null)
            {
                g.DrawImage(img, thumbRect);
            }
            else
            {
                using (var ph = new SolidBrush(Color.FromArgb(32, 44, 51)))
                    g.FillRectangle(ph, thumbRect);
            }

            // Title
            int tx = e.Bounds.X + 74;
            int tw = e.Bounds.Width - (selected ? 142 : 90);
            using (var fTitle = new Font("Segoe UI", 9.5f, FontStyle.Bold))
            using (var brT = new SolidBrush(Color.FromArgb(238, 242, 245)))
            {
                var fmt = new StringFormat { Trimming = StringTrimming.EllipsisCharacter, FormatFlags = StringFormatFlags.NoWrap };
                g.DrawString(it.title, fTitle, brT, new RectangleF(tx, e.Bounds.Y + 11, tw, 22), fmt);
            }

            // Pack subtitle
            using (var fSub = new Font("Segoe UI", 8.2f))
            using (var brS = new SolidBrush(Color.FromArgb(134, 150, 160)))
            {
                string sub = it.vol.ToUpper() + " • " + it.pack;
                g.DrawString(sub, fSub, brS, new RectangleF(tx, e.Bounds.Y + 34, tw, 18));
            }

            if (selected)
            {
                var pillRect = new Rectangle(e.Bounds.Right - 64, e.Bounds.Y + 20, 52, 24);
                using (var path = Program.RoundRect(pillRect, 8))
                using (var pBr = new SolidBrush(Color.FromArgb(0, 168, 132)))
                {
                    g.FillPath(pBr, path);
                }
                using (var fBtn = new Font("Segoe UI", 7.8f, FontStyle.Bold))
                using (var sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center })
                {
                    g.DrawString(_settings.autoSend ? "SEND ↵" : "PASTE", fBtn, Brushes.Black, pillRect, sf);
                }
            }
        }

        private void PreviewSelected()
        {
            if (_list.SelectedIndex < 0 || _list.SelectedIndex >= _filtered.Count) return;
            var it = _filtered[_list.SelectedIndex];
            string full = Path.Combine(_dataDir, it.rel.Replace('/', Path.DirectorySeparatorChar));
            if (File.Exists(full))
            {
                try { Process.Start(full); } catch { }
            }
        }

        private void SendItem(MemeItem it)
        {
            string full = Path.Combine(_dataDir, it.rel.Replace('/', Path.DirectorySeparatorChar));
            if (!File.Exists(full)) return;

            _sending = true;
            try
            {
                var col = new StringCollection();
                col.Add(full);
                Clipboard.SetFileDropList(col);
            }
            catch (Exception ex)
            {
                _sending = false;
                MessageBox.Show("Clipboard copy failed: " + ex.Message);
                return;
            }

            HidePopup();
            IntPtr target = _prevHwnd;
            bool autoEnter = _settings.autoSend;

            // Restore exact previous window (WhatsApp Desktop / Web / Discord / etc.) and paste
            var t = new Thread(() =>
            {
                try
                {
                    if (target != IntPtr.Zero)
                    {
                        if (NativeMethods.IsIconic(target)) NativeMethods.ShowWindow(target, 9);
                        NativeMethods.SetForegroundWindow(target);
                    }
                    Thread.Sleep(180);
                    SendKeys.SendWait("^v");
                    if (autoEnter)
                    {
                        // Give WhatsApp Desktop/Web time to load MP4 attachment preview
                        Thread.Sleep(950);
                        SendKeys.SendWait("{ENTER}");
                    }
                }
                catch { }
                finally { _sending = false; }
            });
            t.IsBackground = true;
            t.SetApartmentState(ApartmentState.STA);
            t.Start();
        }
    }

    public class TrayAppContext : ApplicationContext
    {
        private readonly string _dataDir;
        private readonly AppSettings _settings;
        private readonly HotkeyWindow _hkWin;
        private readonly NotifyIcon _tray;
        private readonly PopupForm _popup;
        private readonly ToolStripMenuItem _autoSendMenu;
        private readonly ToolStripMenuItem _startupMenu;
        private readonly List<ToolStripMenuItem> _hkItems = new List<ToolStripMenuItem>();

        public TrayAppContext(string dataDir, List<MemeItem> items, AppSettings settings, bool openNow)
        {
            _dataDir = dataDir;
            _settings = settings;

            _popup = new PopupForm(dataDir, items, settings);
            _hkWin = new HotkeyWindow();
            _hkWin.HotkeyPressed += () => _popup.TogglePopup();

            var menu = new ContextMenuStrip();
            var openItem = new ToolStripMenuItem("Open Meme Popup", null, (s, e) => _popup.TogglePopup()) { Font = new Font("Segoe UI", 9f, FontStyle.Bold) };
            menu.Items.Add(openItem);

            // Hotkey submenu
            var hkMenu = new ToolStripMenuItem("Global Hotkey");
            foreach (var hk in new[] { "Ctrl+Shift+8", "Alt+8", "Ctrl+Shift+M", "Shift+8" })
            {
                string label = hk == "Shift+8" ? "Shift+8 (blocks '*' typing)" : (hk == "Ctrl+Shift+8" ? "Ctrl+Shift+8 (Recommended)" : hk);
                string hkVal = hk;
                var mi = new ToolStripMenuItem(label, null, (s, e) => SetHotkey(hkVal))
                {
                    Checked = (_settings.hotkey == hkVal),
                    Tag = hkVal
                };
                _hkItems.Add(mi);
                hkMenu.DropDownItems.Add(mi);
            }
            menu.Items.Add(hkMenu);

            _autoSendMenu = new ToolStripMenuItem("Auto-Send (press Enter after paste)", null, (s, e) =>
            {
                _settings.autoSend = !_settings.autoSend;
                _autoSendMenu.Checked = _settings.autoSend;
                _popup.SyncAutoSendCheckbox(_settings.autoSend);
                Program.SaveSettings(_settings);
            }) { Checked = _settings.autoSend };
            menu.Items.Add(_autoSendMenu);
            _popup.AutoSendChanged += v => _autoSendMenu.Checked = v;

            _startupMenu = new ToolStripMenuItem("Start with Windows", null, (s, e) => ToggleStartup())
            {
                Checked = IsStartupEnabled()
            };
            menu.Items.Add(_startupMenu);

            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add(new ToolStripMenuItem("Open Clips Folder", null, (s, e) => Process.Start(Path.Combine(_dataDir, "clips"))));
            menu.Items.Add(new ToolStripMenuItem("Exit", null, (s, e) => ExitThread()));

            _tray = new NotifyIcon
            {
                Icon = Program.CreateBadgeIcon(),
                Text = "MemeSound Popup (" + _settings.hotkey + ")",
                ContextMenuStrip = menu,
                Visible = true
            };
            _tray.MouseClick += (s, e) => { if (e.Button == MouseButtons.Left) _popup.TogglePopup(); };

            bool ok = _hkWin.Register(_settings.hotkey);
            _tray.ShowBalloonTip(
                3500,
                "MemeSound Popup Running",
                ok ? ("Press " + _settings.hotkey + " anywhere to search & send 540 sound memes!") : ("Could not register " + _settings.hotkey + " — pick another hotkey in tray menu."),
                ok ? ToolTipIcon.Info : ToolTipIcon.Warning);

            if (openNow) _popup.TogglePopup();
        }

        private void SetHotkey(string hk)
        {
            if (_hkWin.Register(hk))
            {
                _settings.hotkey = hk;
                Program.SaveSettings(_settings);
                foreach (var mi in _hkItems) mi.Checked = ((string)mi.Tag == hk);
                _tray.Text = "MemeSound Popup (" + hk + ")";
                _popup.UpdateStatusHotkey(hk);
                _tray.ShowBalloonTip(2000, "Hotkey Updated", "Press " + hk + " anywhere!", ToolTipIcon.Info);
            }
            else
            {
                MessageBox.Show("Hotkey " + hk + " is already used by another app.", "MemeSound Popup", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
        }

        private bool IsStartupEnabled()
        {
            try
            {
                using (var k = Registry.CurrentUser.OpenSubKey(Program.RunKeyPath, false))
                {
                    return k != null && k.GetValue(Program.RunValueName) != null;
                }
            }
            catch { return false; }
        }

        private void ToggleStartup()
        {
            try
            {
                using (var k = Registry.CurrentUser.OpenSubKey(Program.RunKeyPath, true))
                {
                    if (IsStartupEnabled())
                    {
                        k.DeleteValue(Program.RunValueName, false);
                        _startupMenu.Checked = false;
                    }
                    else
                    {
                        k.SetValue(Program.RunValueName, "\"" + Application.ExecutablePath + "\"");
                        _startupMenu.Checked = true;
                    }
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show("Startup toggle failed: " + ex.Message);
            }
        }

        protected override void ExitThreadCore()
        {
            _tray.Visible = false;
            _tray.Dispose();
            _hkWin.Dispose();
            _popup.Dispose();
            base.ExitThreadCore();
        }
    }
}
