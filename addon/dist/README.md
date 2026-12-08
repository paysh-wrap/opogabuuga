# addon/dist
AnkhReflect-addon.zip = Core + NT8 sources + install.ps1 + README, rebuilt from addon/AnkhReflect for one-click download on Windows.
Rebuild: cd addon && zip -r dist/AnkhReflect-addon.zip AnkhReflect/Core/*.cs AnkhReflect/NT8/*.cs AnkhReflect/install.ps1 AnkhReflect/README.md
