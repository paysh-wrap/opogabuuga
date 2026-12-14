# addon/dist
AnkhReflect-addon.zip = Core + NT8 sources + `setup/` (one-run installer) + install.ps1 + README + TROUBLESHOOTING, rebuilt from addon/AnkhReflect.

On the Windows PC: unzip, open `AnkhReflect\setup`, double-click **Setup-AnkhReflect.cmd** (no admin). It installs the add-on, writes the
settings, waits for NinjaTrader to compile/connect and runs the Sim self-test by itself. Details: `AnkhReflect\README.md`
("A4 one-click test"). New NinjaTrader without a Connections > Configure button: `AnkhReflect\TROUBLESHOOTING.md`.
Owner decision D236: the AnkhReflect-only paper wait is removed; the general Live-Readiness Checklist stays.

Rebuild: `cd addon && zip -r dist/AnkhReflect-addon.zip AnkhReflect/Core/*.cs AnkhReflect/NT8/*.cs AnkhReflect/setup AnkhReflect/install.ps1 AnkhReflect/README.md AnkhReflect/TROUBLESHOOTING.md`
