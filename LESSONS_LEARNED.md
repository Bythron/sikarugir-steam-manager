# Qué pasó, qué falló y conclusiones

[← Volver al README](README.md)

## Por qué buscar una alternativa

El punto de partida fue el **fin de la prueba de 14 días de CrossOver**: había juegos ya instalados y la intención de seguir jugando sin volver a descargarlos.

## Lo que se descartó

- **Replicar CrossOver sobre Wine estándar:** faltan sus parches y la integración de D3DMetal/DXMT. Demasiado trabajo para un resultado peor.
- **Whisky:** archivado en 2025.
- **GameHub:** válido para juegos estándar, pero no compensa añadirlo cuando hace falta controlar el prefijo y `user.reg`.

## Tropiezos reales

| Qué pasó | Causa | Cómo se resolvió |
|---|---|---|
| Sikarugir Creator no reaccionaba al seleccionar el motor | Los clics enviados en segundo plano no llegaban a ese control | Clic con la ventana en primer plano y uso de la plantilla y motor descargados |
| `wine/bin/wine` terminaba con `EXIT=1` sin explicación, o con errores de msync | No hereda `WINEMSYNC` ni el entorno de Sikarugir | Usar `Contents/MacOS/Sikarugir` |
| Los cambios en `user.reg` desaparecían | `wineserver` lo sobrescribía al cerrarse, con Steam abierto | Editar solo en frío y con `.bak` |
| Apps .NET 8 / WPF se cerraban | Proveedor `EventLog` | `Logging__EventLog__LogLevel__Default=None` |
| Ventana gris que parecía colgada | Aceleración de WPF y un primer renderizado lento | `DisableHWAcceleration=1` y esperar unos segundos |
| El wrapper «no existía» | Se buscaba en `/Applications` y estaba en `~/Applications` | Abrir la carpeta correcta |
| La mini app salía en blanco | El Tk 8.5 que trae el Python de macOS no dibuja bien en versiones recientes | Exigir Tk 8.6+ o PyQt6 |
| Juegos grandes que parecían copiados antes de tiempo | `cp -R` tarda y no se debe interrumpir | Esperar el prompt antes de abrir Steam |

De estos tropiezos salen las salvaguardas del proyecto: la app no escribe con `wineserver` activo, siempre hace copia, y el script de migración deja el `appmanifest` para el final.

## Conclusión

**Sikarugir (Wine 11.0 + D3DMetal/DXMT) es una alternativa gratuita y sólida a CrossOver en Apple Silicon**, siempre que se use su lanzador oficial y `user.reg` se edite en frío.

Matiz honesto: el propio proyecto Sikarugir advierte que no pretende sustituir a CrossOver ni a Whisky, y la compatibilidad depende de cada juego. CrossOver es un producto de pago con soporte y financia buena parte del desarrollo de Wine.

## Otros Macs Apple Silicon

El recorrido se ha probado en un solo equipo. En otros Apple Silicon (por ejemplo, un M1 o M2 con 8 GB de RAM) el proceso debería ser idéntico, pero en juegos pesados puede hacer falta **bajar la resolución** o **probar DXMT**.
