"""Accesos a páginas oficiales. No se descarga ni se redistribuye nada."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    name: str
    detail: str
    url: str
    command: str = ""  # alternativa por terminal
    short: str = ""  # nombre corto para lectores de pantalla


_LAUNCHER = '"$HOME/Applications/SteamSikarugir.app/Contents/MacOS/Sikarugir"'

ENTRIES = (
    Entry("Steam", "Instalador SteamSetup.exe para Windows.", "https://store.steampowered.com/about/"),
    Entry(".NET Desktop Runtime 8.0 (x64)", "Para herramientas .NET / WPF.",
          "https://dotnet.microsoft.com/en-us/download/dotnet/8.0", _LAUNCHER + " winetricks dotnetdesktop8", ".NET 8"),
    Entry("Visual C++ Redistributable", "Runtimes que piden muchos juegos.",
          "https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist", short="VC++"),
    Entry("DirectX End-User Runtime", "Librerías d3dx antiguas.",
          "https://www.microsoft.com/en-us/download/details.aspx?id=35", short="DirectX"),
    Entry("Sikarugir", "Proyecto oficial (sikarugir.com NO lo es).", "https://github.com/Sikarugir-App/Sikarugir"),
)
