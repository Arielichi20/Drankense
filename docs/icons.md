# Iconos personalizados de Drankense (imágenes PNG)

Este proyecto genera **iconos PNG** simples y limpios automáticamente usando [Pillow].
Los archivos se guardan en `assets/icons/png`. Puedes reemplazarlos por tus imágenes
propias (mismo nombre) cuando quieras.

## ¿Cómo se generan?

- El módulo `utils/icon_factory.py` dibuja iconos con formas geométricas
- Se generan **la primera vez** que los pides
- Se cachean en disco para no volver a generarlos

## Uso rápido en un comando

```py
from utils.icon_factory import ensure_icon, embed_icon
import discord

# 1) Asegurar/crear un icono y obtener la ruta
path = ensure_icon("shield", color="#8B0000")

# 2) Enviar en un embed como miniatura
file, url = embed_icon("shield")
embed = discord.Embed(title="Protección activada")
embed.set_thumbnail(url=url)
await ctx.send(embed=embed, file=file)
```

## Iconos disponibles

- `bot`, `game`, `shield`, `sword`, `hammer`, `target`
- Estados: `success`, `error`, `warning`

> ¿Quieres más? Añádelos en `PALETTE` dentro de `icon_factory.py` con una
> función de dibujo nueva.

## Cambiar por tus propias imágenes

1. Reemplaza `assets/icons/png/<nombre>.png` por tu archivo
2. Mantén el **mismo nombre de archivo** para que el código lo encuentre

## Dependencias

Añadido `Pillow` en `requirements.txt`.

```txt
Pillow==10.4.0
```

## Problemas comunes

- Si ves `Pillow not available`, instala dependencias:

```bash
pip install -r requirements.txt
```

- Si el embed no muestra la imagen: asegúrate de usar `attachment://<archivo>.png`
  como URL y enviar también `file=discord.File(...)` en el mismo mensaje.
