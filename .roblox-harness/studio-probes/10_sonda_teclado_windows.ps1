# Sonda de teclado fuera de Studio (para "teclas retenidas / se queda caminando").
# Lee el estado REAL del teclado en Windows (GetAsyncKeyState) cada ~1 ms, sin
# hooks (no añade retraso), y apunta cada pulsación / soltada con la hora Unix
# en ms (u=...). La traza de Studio (DevConfig.InputTrace) imprime la misma
# hora (u=...) en cada línea [TRAZA]: comparando las dos se ve dónde se
# retuvo la tecla:
#   * Windows la ve a tiempo y Studio tarde  -> Studio / su entrada (Qt, TSF).
#   * Windows también la ve tarde            -> teclado, receptor, driver o un
#                                                 programa que intercepta el teclado.
# Uso:  powershell -ExecutionPolicy Bypass -File 10_sonda_teclado_windows.ps1 [-Log ruta] [-Minutes 30]
param(
	[string]$Log = (Join-Path $env:TEMP "r2059_sonda_teclado.log"),
	[int]$Minutes = 30
)

Add-Type -TypeDefinition @"
using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

public static class R2059KeyProbe {
	[DllImport("user32.dll")] static extern short GetAsyncKeyState(int vk);
	[DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
	[DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
	[DllImport("winmm.dll")] static extern uint timeBeginPeriod(uint p);
	[DllImport("winmm.dll")] static extern uint timeEndPeriod(uint p);

	static long Now() { return DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(); }

	public static void Run(string path, int minutes) {
		int[] vks = { 0x57, 0x41, 0x53, 0x44, 0xA0, 0xA1, 0x43, 0xA2, 0x20 };
		string[] names = { "W", "A", "S", "D", "SHIFT", "SHIFT_D", "C", "CTRL", "ESPACIO" };
		bool[] down = new bool[vks.Length];
		timeBeginPeriod(1);
		try {
			long end = Now() + (long)minutes * 60000;
			using (var w = new StreamWriter(path, false, new UTF8Encoding(false))) {
				w.AutoFlush = true;
				w.WriteLine("# sonda GetAsyncKeyState ~1 ms; u = hora Unix en ms; " + minutes + " min");
				long last = Now();
				while (Now() < end) {
					long t = Now();
					// The probe itself stalled (the PC was busy): readings in this gap are late.
					if (t - last > 40) {
						w.WriteLine("u=" + t + " (sonda sin leer " + (t - last) + " ms)");
					}
					last = t;
					for (int i = 0; i < vks.Length; i++) {
						bool d = (GetAsyncKeyState(vks[i]) & 0x8000) != 0;
						if (d != down[i]) {
							down[i] = d;
							var title = new StringBuilder(128);
							GetWindowText(GetForegroundWindow(), title, 128);
							w.WriteLine("u=" + t + " " + (d ? "PULSA " : "SUELTA ") + names[i] + " | " + title);
						}
					}
					Thread.Sleep(1);
				}
			}
		} finally {
			timeEndPeriod(1);
		}
	}
}
"@

Write-Output "Sonda de teclado activa $Minutes min -> $Log"
[R2059KeyProbe]::Run($Log, $Minutes)
Write-Output "Sonda terminada"
