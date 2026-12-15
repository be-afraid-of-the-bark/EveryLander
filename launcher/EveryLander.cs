// EveryLander.exe: starts EveryLander (app.pyw) with no console window.
// Works from the EveryLander folder itself or from the folder above it (the shared package).
// Uses the Python that comes with the package (EveryLander\Python), otherwise the one installed on the PC.
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

static class Launcher
{
    [STAThread]
    static int Main()
    {
        string here = Path.GetDirectoryName(Application.ExecutablePath);
        string app = null;
        foreach (string d in new[] { Path.Combine(here, "code"), here, Path.Combine(here, "EveryLander", "code"), Path.Combine(here, "EveryLander") })
            if (File.Exists(Path.Combine(d, "app.pyw"))) { app = d; break; }
        if (app == null)
        {
            MessageBox.Show("Couldn't find EveryLander's app.pyw in the code folder next to this file.\nKeep EveryLander.exe in the EveryLander folder.",
                            "EveryLander", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return 1;
        }
        string py = FindPython(app);
        if (py == null)
        {
            MessageBox.Show("Couldn't find Python to run EveryLander.\nThe shared package brings its own in EveryLander\\Python.",
                            "EveryLander", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return 1;
        }
        var psi = new ProcessStartInfo(py, "\"" + Path.Combine(app, "app.pyw") + "\"");
        psi.WorkingDirectory = app;
        psi.UseShellExecute = false;
        psi.CreateNoWindow = true;
        Process.Start(psi);
        return 0;
    }

    static string FindPython(string app)
    {
        foreach (string d in new[] { app, Path.GetDirectoryName(app) })      // a bundled Python, next to the scripts or one folder up
        {
            string own = Path.Combine(d, "Python", "pythonw.exe");
            if (File.Exists(own)) return own;
        }
        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        foreach (string v in new[] { "313", "314", "312", "311" })
        {
            string p = Path.Combine(local, "Programs", "Python", "Python" + v, "pythonw.exe");
            if (File.Exists(p)) return p;
        }
        foreach (string dir in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(';'))
        {
            try
            {
                string p = Path.Combine(dir.Trim(), "pythonw.exe");
                if (dir.Trim().Length > 0 && File.Exists(p) && !p.ToLower().Contains("windowsapps")) return p;
            }
            catch (ArgumentException) { }
        }
        string pyw = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "pyw.exe");
        return File.Exists(pyw) ? pyw : null;
    }
}
